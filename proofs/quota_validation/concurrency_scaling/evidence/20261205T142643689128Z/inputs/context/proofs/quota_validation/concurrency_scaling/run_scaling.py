"""E4: bounded repeatable concurrency measurements of unchanged SAGA methods.

Reuses the original in-memory harness and counting backend. Only a Python
trace barrier selects the check/debit schedule. No live service is contacted.
Actual backend totals and final balances are observations, never pass criteria.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import importlib.util
import io
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import tarfile
import threading
import time
import traceback


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = ROOT / "output/analysis/qmax-20261020/probe_qmax.py"
REVISION = "7372111bea150e32cee390a616849316d2780bfc"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(obj, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def redact(text):
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    return re.sub(r"(?im)^([^\r\n]*(?:Derived SDHK|Generated token)[^:\r\n]*:)\s*[^\r\n]+", r"\1 [REDACTED]", text)


def load_original():
    spec = importlib.util.spec_from_file_location("original_qmax_probe", ORIGINAL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bind_inputs(output):
    packed = subprocess.check_output(["git", "archive", "--format=tar", REVISION,
                                     "saga", "agent_backend", "config.yaml", "requirements.txt"], cwd=ROOT)
    hashes = {}
    with tarfile.open(fileobj=io.BytesIO(packed)) as archive:
        for item in archive.getmembers():
            if not item.isfile() or not (item.name.endswith(".py") or item.name in {"config.yaml", "requirements.txt"}):
                continue
            pinned = archive.extractfile(item).read()
            live = (ROOT / item.name).read_bytes()
            lf = pinned.replace(b"\r\n", b"\n")
            if live not in {pinned, lf, lf.replace(b"\n", b"\r\n")}:
                raise ValueError("Production source differs from pinned revision: " + item.name)
            target = output / "inputs/reference" / item.name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(pinned)
            hashes[item.name] = sha(ROOT / item.name)
    for path in [ORIGINAL, ROOT / "output/analysis/qmax-20261020/results.json",
                 ROOT / "proofs/consumer_validation/fixtures.py",
                 ROOT / "proofs/consumer_validation/requirements.txt", Path(__file__).resolve()]:
        relative = path.relative_to(ROOT)
        target = output / "inputs/context" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
        hashes[relative.as_posix()] = sha(path)
    return hashes


def trial(probe, n, repeat, mode, directory, barrier_timeout, join_timeout):
    events, event_lock = [], threading.Lock()
    stdout, stderr = io.StringIO(), io.StringIO()
    record = {"N": n, "repeat": repeat, "mode": mode, "initial_quota": 50,
              "analytical_candidate_if_all_parallel_requests_execute": 49 + n,
              "worker_errors": [], "integrity_problems": [], "workers": []}

    def observe(stage, **data):
        with event_lock:
            events.append({"seq": len(events) + 1, "stage": stage,
                           "thread": threading.current_thread().name,
                           "thread_id": threading.get_ident(), **data})

    with redirect_stdout(stdout), redirect_stderr(stderr):
        try:
            with probe.fixture() as (a, b, material, base, certificate):
                if probe.config.Q_MAX != 50:
                    raise ValueError("Experiment requires source Q_MAX=50")
                token, shared = probe.issue(a, b, material, base, certificate, quota=50)
                decoded = probe.sc.decrypt_token(token, shared)
                record["ACT_sha256"] = hashlib.sha256(token.encode()).hexdigest()
                record["decrypted_initial_quota"] = decoded["communication_quota"]
                record["ACT_initial_record_matches_decryption"] = decoded == a.active_tokens[token]
                observe("ACT_issued", quota=record["decrypted_initial_quota"],
                        decryption_matches_A=record["ACT_initial_record_matches_decryption"])
                prefix = probe.session(a, token, base, certificate, 49)
                record["serial_prefix"] = {"requests_submitted": 49,
                    "backend_calls": a.local_agent.calls,
                    "remaining": a.active_tokens[token]["communication_quota"],
                    "application_responses": sum(m.get("msg") == "continue" and m.get("token") == token for m in prefix.sent)}
                observe("serial_prefix_complete", **record["serial_prefix"])
                if record["serial_prefix"]["backend_calls"] != 49 or record["serial_prefix"]["remaining"] != 1:
                    raise RuntimeError("Required 49-call, remaining=1 starting state was not reached")

                source = (ROOT / "saga/agent.py").read_text(encoding="utf-8").splitlines()
                first = probe.Agent.receive_conversation.__code__.co_firstlineno
                assignment = next(i for i in range(first, len(source))
                                  if 'self.active_tokens[token]["communication_quota"] = max(0,' in source[i])
                debit_line = assignment  # one-based line of preceding with statement
                if source[debit_line - 1].strip() != "with self.active_tokens_lock:":
                    raise ValueError("Native debit lock anchor changed")
                assignment_line, after_line = assignment + 1, assignment + 2
                record["native_lines"] = {"before_debit_lock": debit_line,
                                          "before_debit_assignment": assignment_line,
                                          "after_debit_assignment": after_line}
                barrier = threading.Barrier(n, timeout=barrier_timeout) if mode == "parallel" else None
                paused = set()
                worker_results = {}

                def trace(frame, event, arg):
                    if frame.f_locals.get("self") is a and frame.f_locals.get("token") == token:
                        if frame.f_code is probe.Agent.token_is_valid.__code__ and event == "return":
                            observe("native_validity_check_return", valid=bool(arg),
                                    remaining=a.active_tokens[token]["communication_quota"])
                        if frame.f_code is probe.Agent.receive_conversation.__code__ and event == "line":
                            ident = threading.get_ident()
                            if frame.f_lineno == debit_line and ident not in paused:
                                paused.add(ident)
                                observe("after_successful_check_before_debit_lock",
                                        remaining=a.active_tokens[token]["communication_quota"])
                                if barrier is not None:
                                    try:
                                        position = barrier.wait()
                                        observe("barrier_released", position=position)
                                    except threading.BrokenBarrierError:
                                        observe("barrier_broken")
                                        raise
                            elif frame.f_lineno == assignment_line:
                                observe("before_native_debit", remaining=a.active_tokens[token]["communication_quota"])
                            elif frame.f_lineno == after_line:
                                observe("after_native_debit", remaining=a.active_tokens[token]["communication_quota"])
                    if frame.f_code is probe.CountingAgent.run.__code__ and frame.f_locals.get("self") is a.local_agent:
                        if event == "call":
                            observe("native_backend_call_entered")
                        elif event == "return":
                            observe("native_backend_call_returned", total=a.local_agent.calls)
                    return trace

                def worker(index):
                    try:
                        connection = probe.session(a, token, base, certificate, 1)
                        response_count = sum(m.get("msg") == "continue" and m.get("token") == token for m in connection.sent)
                        worker_results[index] = {"index": index, "sent_response_count": len(connection.sent),
                                                 "application_responses": response_count}
                        observe("connection_returned", index=index, application_responses=response_count)
                    except BaseException as exc:
                        error = {"index": index, "type": type(exc).__name__, "message": str(exc)}
                        record["worker_errors"].append(error)
                        traceback.print_exc()

                previous_trace = threading.gettrace()
                workers = [threading.Thread(target=worker, args=(i,), name=f"connection-{i}", daemon=True)
                           for i in range(1, n + 1)]
                threading.settrace(trace)
                try:
                    deadline = time.monotonic() + join_timeout
                    if mode == "parallel":
                        for thread in workers:
                            thread.start()
                        for thread in workers:
                            thread.join(max(0, deadline - time.monotonic()))
                    else:
                        for thread in workers:
                            thread.start()
                            thread.join(max(0, deadline - time.monotonic()))
                            if thread.is_alive():
                                break
                finally:
                    if barrier is not None and any(t.is_alive() for t in workers):
                        barrier.abort()
                    threading.settrace(previous_trace)
                    for thread in workers:
                        if thread.ident is not None and thread.is_alive():
                            thread.join(1)
                record["workers"] = [dict(worker_results.get(i, {"index": i}),
                                           thread=workers[i-1].name, alive=workers[i-1].is_alive())
                                     for i in range(1, n + 1)]
                record["barrier_broken"] = None if barrier is None else barrier.broken
                record["total_backend_calls"] = a.local_agent.calls
                record["tail_backend_calls"] = a.local_agent.calls - record["serial_prefix"]["backend_calls"]
                record["final_remaining_quota"] = a.active_tokens[token]["communication_quota"]
                record["total_application_responses"] = record["serial_prefix"]["application_responses"] + sum(
                    w.get("application_responses", 0) for w in record["workers"])
                arrivals = [e for e in events if e["stage"] == "after_successful_check_before_debit_lock"]
                record["successful_check_arrivals"] = len(arrivals)
                record["observed_backend_excess_over_initial_quota"] = a.local_agent.calls - 50
                if any(w["alive"] for w in record["workers"]) or len(worker_results) != n:
                    record["integrity_problems"].append("Some worker did not terminate normally")
                if mode == "parallel":
                    if len(arrivals) != n or any(e["remaining"] != 1 for e in arrivals):
                        record["integrity_problems"].append("Requested all-N check-at-remaining1 schedule was not realized")
                    releases = [e for e in events if e["stage"] == "barrier_released"]
                    debits = [e for e in events if e["stage"] == "before_native_debit"]
                    if len(releases) != n or not debits or max(e["seq"] for e in arrivals) >= min(e["seq"] for e in debits):
                        record["integrity_problems"].append("Barrier did not establish all checks before first native debit")
                backend_events = [e for e in events if e["stage"] == "native_backend_call_returned"]
                if len(backend_events) != record["tail_backend_calls"]:
                    record["integrity_problems"].append("Native backend trace count differs from counting backend")
                if record["total_application_responses"] != record["total_backend_calls"]:
                    record["integrity_problems"].append("Response and backend counts differ")
        except BaseException as exc:
            record["integrity_problems"].append(type(exc).__name__ + ": " + str(exc))
            traceback.print_exc()
    if record["worker_errors"]:
        record["integrity_problems"].append("Worker raised an exception")
    if stderr.getvalue().strip():
        record["integrity_problems"].append("Native stderr is nonempty; inspect for swallowed handler/Monitor errors")
    record["native_stderr_empty"] = not stderr.getvalue().strip()
    record["schedule_and_evidence_complete"] = not record["integrity_problems"]
    directory.mkdir()
    write_json(directory / "result.json", record)
    (directory / "events.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events), encoding="utf-8")
    (directory / "native.stdout.txt").write_text(redact(stdout.getvalue()), encoding="utf-8")
    (directory / "native.stderr.txt").write_text(redact(stderr.getvalue()), encoding="utf-8")
    return record


def report(output, summary):
    rows = summary["trials"]
    lines = ["# E4：ACT 并发额度扩展复现", "", "参考源码：`" + REVISION + "`。", "",
             "沿用原实验的 CountingAgent、MemoryConnection、本地身份/ACT 夹具和原生处理方法。"
             "初始50，先执行49次；并发组用 CPython trace 在原生检查成功后、扣减锁获取前设置屏障。"
             "没有替换有效性判断或扣减，也没有断言后端总数必须等于49+N。", "",
             "| 调度 | N | 重复 | 前缀后端/余额 | 全部后端调用 | 尾部调用 | 最终余额 | 完整性 |",
             "|---|---:|---:|---|---:|---:|---:|---|"]
    for row in rows:
        prefix = row.get("serial_prefix", {})
        lines.append("| " + " | ".join(str(x) for x in [row["mode"], row["N"], row["repeat"],
            f"{prefix.get('backend_calls','?')}/{prefix.get('remaining','?')}", row.get("total_backend_calls", "未取得"),
            row.get("tail_backend_calls", "未取得"), row.get("final_remaining_quota", "未取得"),
            "完整" if row["schedule_and_evidence_complete"] else "存在问题"]) + " |")
    lines += ["", "源码在 saga/agent.py:605 使用 `max(0, remaining-1)`。"
              "最终值是否为0、是否出现超额调用，以本表及原始结果为准。49+N只是所选调度的候选推导；"
              "该实验不测量自然竞态发生频率，也不证明任意并发度的一般线性定理。", "",
              "边界：与原实验相同，消息使用内存字节流，证书发现使用本地夹具，后端为有锁计数实现。"
              "不运行真实TLS、Provider数据库、外部LLM或线上服务。原生共享Monitor保留；"
              "线程异常、屏障失败和原生stderr均单列，不通过重试挑选成功样本。计时数据不作为性能结论。", "",
              "每个 trials 子目录保存逐步 trace 事件、原生 stdout/stderr 和实际结果。"
              "[汇总](summary.json)、[输入及产物哈希清单](manifest.json)。", "",
              "本轮完整性：`" + str(summary["all_completed"]).lower() + "`。"]
    if summary["problems"]:
        lines += ["", "问题记录：", ""] + ["- " + p for p in summary["problems"]]
    (output / "REPORT.zh-CN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--connections", type=int, nargs="+", default=[2, 4, 8])
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--barrier-timeout", type=float, default=5)
    parser.add_argument("--join-timeout", type=float, default=15)
    args = parser.parse_args()
    if not 1 <= args.repeats <= 10 or not args.connections or any(n < 2 or n > 8 for n in args.connections) or len(set(args.connections)) != len(args.connections):
        parser.error("Bounded scope: unique N in2..8,1..10 repeats")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = HERE / "evidence" / stamp
    output.mkdir(parents=True, exist_ok=False)
    (output / ".gitattributes").write_text("* -text\n", encoding="utf-8")
    (output / "trials").mkdir()
    manifest = {"created_utc": datetime.now(timezone.utc).isoformat(), "revision": REVISION,
                "python": sys.version, "executable": sys.executable, "python_sha256": sha(Path(sys.executable)),
                "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                "git_status_before": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
                "command": [sys.executable, *sys.argv], "parameters": vars(args),
                "dependencies": dict(sorted((d.metadata["Name"], d.version) for d in importlib.metadata.distributions()))}
    summary = {"trials": [], "problems": [], "all_completed": False,
               "note": "Completion is independent of whether the quota safety property holds."}
    print("Evidence: " + str(output), flush=True)
    try:
        manifest["input_sha256"] = bind_inputs(output)
        write_json(output / "run-start.json", manifest)
        probe = load_original()
        for mode in ["parallel", "serial"]:
            for n in args.connections:
                for repeat in range(1, args.repeats + 1):
                    name = f"{mode}-N{n}-repeat{repeat}"
                    result = trial(probe, n, repeat, mode, output / "trials" / name,
                                   args.barrier_timeout, args.join_timeout)
                    summary["trials"].append(result)
                    if not result["schedule_and_evidence_complete"]:
                        summary["problems"].append(name + ": " + "; ".join(result["integrity_problems"]))
                    print(f"[{name}] backend={result.get('total_backend_calls')} remaining={result.get('final_remaining_quota')} complete={result['schedule_and_evidence_complete']}", flush=True)
    except BaseException as exc:
        summary["problems"].append(type(exc).__name__ + ": " + str(exc))
        (output / "runner-error.txt").write_text(traceback.format_exc(), encoding="utf-8")
    changed = [name for name, before in manifest.get("input_sha256", {}).items() if sha(ROOT / name) != before]
    manifest["inputs_changed_during_run"] = changed
    if changed:
        summary["problems"].append("Input/source drift: " + str(changed))
    summary["all_completed"] = not summary["problems"] and len(summary["trials"]) == 2 * len(args.connections) * args.repeats
    write_json(output / "summary.json", summary)
    report(output, summary)
    manifest["all_completed"] = summary["all_completed"]
    manifest["artifact_sha256"] = {p.relative_to(output).as_posix(): sha(p) for p in sorted(output.rglob("*")) if p.is_file()}
    write_json(output / "manifest.json", manifest)
    print("COMPLETE" if summary["all_completed"] else "INCOMPLETE: " + "; ".join(summary["problems"]), flush=True)
    return 0 if summary["all_completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
