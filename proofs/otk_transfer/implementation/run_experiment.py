"""Execute source-bound E2 scenarios on fresh loopback services and Tamarin."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import platform
import re
import shlex
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import traceback


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REVISION = "7372111bea150e32cee390a616849316d2780bfc"
CASES = [("scenario_A_budget1", 1, None), ("scenario_B_budget0", 0, None),
         ("control_receiver_denies", 0, -1)]
sys.dont_write_bytecode = True
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(obj, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def redact(value):
    value = re.sub(r"\x1b\[[0-9;]*m", "", value)
    return re.sub(r"(?im)^([^\r\n]*(?:Derived SDHK|Generated token|Derived shared key)[^:\r\n]*:)\s*[^\r\n]+", r"\1 [REDACTED]", value)


class Recorder:
    def __init__(self, case_id, path):
        self.case_id, self.path, self.events = case_id, path, []
        self.lock = threading.Lock()
        path.touch(exist_ok=False)

    def add(self, stage, **data):
        with self.lock:
            event = {"seq": len(self.events) + 1, "case_id": self.case_id,
                     "utc": datetime.now(timezone.utc).isoformat(), "stage": stage, **data}
            # Serialize at the observation boundary, not after mutable state changes.
            event = json.loads(json.dumps(event))
            self.events.append(event)
            with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def bind_reference(archive):
    """Accept exact pinned Git bytes or their uniform CRLF working encoding."""
    packed = git("archive", "--format=tar", REVISION, "saga", "agent_backend", "config.yaml", "requirements.txt")
    bindings = {}
    with tarfile.open(fileobj=io.BytesIO(packed)) as tar:
        for item in tar.getmembers():
            if not item.isfile() or not (item.name.endswith(".py") or item.name in {"config.yaml", "requirements.txt"}):
                continue
            pinned = tar.extractfile(item).read()
            original = ROOT / item.name
            actual = original.read_bytes()
            lf = pinned.replace(b"\r\n", b"\n")
            if actual not in {pinned, lf, lf.replace(b"\n", b"\r\n")}:
                raise ValueError("Production source differs from pinned revision: " + item.name)
            target = archive / "inputs" / "reference" / item.name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(pinned)
            bindings[item.name] = {"pinned_sha256": hashlib.sha256(pinned).hexdigest(),
                                   "working_sha256": sha(original), "uniform_EOL_equivalent": actual != pinned}
    return bindings


@contextmanager
def isolated_mongo(executable, runtime, archive):
    from pymongo import MongoClient
    with tempfile.TemporaryDirectory(prefix="mongo-", dir=runtime) as data:
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        cmd = [str(executable), "--bind_ip", "127.0.0.1", "--port", str(port),
               "--dbpath", data, "--logpath", str(archive / "mongodb.log")]
        process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        client = MongoClient(f"mongodb://127.0.0.1:{port}", serverSelectionTimeoutMS=500)
        try:
            deadline = time.monotonic() + 30
            while True:
                if process.poll() is not None:
                    raise RuntimeError("Fresh mongod exited; inspect mongodb.log")
                try:
                    info = client.server_info()
                    dbpath = client.admin.command("getCmdLineOpts")["parsed"]["storage"]["dbPath"]
                    if Path(dbpath).resolve() != Path(data).resolve():
                        raise RuntimeError("MongoDB ownership mismatch")
                    # Ownership is bound by the live child and unique dbPath.
                    # Avoid Windows serverStatus: localized host names in this
                    # MongoDB build can contain invalid UTF-8 BSON metadata.
                    break
                except Exception:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.1)
            yield f"mongodb://127.0.0.1:{port}", {"version": info["version"], "command": cmd, "pid": process.pid}
        finally:
            client.close()
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)


def worker(args):
    from proofs.otk_transfer.implementation.experiment import run_case
    recorder = Recorder(args.worker, args.case_output / "events.jsonl")
    spec = next(c for c in CASES if c[0] == args.worker)
    result = {"case_id": args.worker, "execution_status": "error"}
    try:
        observed = run_case(spec[0], spec[1], args.uri, args.runtime, recorder,
                            receiver_budget=spec[2])
        result.update(observed)
        result["loaded_production_modules"] = {}
        for name, module in sorted(sys.modules.items()):
            filename = getattr(module, "__file__", None)
            if filename and (name == "saga" or name.startswith("saga.") or name.startswith("agent_backend.")):
                path = Path(filename).resolve()
                relative = path.relative_to(ROOT).as_posix()
                result["loaded_production_modules"][relative] = sha(path)
        result["execution_status"] = "completed" if observed.get("structural_checks_passed") else "integrity_issue"
    except Exception as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc)}
        traceback.print_exc()
    finally:
        write_json(args.case_output / "result.json", result)
    return 0 if result["execution_status"] == "completed" else 1


def wsl_path(path):
    path = str(path.resolve()).replace("\\", "/")
    if not re.match(r"^[A-Za-z]:/", path):
        raise ValueError("Expected local Windows drive path")
    return "/mnt/" + path[0].lower() + path[2:]


def execute(command, archive, label, timeout):
    begin = time.monotonic()
    try:
        done = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=timeout,
                              env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"})
        code, out, err, expired = done.returncode, done.stdout, done.stderr, False
    except subprocess.TimeoutExpired as exc:
        code, out, err, expired = None, exc.stdout or b"", exc.stderr or b"", True
    for suffix, data in [("stdout", out), ("stderr", err)]:
        (archive / (label + "." + suffix + ".txt")).write_text(redact(data.decode("utf-8", errors="replace")), encoding="utf-8")
    rec = {"command": command, "cwd": str(ROOT), "exit_code": code, "timeout": expired,
           "elapsed_seconds": round(time.monotonic() - begin, 3)}
    write_json(archive / (label + ".command.json"), rec)
    return rec


def report(archive, manifest):
    lines = ["# E2：参考实现 OTK 转交与源码对齐模型", "",
             "固定源码版本：`" + REVISION + "`。实际观察与执行完整性分别记录，未要求某个安全结论必须出现。", "",
             "实现采用独立 loopback MongoDB、真实 HTTPS/mTLS、Agent TLS 1.3、生产签名检查、"
             "DH/HKDF、ACT 加解密、完整 receive_conversation 和确定性的计数 LocalAgent 后端。", "",
             "CA 和已注册身份材料是本地预置夹具；不执行完整在线注册。后端返回固定无害响应，不调用 LLM 或外部工具。", "",
             "| 场景 | 执行状态 | 原始结果 |", "|---|---|---|"]
    for case in manifest.get("cases", []):
        name = case["case_id"]
        lines.append(f"| `{name}` | `{case['execution_status']}` | [观察数据](cases/{name}/result.json)、[事件](cases/{name}/events.jsonl) |")
    lines += ["", "每份结果保存精确 HTTP 状态、OTK 来源及消费状态、ACT 解密／存储对照、初始与剩余额度、后端计数及响应。", "",
              "[模型机器结果](model/summary.json)中的 verified/falsified 按查询类型解释；"
              "exists-trace 的 verified 表示找到见证，all-traces 的 falsified 表示存在反例。"
              "ACT_ZERO_QUOTA 是单独的反事实模型对照，真实实现主实验保留源码 Q_MAX。", "",
              "[清单](manifest.json)绑定参考源码、实际工作文件、实验脚本、模型、依赖和原生证据。", "",
              "完整性问题：" + ("无。" if not manifest["problems"] else "见下表。")]
    lines += ["- " + p for p in manifest["problems"]]
    (archive / "REPORT.zh-CN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mongod", type=Path, default=ROOT / "proofs/consumer_validation/.runtime/mongodb/mongod.exe")
    parser.add_argument("--skip-model", action="store_true")
    parser.add_argument("--worker", choices=[c[0] for c in CASES], help=argparse.SUPPRESS)
    parser.add_argument("--uri", help=argparse.SUPPRESS)
    parser.add_argument("--runtime", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--case-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return worker(args)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    archive = HERE / "evidence" / stamp
    archive.mkdir(parents=True, exist_ok=False)
    (archive / ".gitattributes").write_text("* -text\n", encoding="utf-8")
    runtime = HERE / ".runtime"
    runtime.mkdir(exist_ok=True)
    manifest = {"revision": REVISION, "started_utc": datetime.now(timezone.utc).isoformat(),
                "git_head": git("rev-parse", "HEAD").decode().strip(),
                "git_status_before": git("status", "--short").decode(),
                "python": {"executable": sys.executable, "version": platform.python_version(), "sha256": sha(Path(sys.executable))},
                "dependencies": dict(sorted((d.metadata["Name"], d.version) for d in importlib.metadata.distributions())),
                "cases": [], "problems": []}
    print("Evidence: " + str(archive), flush=True)
    try:
        manifest["source_bindings"] = bind_reference(archive)
        inputs = list(HERE.glob("*.py")) + list(HERE.glob("*.spthy")) + list(HERE.glob("*.md"))
        manifest["experiment_inputs"] = {}
        for path in inputs:
            relative = path.relative_to(ROOT)
            target = archive / "inputs" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
            manifest["experiment_inputs"][relative.as_posix()] = sha(path)
        args.mongod = args.mongod.resolve()
        manifest["mongod"] = {"path": str(args.mongod), "sha256": sha(args.mongod)}
        write_json(archive / "run-start.json", manifest)
        with isolated_mongo(args.mongod, runtime, archive) as (uri, mongo):
            manifest["mongodb_process"] = mongo
            for name, budget, receiver_budget in CASES:
                target = archive / "cases" / name
                target.mkdir(parents=True)
                with tempfile.TemporaryDirectory(prefix=name + "-", dir=runtime) as temporary:
                    cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", name,
                           "--uri", uri, "--runtime", temporary, "--case-output", str(target)]
                    print("[implementation/" + name + "] running", flush=True)
                    command = execute(cmd, target, "worker", 120)
                if (target / "result.json").is_file():
                    observed = json.loads((target / "result.json").read_text(encoding="utf-8"))
                    case = {"case_id": name, "execution_status": observed["execution_status"], "command": command}
                    manifest["fixture_boundaries"] = observed.get("fixture_boundaries", [])
                    case["observed_C_application_success_count"] = observed.get("C_application_success_count")
                    for module, digest in observed.get("loaded_production_modules", {}).items():
                        if module not in manifest["source_bindings"] or digest != manifest["source_bindings"][module]["working_sha256"]:
                            manifest["problems"].append(name + ": unbound production module " + module)
                else:
                    case = {"case_id": name, "execution_status": "error", "command": command}
                manifest["cases"].append(case)
                if command["exit_code"] or command["timeout"] or case["execution_status"] != "completed":
                    manifest["problems"].append(name + ": worker incomplete; see raw logs")
                print("[implementation/" + name + "] " + case["execution_status"], flush=True)
        if not args.skip_model:
            archived_model = archive / "inputs" / "proofs/otk_transfer/implementation/saga_otk_source.spthy"
            archived_verifier = archive / "inputs" / "proofs/otk_transfer/implementation/verify_model.py"
            command = ["python3", wsl_path(archived_verifier), "--model", wsl_path(archived_model),
                       "--output", wsl_path(archive / "model"), "--timeout", "180"]
            print("[model] running eight finite configurations", flush=True)
            verified = execute(["wsl.exe", "-d", "TamarinVerify", "--exec", "sh", "-lc", shlex.join(command)], archive, "symbolic", 2000)
            manifest["symbolic_command"] = verified
            if verified["exit_code"] or verified["timeout"]:
                manifest["problems"].append("symbolic verification incomplete; see model outputs")
        else:
            manifest["model_status"] = "not_run"
    except Exception as exc:
        manifest["problems"].append(type(exc).__name__ + ": " + str(exc))
        (archive / "runner-error.txt").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        changed = [p for p, b in manifest.get("source_bindings", {}).items() if sha(ROOT / p) != b["working_sha256"]]
        changed += [p for p, h in manifest.get("experiment_inputs", {}).items() if sha(ROOT / p) != h]
        manifest["inputs_changed_during_run"] = changed
        if changed:
            manifest["problems"].append("inputs changed during execution")
        manifest["all_completed"] = not manifest["problems"] and len(manifest["cases"]) == len(CASES)
        manifest["finished_utc"] = datetime.now(timezone.utc).isoformat()
        report(archive, manifest)
        manifest["artifact_sha256"] = {p.relative_to(archive).as_posix(): sha(p) for p in sorted(archive.rglob("*")) if p.is_file() and p.name != "manifest.json"}
        write_json(archive / "manifest.json", manifest)
    print("COMPLETE" if manifest["all_completed"] else "INCOMPLETE: " + "; ".join(manifest["problems"]), flush=True)
    return 0 if manifest["all_completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
