"""Run zero-budget OTK configurations and retain neutral native evidence.

Run with Python 3 in the WSL distribution containing Tamarin and Maude.
Every terminal verified/falsified verdict is recorded as a result; this runner
does not encode desired or expected verdicts. No SAGA service is executed.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
MODEL = HERE / "saga_otk_transfer.spthy"
RUNNER = Path(__file__).resolve()
SOURCE_PATHS = [
    "saga/provider/provider.py", "saga/agent.py", "saga/common/crypto.py",
    "saga/common/contact_policy.py", "saga/config.py",
]
BASE_LEMMAS = {
    "normal_B_completes": "exists-trace",
    "normal_C_completes": "exists-trace",
    "transfer_after_C_exhaustion_completes": "exists-trace",
    "provider_per_sender_issuance_limit": "all-traces",
    "provider_issues_each_OTK_once": "all-traces",
    "receiver_consumes_each_OTK_once": "all-traces",
    "accepted_request_has_matching_token_and_decryption": "all-traces",
    "long_term_keys_not_disclosed": "all-traces",
    "successful_use_requires_issue_to_same_sender": "all-traces",
    "sender_uses_at_most_one_distinct_OTK": "all-traces",
}
ZERO_LEMMAS = {
    "zero_budget_C_never_issued": "all-traces",
    "zero_budget_C_uses_zero_OTKs": "all-traces",
    "zero_budget_C_first_request_without_issue": "exists-trace",
}
CASES = {
    "zero_budget": ["-DZERO_BUDGET"],
    "zero_budget_no_forwarding": ["-DZERO_BUDGET", "-DNO_FORWARD"],
    "zero_budget_deny_C": ["-DZERO_BUDGET", "-DDENY_C"],
    "forwarding": [],
    "no_forwarding": ["-DNO_FORWARD"],
    "deny_C": ["-DDENY_C"],
}
CASE_LABELS = {
    "zero_budget": "零预算＋转交",
    "zero_budget_no_forwarding": "零预算＋禁止转交",
    "zero_budget_deny_C": "零预算＋明确拒绝 C",
    "forwarding": "原预算 1＋转交",
    "no_forwarding": "原预算 1＋禁止转交",
    "deny_C": "原预算 1＋明确拒绝 C",
}
LABELS = {
    "normal_B_completes": "B 自行领取后完成请求（存在性）",
    "normal_C_completes": "C 自行领取后完成请求（存在性）",
    "transfer_after_C_exhaustion_completes": "C 自行使用并耗尽后通过转交完成第二次请求（存在性）",
    "provider_per_sender_issuance_limit": "Provider 对每方最多发放一次",
    "provider_issues_each_OTK_once": "Provider 对每个 OTK 最多发放一次",
    "receiver_consumes_each_OTK_once": "A 对每个 OTK 最多消费一次",
    "accepted_request_has_matching_token_and_decryption": "受理前有匹配的 ACT 签发与客户端解密",
    "long_term_keys_not_disclosed": "长期私钥未公开",
    "successful_use_requires_issue_to_same_sender": "成功使用要求此前向同一发送方发放该 OTK",
    "sender_uses_at_most_one_distinct_OTK": "每方最多使用一个不同 OTK（原预算 1 候选界限）",
    "zero_budget_C_never_issued": "Provider 从未向零预算 C 发放 OTK",
    "zero_budget_C_uses_zero_OTKs": "零预算 C 成功使用的 OTK 数为 0",
    "zero_budget_C_first_request_without_issue": "未向 C 发放而 C 通过转交完成首次请求（存在性）",
}
SUMMARY_PATTERN = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s+\((all-traces|exists-trace)\):\s*"
    r"(verified|falsified|analysis incomplete)\b", re.MULTILINE)
WARNING_PATTERN = re.compile(r"^\s*(?:WARNING\b|\[\s*WARNING\s*\])", re.MULTILINE | re.IGNORECASE)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run(command: list[str], directory: Path, name: str, timeout: int) -> dict:
    """Retain stdout/stderr even when a process fails or reaches its deadline."""
    started = time.monotonic()
    timed_out = False
    returncode = None
    launch_error = None
    with (directory / f"{name}.stdout.txt").open("wb") as out, \
            (directory / f"{name}.stderr.txt").open("wb") as err:
        try:
            process = subprocess.Popen(command, cwd=REPO, stdout=out, stderr=err,
                                       start_new_session=True)
            try:
                returncode = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    returncode = process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    returncode = process.wait()
        except OSError as error:
            launch_error = repr(error)
            err.write((launch_error + "\n").encode("utf-8"))
    stdout = (directory / f"{name}.stdout.txt").read_text(encoding="utf-8", errors="replace")
    stderr = (directory / f"{name}.stderr.txt").read_text(encoding="utf-8", errors="replace")
    record = {
        "command": command, "cwd": str(REPO), "exit_code": returncode,
        "timeout": timed_out, "launch_error": launch_error,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "warning_detected": bool(WARNING_PATTERN.search(stdout + "\n" + stderr)),
    }
    save_json(directory / f"{name}.command.json", record)
    return record


def command_ok(record: dict) -> bool:
    return (record["exit_code"] == 0 and not record["timeout"]
            and not record["launch_error"] and not record["warning_detected"])


def atom(term: dict) -> str:
    if "jgnConst" in term:
        return term["jgnConst"]
    if "jgnFunct" in term:
        return term["jgnFunct"] + "(" + ",".join(atom(p) for p in term.get("jgnParams", [])) + ")"
    raise ValueError(f"Unsupported native term: {term}")


def extract_witness(directory: Path) -> dict:
    """Project a solver-generated witness, checking its identity/event bindings."""
    source = directory / "traces.json"
    native = json.loads(source.read_text(encoding="utf-8"))
    lemma = "zero_budget_C_first_request_without_issue"
    pattern = re.compile(r"(?:^|_)" + re.escape(lemma) + r"(?:-|$)")
    matches = [g for g in native["graphs"] if pattern.search(g["jgLabel"])]
    if len(matches) != 1:
        raise ValueError(f"Expected one native witness for {lemma}, found {len(matches)}")
    graph = matches[0]
    nodes = {node["jgnId"]: node for node in graph["jgNodes"]
             if node["jgnType"] == "isProtocolRule"}
    edges = {(edge["jgeSource"].split(":")[0], edge["jgeTarget"].split(":")[0])
             for edge in graph["jgEdges"]}
    edges = {(a, b) for a, b in edges if a in nodes and b in nodes and a != b}
    remaining = set(nodes)
    ordered = []
    while remaining:
        ready = sorted(n for n in remaining
                       if not any(a in remaining and b == n for a, b in edges))
        if not ready:
            raise ValueError("Native protocol witness has an unexpected dependency cycle")
        ordered.extend(ready)
        remaining.difference_update(ready)
    rows = []
    events = []
    for node_id in ordered:
        node = nodes[node_id]
        acts = node["jgnMetadata"]["jgnActs"]
        rows.append({"node": node_id, "rule": node["jgnLabel"],
                     "actions": [a["jgnFactShow"] for a in acts]})
        events.extend({"node": node_id, "name": a["jgnFactName"],
                       "terms": [atom(t) for t in a["jgnFactTerms"]],
                       "show": a["jgnFactShow"]} for a in acts)

    def selected(name: str, prefix: list[str]) -> list[dict]:
        return [e for e in events if e["name"] == name
                and e["terms"][:len(prefix)] == prefix]

    def before(first: str, last: str) -> bool:
        reached = {first}
        pending = [first]
        while pending:
            current = pending.pop()
            for a, b in edges:
                if a == current and b not in reached:
                    reached.add(b)
                    pending.append(b)
        return first != last and last in reached

    issues = selected("ProviderIssue", [])
    b_issues = selected("ProviderIssue", ["'A'", "'B'"])
    c_issues = selected("ProviderIssue", ["'A'", "'C'"])
    accepts = selected("RequestAccepted", ["'A'", "'C'"])
    if len(b_issues) != 1 or len(accepts) != 1:
        raise ValueError(f"Witness has {len(b_issues)} B issuances and {len(accepts)} C acceptances; inspect native graph")
    accepted = accepts[0]
    binding = accepted["terms"]
    if len(binding) != 5:
        raise ValueError("Unexpected RequestAccepted arity")
    key = binding[2]
    forwards = selected("ForwardOTK", ["'A'", "'B'", "'C'"])
    received = selected("ForwardReceived", ["'A'", "'B'", "'C'", key])
    issued = selected("ReceiverTokenIssued", binding)
    decrypted = selected("ClientDecryptedToken", binding)
    checks = {
        "no_ProviderIssue_to_C_in_native_witness": not c_issues,
        "exactly_one_ProviderIssue_to_B": len(b_issues) == 1,
        "B_issued_key_matches_C_accepted_key": b_issues[0]["terms"] == ["'A'", "'B'", key],
        "exactly_one_B_to_C_forward_of_matching_key": len(forwards) == 1
            and forwards[0]["terms"] == ["'A'", "'B'", "'C'", key],
        "C_receives_that_forwarded_key": len(received) == 1,
        "ACT_issuance_matches_C_key_token_and_PAC": len(issued) == 1,
        "C_decryption_matches_key_token_and_PAC": len(decrypted) == 1,
        "single_C_acceptance_in_native_witness_hence_no_earlier_C_acceptance": len(accepts) == 1,
    }
    if all(checks.values()):
        chain = [b_issues[0], forwards[0], received[0], issued[0], decrypted[0], accepted]
        checks["native_dependencies_order_issue_forward_receive_ACT_decrypt_accept"] = all(
            before(first["node"], second["node"]) for first, second in zip(chain, chain[1:]))
    else:
        checks["native_dependencies_order_issue_forward_receive_ACT_decrypt_accept"] = False
    if not all(checks.values()):
        raise ValueError(f"Native witness interpretation checks failed: {checks}")
    rejection_events = [e for e in events if e["name"].startswith("ProviderReject")
                        and e["terms"][:2] == ["'A'", "'C'"]]
    projection = {
        "source": "traces.json", "source_sha256": digest(source),
        "lemma": lemma, "graph_label": graph["jgLabel"], "checks": checks,
        "accepted_binding": {"receiver": binding[0], "sender": binding[1],
                             "OTK": key, "ACT": binding[3], "PAC": binding[4]},
        "provider_issue_counts": dict(Counter(e["terms"][1] for e in issues)),
        "observed_Provider_rejections_to_C": rejection_events,
        "nodes_one_topological_order": rows, "native_edges": graph["jgEdges"],
        "ordering_note": "One topological order of the native partial schedule; not a unique total schedule.",
        "absence_note": "Absence checks concern this native witness; the separate all-traces zero_budget_C_never_issued lemma checks the configuration-wide issuance claim.",
    }
    save_json(directory / "witness.json", projection)
    lines = ["# 零预算 C 首次请求：原生见证投影", "",
             f"来源：Tamarin `{lemma}` 的原生 `exists-trace` 图。", "",
             "本表从 `traces.json` 提取，不手工替换轨迹。它是一种满足原图依赖的拓扑顺序，"
             "不表示唯一的全局执行顺序。", "",
             "机器核对：本见证没有向 C 发放的事件；B 恰好领取一个 OTK 并明确转交 C；"
             "C 收取该 OTK；ACT 签发、C 解密和受理绑定相同的 C 身份、OTK、ACT 与 PAC；"
             "本见证只有一次 C 受理，因而此前没有 C 受理。", "",
             "全配置从未向 C 发放的性质，由独立的 `zero_budget_C_never_issued` 引理检查；"
             "这里的事件缺失核对本身只涉及这一条见证。", "",
             "| 节点 | 规则 | 原生观察事件 |", "|---|---|---|"]
    for row in rows:
        actions = "<br>".join(f"`{a}`" for a in row["actions"]) or "初始化／内部状态步骤"
        lines.append(f"| `{row['node']}` | `{row['rule']}` | {actions} |")
    lines += ["", "边界：固定 A/B/C、两个 OTK、B 领取预算 1、C 领取预算 0、理想 mTLS、"
              "明确主动转交和每个 ACT 首次应用请求的符号轨迹；未运行 SAGA 服务或真实网络。", ""]
    (directory / "witness.zh-CN.md").write_text("\n".join(lines), encoding="utf-8")
    return {"status": "extracted", "graph_label": graph["jgLabel"],
            "checks": checks, "path": "witness.json"}


def display_result(row: dict | None) -> str:
    if row is None:
        return "未取得结果"
    actual = row["actual"]
    if actual == "verified":
        meaning = "找到见证" if row["type"] == "exists-trace" else "成立"
    elif actual == "falsified":
        meaning = "无此轨迹" if row["type"] == "exists-trace" else "存在反例"
    else:
        meaning = "分析未完成"
    return f"`{actual}`（{meaning}）"


def write_report(evidence: Path, cases: list[str], summary: dict) -> None:
    lines = ["# 零预算 OTK 模型：本次 Tamarin 结果", "",
             f"证据目录：`{evidence.name}`。", "",
             "本报告依据本次原生输出生成，没有预置任何引理必须成立或失败。"
             "`verified`／`falsified` 均是可记录的终局结果；运行完整性另行检查。", "",
             "零预算配置仅将 C 的 Provider 领取额度设为 0；B 仍有一次领取机会，A 仍有两个 OTK。"
             "普通零预算配置中 A 的本地策略允许 C，对应仅拒绝负值的策略抽象。"
             "禁止转交和两端明确拒绝 C 是另外的对照配置。", "",
             "| 引理／检查 | " + " | ".join(CASE_LABELS[c] for c in cases) + " |",
             "|---|" + "---|" * len(cases)]
    for lemma in [*BASE_LEMMAS, *ZERO_LEMMAS]:
        values = []
        for case in cases:
            if lemma in ZERO_LEMMAS and "-DZERO_BUDGET" not in CASES[case]:
                values.append("不适用（未编入该配置）")
            else:
                values.append(display_result(summary["cases"][case]["results"].get(lemma)))
        lines.append(f"| {LABELS[lemma]}<br>`{lemma}` | " + " | ".join(values) + " |")
    lines += ["", "## E1 所需结果的实际判读", ""]
    primary = summary["cases"].get("zero_budget")
    if primary is None:
        lines.append("本次未运行普通零预算配置，不能以其他对照替代 E1 的结果。")
    else:
        for lemma in ["successful_use_requires_issue_to_same_sender",
                      "zero_budget_C_uses_zero_OTKs", "zero_budget_C_never_issued",
                      "zero_budget_C_first_request_without_issue",
                      "accepted_request_has_matching_token_and_decryption"]:
            lines.append(f"- {LABELS[lemma]}：{display_result(primary['results'].get(lemma))}。")
    lines += ["", "## 语义与证据边界", "",
              "存在性查询的 `verified` 表示存在满足公式的执行；其 `falsified` 表示该模型配置中"
              "不存在这种执行。全轨迹安全查询的 `falsified` 表示找到反例，`verified` 表示"
              "该模型配置下成立。不能把两类查询的同一输出词解释成同一研究结论。", "",
              "原有 `normal_C_completes` 要求 C 自行从 Provider 领取，原有耗尽后转交见证还要求"
              "C 先自行领取并使用。这些公式在零预算配置下的结果不能代替新引理对转交首次使用的检查。"
              "原有“最多使用一个不同 OTK”仍是预算 1 的界限，不表示预算 0 的使用界限。", "",
              "领取次数、OTK 单次消费、ACT 与实际 PAC 的绑定，以及领取者／使用者一致性是不同性质。"
              "单个性质的验证结果不自动推出其他性质。对 C 不可达的对照中，针对 C 的全称性质可能空成立；"
              "应同时读取存在性查询及 B 正常路径结果。", "",
              "模型仅覆盖固定 A/B/C、单次初始化、固定策略和额度、两个 OTK、理想身份绑定与 mTLS、"
              "B 主动共享领取到的公有 OTK、C 使用自己的私钥完成 DH、每个 ACT 的首次应用请求。"
              "没有展开完整注册、策略更新、撤销、任意整数预算、ACT 过期／复用、线程竞态或任意恶意实体行为。"
              "本次不运行真实服务，不是 Python 到 Tamarin 的形式化精化证明，也不据此宣称原协议承诺了所有候选强性质。", "",
              "## 运行完整性与证据", "",
              f"本次请求 {summary['requested_query_count']} 项查询，取得 "
              f"{summary['terminal_query_count']} 项类型匹配且结果终局的查询。",
              f"完整性状态：`all_conclusive: {str(summary['all_conclusive']).lower()}`。"
              "此状态不要求任何特定 verified／falsified 组合。", "",
              "- [机器结果](summary.json)",
              "- [输入、源码、工具与产物哈希清单](manifest.json)",
              "- 每个配置目录保留解析／证明命令、退出码、stdout、stderr、证明文件及 JSON/DOT 图。"]
    for case in cases:
        witness = summary["cases"][case].get("witness", {})
        if witness.get("status") == "extracted":
            lines.append(f"- {CASE_LABELS[case]}：[原生首次使用见证]({case}/witness.zh-CN.md)，"
                         f"[机器核对及原始 JSON 哈希]({case}/witness.json)。")
        elif witness.get("status") == "not_reachable":
            lines.append(f"- {CASE_LABELS[case]}：首次使用存在性查询返回 `falsified`，不生成见证。")
    if summary["problems"]:
        lines += ["", "本次完整性问题：", ""]
        lines.extend(f"- {problem}" for problem in summary["problems"])
    lines.append("")
    (evidence / "REPORT.zh-CN.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=180,
                        help="Hard timeout in seconds for each external command")
    parser.add_argument("--tamarin", default="tamarin-prover")
    parser.add_argument("--cases", nargs="+", choices=list(CASES), default=list(CASES),
                        help="Configurations to run; default includes all 3 zero-budget and 3 legacy controls")
    args = parser.parse_args()
    if os.name == "nt":
        parser.error("Run this script through WSL with Python 3")
    if args.timeout < 1:
        parser.error("--timeout must be positive")
    if len(args.cases) != len(set(args.cases)):
        parser.error("--cases must not contain duplicates")
    tamarin = shutil.which(args.tamarin)
    maude = shutil.which("maude")
    if not tamarin:
        parser.error(f"Tamarin not found: {args.tamarin}")
    if not maude:
        parser.error("Maude not found on PATH")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    evidence = HERE / "evidence" / f"zero-budget-{stamp}"
    evidence.mkdir(parents=True, exist_ok=False)
    inputs = evidence / "inputs"
    inputs.mkdir()
    tracked_inputs = {str(MODEL.relative_to(REPO)): MODEL,
                      str(RUNNER.relative_to(REPO)): RUNNER}
    tracked_inputs.update({relative: REPO / relative for relative in SOURCE_PATHS})
    input_hashes = {}
    for relative, original in tracked_inputs.items():
        target = inputs / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, target)
        input_hashes[relative] = {"live_sha256": digest(original),
                                  "snapshot_sha256": digest(target)}
    model_snapshot = inputs / MODEL.relative_to(REPO)
    tools_info = {}
    for name, executable in [("tamarin", tamarin), ("maude", maude)]:
        path = Path(executable).resolve()
        tools_info[name] = {"path": str(path), "sha256": digest(path)}
    version_tamarin = run([tamarin, "--version", "+RTS", "-N2", "-RTS"],
                          evidence, "tamarin-version", args.timeout)
    version_maude = run([maude, "--version"], evidence, "maude-version", args.timeout)
    git_head_record = run(["git", "rev-parse", "HEAD"], evidence, "git-head", args.timeout)
    git_status_record = run(["git", "status", "--short"], evidence, "git-status-before", args.timeout)
    commit = (evidence / "git-head.stdout.txt").read_text(encoding="utf-8").strip()
    manifest = {
        "created_utc": stamp, "repository_head": commit, "cases": args.cases,
        "model_scope": "A/B/C; two OTKs; ideal mTLS; C issuance credit 0 in ZERO_BUDGET, B credit 1; explicit OTK forwarding only",
        "model_sha256": digest(model_snapshot),
        "runner_sha256": digest(inputs / RUNNER.relative_to(REPO)),
        "source_sha256": {relative: input_hashes[relative]["snapshot_sha256"] for relative in SOURCE_PATHS},
        "input_hashes": input_hashes, "tools": tools_info,
        "tool_version_commands": {"tamarin": version_tamarin, "maude": version_maude},
        "inputs_changed_during_run": None, "tool_executables_changed_during_run": None,
    }
    save_json(evidence / "manifest.json", manifest)
    print(f"Evidence: {evidence}", flush=True)
    problems = []
    for label, record in [("tamarin version", version_tamarin), ("maude version", version_maude),
                          ("git HEAD", git_head_record), ("git status", git_status_record)]:
        if not command_ok(record):
            problems.append(f"{label}: command failed, timed out, or emitted a warning")
    for relative, hashes in input_hashes.items():
        if hashes["live_sha256"] != hashes["snapshot_sha256"]:
            problems.append(f"Input snapshot mismatch: {relative}")
    all_results = {}
    for case in args.cases:
        flags = CASES[case]
        lemma_types = dict(BASE_LEMMAS)
        if "-DZERO_BUDGET" in flags:
            lemma_types.update(ZERO_LEMMAS)
        directory = evidence / case
        directory.mkdir()
        base = [tamarin, *flags, "--quit-on-warning", "--derivcheck-timeout=30"]
        rts = ["+RTS", "-N2", "-RTS"]
        print(f"[{case}] parse", flush=True)
        parsed = run([*base, "--parse-only", str(model_snapshot), *rts],
                     directory, "parse", args.timeout)
        result = {"flags": flags, "requested_lemmas": lemma_types,
                  "parse": parsed, "results": {}, "witness": {"status": "not_applicable"}}
        all_results[case] = result
        if not command_ok(parsed):
            problems.append(f"{case}: parse failed, timed out, or emitted a warning")
            save_json(directory / "results.json", result)
            continue
        print(f"[{case}] prove {len(lemma_types)} lemmas", flush=True)
        proved = run([*base, "--prove", f"--output={directory / 'proof.spthy'}",
                      f"--output-json={directory / 'traces.json'}",
                      f"--output-dot={directory / 'traces.dot'}", str(model_snapshot), *rts],
                     directory, "verify", args.timeout)
        result["proof"] = proved
        output = (directory / "verify.stdout.txt").read_text(encoding="utf-8", errors="replace")
        rows = SUMMARY_PATTERN.findall(output)
        counts = Counter(lemma for lemma, _, _ in rows)
        for lemma, kind, verdict in rows:
            result["results"][lemma] = {"type": kind, "actual": verdict,
                                         "terminal": verdict in {"verified", "falsified"}}
            if lemma not in lemma_types:
                problems.append(f"{case}: unexpected result row: {lemma}")
            elif kind != lemma_types[lemma]:
                problems.append(f"{case}/{lemma}: query type mismatch: {kind}")
            if verdict not in {"verified", "falsified"}:
                problems.append(f"{case}/{lemma}: {verdict}")
        for lemma in lemma_types:
            if counts[lemma] != 1:
                problems.append(f"{case}/{lemma}: received {counts[lemma]} summary rows instead of one")
        if not command_ok(proved):
            problems.append(f"{case}: proof failed, timed out, or emitted a warning")
        for artifact in ["proof.spthy", "traces.json", "traces.dot"]:
            if not (directory / artifact).is_file() or (directory / artifact).stat().st_size == 0:
                problems.append(f"{case}: missing or empty native artifact: {artifact}")
        witness_row = result["results"].get("zero_budget_C_first_request_without_issue")
        if witness_row is not None:
            if witness_row["actual"] == "verified" and command_ok(proved):
                try:
                    result["witness"] = extract_witness(directory)
                except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
                    result["witness"] = {"status": "extraction_failed", "error": str(error)}
                    problems.append(f"{case}: native witness projection failed: {error}")
            elif witness_row["actual"] == "falsified":
                result["witness"] = {"status": "not_reachable",
                                       "note": "Existence query is falsified; no witness is fabricated."}
            else:
                result["witness"] = {"status": "unavailable", "actual": witness_row["actual"]}
        save_json(directory / "results.json", result)
        terminal = sum(row["terminal"] for row in result["results"].values())
        print(f"[{case}] {terminal}/{len(lemma_types)} terminal verdicts", flush=True)
    changed_inputs = []
    for relative, original in tracked_inputs.items():
        if not original.is_file() or digest(original) != input_hashes[relative]["snapshot_sha256"]:
            changed_inputs.append(relative)
    changed_tools = []
    for name, info in tools_info.items():
        path = Path(info["path"])
        if not path.is_file() or digest(path) != info["sha256"]:
            changed_tools.append(name)
    manifest["inputs_changed_during_run"] = changed_inputs
    manifest["tool_executables_changed_during_run"] = changed_tools
    if changed_inputs:
        problems.append(f"Inputs changed during run: {changed_inputs}")
    if changed_tools:
        problems.append(f"Tool executables changed during run: {changed_tools}")
    summary = {
        "cases": all_results, "problems": problems, "all_conclusive": not problems,
        "requested_query_count": sum(len(r["requested_lemmas"]) for r in all_results.values()),
        "terminal_query_count": sum(
            1 for r in all_results.values() for lemma, row in r["results"].items()
            if lemma in r["requested_lemmas"] and row["type"] == r["requested_lemmas"][lemma]
            and row["terminal"]),
        "note": "No desired verdicts are encoded. A falsified safety lemma or an unreachable existence query is a terminal research result, not a command failure.",
    }
    save_json(evidence / "summary.json", summary)
    write_report(evidence, args.cases, summary)
    manifest["artifacts"] = {
        str(path.relative_to(evidence)): digest(path)
        for path in sorted(evidence.rglob("*"))
        if path.is_file() and path != evidence / "manifest.json"
    }
    save_json(evidence / "manifest.json", manifest)
    for problem in problems:
        print(f"INTEGRITY/COMPLETENESS: {problem}", file=sys.stderr)
    print("ALL RESULTS CONCLUSIVE" if not problems else "INCOMPLETE OR EVIDENCE ISSUE", flush=True)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
