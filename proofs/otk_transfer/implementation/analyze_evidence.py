"""Independently audit a completed E2 archive and write an exclusive review.

Uses only the Python standard library. Reads the original evidence and live
sources, never alters them, and records both verified and falsified neutrally.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import platform
import re
import subprocess
import tarfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REVISION = "7372111bea150e32cee390a616849316d2780bfc"
CASE_FLAGS = {
    "scenario_A_budget1": [],
    "scenario_B_budget0": ["-DZERO_BUDGET"],
    "control_no_forward": ["-DZERO_BUDGET", "-DNO_FORWARD"],
    "control_receiver_denies": ["-DZERO_BUDGET", "-DDENY_C"],
    "control_ACT_quota0": ["-DZERO_BUDGET", "-DACT_ZERO_QUOTA"],
    "control_no_forward_budget1": ["-DNO_FORWARD"],
    "control_both_deny_budget1": ["-DDENY_C_BOTH"],
    "control_both_deny_budget0": ["-DZERO_BUDGET", "-DDENY_C_BOTH"],
}
IMPLEMENTATION_CASES = ["scenario_A_budget1", "scenario_B_budget0", "control_receiver_denies"]
EXISTS = {"normal_B_completes", "normal_C_completes", "transfer_after_C_exhaustion_completes"}
BASE = {name: "exists-trace" for name in EXISTS}
BASE.update({name: "all-traces" for name in [
    "provider_per_sender_issuance_limit", "provider_issues_each_OTK_once",
    "receiver_consumes_each_OTK_once", "accepted_request_has_matching_token_and_decryption",
    "long_term_keys_not_disclosed", "successful_use_requires_issue_to_same_sender",
    "sender_uses_at_most_one_distinct_OTK", "accepted_application_has_positive_ACT_quota",
    "accepted_application_has_backend_execution", "backend_requires_matching_token_decryption",
]})
ZERO = {"zero_budget_C_never_issued": "all-traces", "zero_budget_C_uses_zero_OTKs": "all-traces",
        "zero_budget_C_first_request_without_issue": "exists-trace"}
ACT_ZERO = {"zero_ACT_quota_C_token_decrypted_and_application_rejected": "exists-trace",
            "zero_ACT_quota_prevents_backend_execution": "all-traces"}
RESULT_RE = re.compile(
    r"^\s*(\w+)\s+\((all-traces|exists-trace)\):\s*"
    r"(verified|falsified|analysis incomplete)\b", re.M)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def safe_child(base, relative):
    candidate = (base / relative).resolve()
    if not candidate.is_relative_to(base.resolve()):
        raise ValueError("Archive path escapes its root: " + str(relative))
    return candidate


def need(condition, label, problems):
    if not condition:
        problems.append(label)
    return bool(condition)


def pinned_files():
    command = ["git", "archive", "--format=tar", REVISION, "saga", "agent_backend",
               "config.yaml", "requirements.txt"]
    packed = subprocess.check_output(command, cwd=ROOT, timeout=30)
    with tarfile.open(fileobj=io.BytesIO(packed)) as archive:
        return {item.name: archive.extractfile(item).read() for item in archive.getmembers()
                if item.isfile() and (item.name.endswith(".py")
                    or item.name in {"config.yaml", "requirements.txt"})}


def audit_archive(evidence, manifest, problems):
    artifacts = manifest["artifact_sha256"]
    actual = {p.relative_to(evidence).as_posix() for p in evidence.rglob("*")
              if p.is_file() and p != evidence / "manifest.json"}
    need(actual == set(artifacts), "Original artifact inventory is incomplete or has extra files", problems)
    for relative, expected in artifacts.items():
        path = safe_child(evidence, relative)
        need(path.is_file() and sha(path) == expected, "Artifact hash mismatch: " + relative, problems)
    need(manifest.get("revision") == REVISION, "Wrong reference revision", problems)
    pinned = pinned_files()
    bindings = manifest["source_bindings"]
    need(set(pinned) == set(bindings), "Pinned source inventory differs from manifest", problems)
    for relative, binding in bindings.items():
        archived = safe_child(evidence / "inputs" / "reference", relative)
        live = safe_child(ROOT, relative)
        blob = pinned.get(relative)
        need(blob is not None and archived.is_file() and archived.read_bytes() == blob,
             "Archived reference differs from actual pinned Git bytes: " + relative, problems)
        need(archived.is_file() and sha(archived) == binding["pinned_sha256"],
             "Pinned source hash mismatch: " + relative, problems)
        need(live.is_file() and sha(live) == binding["working_sha256"],
             "Live production source drift: " + relative, problems)
        if blob is not None and live.is_file():
            lf = blob.replace(b"\r\n", b"\n")
            need(live.read_bytes() in {blob, lf, lf.replace(b"\n", b"\r\n")},
                 "Production differs beyond uniform EOL encoding: " + relative, problems)
    for relative, expected in manifest.get("experiment_inputs", {}).items():
        live = safe_child(ROOT, relative)
        archived = safe_child(evidence / "inputs", relative)
        need(live.is_file() and sha(live) == expected, "Live experiment input drift: " + relative, problems)
        need(archived.is_file() and sha(archived) == expected, "Experiment snapshot mismatch: " + relative, problems)
    need(manifest.get("all_completed") is True and not manifest.get("problems"),
         "Original runner did not report a complete execution", problems)
    need(not manifest.get("inputs_changed_during_run"), "Original run reports changed inputs", problems)
    return {"artifact_count": len(artifacts), "source_binding_count": len(bindings),
            "experiment_input_count": len(manifest.get("experiment_inputs", {})),
            "actual_pinned_Git_revision": REVISION}


def audit_implementation(evidence, manifest, problems):
    cases = {}
    need([c["case_id"] for c in manifest["cases"]] == IMPLEMENTATION_CASES,
         "Implementation case inventory mismatch", problems)
    for case_name in IMPLEMENTATION_CASES:
        directory = evidence / "cases" / case_name
        result = read(directory / "result.json")
        events = [json.loads(line) for line in (directory / "events.jsonl").read_text(encoding="utf-8").splitlines()]
        need([e["seq"] for e in events] == list(range(1, len(events) + 1)),
             case_name + ": event sequence is incomplete", problems)
        need(all(e["case_id"] == case_name for e in events), case_name + ": wrong event identity", problems)
        need(result.get("execution_status") == "completed", case_name + ": incomplete worker result", problems)
        calls = [e for e in events if e["stage"] == "backend_call"]
        need(len(calls) == len(result["backend_calls"]), case_name + ": backend event/record count mismatch", problems)
        for event, recorded in zip(calls, result["backend_calls"]):
            need(all(event.get(k) == v for k, v in recorded.items()),
                 case_name + ": backend event/record content mismatch", problems)
        accepted = 0
        for session in result["sessions"]:
            reply = session.get("application_response") or {}
            derived = (bool(reply) and session["backend_delta"] == 1
                       and reply.get("ACT_sha256") == session.get("ACT_sha256")
                       and reply.get("msg") == "E2_ACK:" + session.get("application_query", ""))
            need(derived == session["application_accepted"],
                 case_name + ": derived application result differs from record", problems)
            accepted += derived
            if session["ACT_received"]:
                need(session["decrypt_matches_A_record"] == (
                    session["decrypted_ACT"] == session["A_ACT_before_application"]),
                    case_name + ": decryption equality flag contradicts metadata", problems)
            need(session["receiver_thread_terminated"], case_name + ": receiver thread did not terminate", problems)
        need(accepted == result["C_application_success_count"], case_name + ": accepted-count mismatch", problems)
        derived_issues = {label: sum(len(a["released_OTK_fingerprints"])
                         for a in result["access_attempts"] if a["sender"] == label and a["HTTP_status"] == 200)
                         for label in ("B", "C")}
        need(derived_issues == result["Provider_issuance_counts"], case_name + ": issuance-count mismatch", problems)
        for relative, expected in result.get("loaded_production_modules", {}).items():
            need(relative in manifest["source_bindings"]
                 and expected == manifest["source_bindings"][relative]["working_sha256"],
                 case_name + ": unbound loaded production module " + relative, problems)
        cases[case_name] = {"result": result, "backend_event_count": len(calls),
            "provider_TLS_versions": sorted({e["tls_version"] for e in events if e["stage"] == "provider_mtls_request"}),
            "receiver_TLS_versions": sorted({e["tls_version"] for e in events if e["stage"] == "receiver_mtls_connection"})}
    return cases


def audit_models(evidence, problems):
    summary = read(evidence / "model" / "summary.json")
    need(set(summary["cases"]) == set(CASE_FLAGS), "Model case inventory mismatch", problems)
    total = 0
    for name, flags in CASE_FLAGS.items():
        directory = evidence / "model" / name
        recorded = read(directory / "results.json")
        expected_types = dict(BASE)
        if "-DZERO_BUDGET" in flags:
            expected_types.update(ZERO)
        if "-DACT_ZERO_QUOTA" in flags:
            expected_types.update(ACT_ZERO)
        parsed = (directory / "parse.stdout.txt").read_text(encoding="utf-8")
        declarations = re.findall(r"^lemma\s+(\w+)\s*:\s*(all-traces|exists-trace)\b", parsed, re.M)
        need(len(declarations) == len(dict(declarations)) and dict(declarations) == expected_types,
             name + ": parsed query names/types differ from source-bound inventory", problems)
        rows = RESULT_RE.findall((directory / "verify.stdout.txt").read_text(encoding="utf-8"))
        need(len(rows) == len({row[0] for row in rows}) == len(expected_types),
             name + ": missing/duplicate raw verdict rows", problems)
        native = {lemma: {"type": kind, "actual": verdict} for lemma, kind, verdict in rows}
        need(set(native) == set(expected_types), name + ": native lemma names mismatch", problems)
        for lemma, row in native.items():
            need(row["type"] == expected_types.get(lemma), name + ": native type mismatch " + lemma, problems)
            need(row["actual"] in {"verified", "falsified"}, name + ": incomplete analysis " + lemma, problems)
        need(recorded["results"] == native == summary["cases"][name]["results"],
             name + ": raw/individual/consolidated verdicts differ", problems)
        need(recorded.get("parsed_query_types") == expected_types, name + ": recorded parsed types mismatch", problems)
        need(recorded.get("flags") == flags, name + ": macro flags mismatch", problems)
        for label in ("parse", "verify"):
            command = read(directory / (label + ".command.json"))
            need(command.get("exit_code") == 0 and not command.get("timeout"),
                 name + ": failed or timed-out " + label, problems)
        need(not re.search(r"\bby\s+sorry\b", (directory / "proof.spthy").read_text(encoding="utf-8")),
             name + ": unfinished proof leaf", problems)
        total += len(native)
    archived_model = evidence / "inputs" / "proofs/otk_transfer/implementation/saga_otk_source.spthy"
    need(summary.get("model_sha256") == sha(archived_model), "Model summary refers to different input bytes", problems)
    need(summary.get("all_conclusive") is True and not summary.get("problems"),
         "Original model verification was incomplete", problems)
    need(summary.get("query_count") == total, "Model query total differs from raw output", problems)
    return summary


def atom(term):
    if "jgnConst" in term:
        return term["jgnConst"]
    if "jgnFunct" in term:
        return term["jgnFunct"] + "(" + ",".join(atom(p) for p in term.get("jgnParams", [])) + ")"
    raise ValueError("Unknown native term shape: " + str(term))


def reachable(first, last, edges):
    reached, pending = {first}, [first]
    while pending:
        node = pending.pop()
        for source, target in edges:
            if source == node and target not in reached:
                reached.add(target)
                pending.append(target)
    return first != last and last in reached


def project_witness(evidence, output, model_summary, case, lemma, problems):
    verdict = model_summary["cases"][case]["results"][lemma]["actual"]
    if verdict != "verified":
        return {"status": "no_witness", "actual": verdict,
                "note": "An existence query without verified does not produce an invented witness."}
    source = evidence / "model" / case / "traces.json"
    native = read(source)
    pattern = re.compile(r"(?:^|_)" + re.escape(lemma) + r"(?:-|$)")
    graphs = [g for g in native["graphs"] if pattern.search(g["jgLabel"])]
    if len(graphs) != 1:
        problems.append(case + ": verified witness graph count is " + str(len(graphs)))
        return {"status": "projection_failed", "graph_count": len(graphs)}
    graph = graphs[0]
    nodes = {n["jgnId"]: n for n in graph["jgNodes"] if n["jgnType"] == "isProtocolRule"}
    edges = {(e["jgeSource"].split(":")[0], e["jgeTarget"].split(":")[0]) for e in graph["jgEdges"]}
    edges = {(a, b) for a, b in edges if a in nodes and b in nodes and a != b}
    less_edges = {(e["jgeSource"].split(":")[0], e["jgeTarget"].split(":")[0])
                  for e in graph["jgEdges"] if e["jgeRelation"] == "LessAtoms"}
    events = [{"node": node["jgnId"], "name": act["jgnFactName"],
               "terms": [atom(t) for t in act["jgnFactTerms"]], "show": act["jgnFactShow"]}
              for node in nodes.values() for act in node["jgnMetadata"]["jgnActs"]]

    def selected(name, prefix=()):
        return [e for e in events if e["name"] == name and e["terms"][:len(prefix)] == list(prefix)]

    issues_b = selected("ProviderIssue", ("'A'", "'B'"))
    issues_c = selected("ProviderIssue", ("'A'", "'C'"))
    accepts = selected("RequestAccepted", ("'A'", "'C'"))
    expected_accepts = 2 if case == "scenario_A_budget1" else 1
    checks = {
        "one_B_issuance": len(issues_b) == 1,
        "C_issuances_match_queried_scenario": len(issues_c) == (1 if expected_accepts == 2 else 0),
        "C_acceptance_count_matches_queried_scenario": len(accepts) == expected_accepts,
        "C_acceptances_use_distinct_OTKs": len({e["terms"][2] for e in accepts}) == expected_accepts,
    }
    for event_name in ("ReceiverTokenIssued", "ClientDecryptedToken", "BackendExecuted"):
        matching = selected(event_name, ("'A'", "'C'"))
        checks[event_name + "_bindings_match_acceptance"] = Counter(tuple(e["terms"]) for e in matching) == Counter(tuple(e["terms"]) for e in accepts)
    quotas = selected("AcceptedACTQuota", ("'A'", "'C'"))
    checks["all_accepted_ACTs_debit_q50_to_q49"] = (
        len(quotas) == len(accepts) and all(e["terms"][-2:] == ["'q50'", "'q49'"] for e in quotas)
        and Counter(tuple(e["terms"][:5]) for e in quotas) == Counter(tuple(e["terms"]) for e in accepts))
    initial = selected("ACTInitialQuota", ("'A'", "'C'"))
    checks["all_initial_ACT_quotas_are_q50"] = (len(initial) == len(accepts)
        and all(e["terms"][-1] == "'q50'" for e in initial))
    checks["backend_event_shares_acceptance_step_in_abstraction"] = all(any(
        e["node"] == accepted["node"] and e["terms"] == accepted["terms"]
        for e in selected("BackendExecuted")) for accepted in accepts)
    forwarded = selected("ForwardOTK", ("'A'", "'B'", "'C'"))
    received = selected("ForwardReceived", ("'A'", "'B'", "'C'"))
    checks["one_matching_B_to_C_public_OTK_transfer"] = (len(issues_b) == len(forwarded) == len(received) == 1
        and issues_b[0]["terms"][2] == forwarded[0]["terms"][3] == received[0]["terms"][3]
        and any(e["terms"][2] == issues_b[0]["terms"][2] for e in accepts))
    status, reason = (("'404'", "'depleted_positive_budget'") if expected_accepts == 2
                      else ("'403'", "'initial_zero_budget'"))
    denials = selected("ProviderHTTPStatus", ("'A'", "'C'", status, reason))
    common_denials = selected("ProviderRejectExhausted", ("'A'", "'C'"))
    checks["queried_exact_HTTP_denial_present"] = bool(denials)
    checks["denial_and_common_event_share_node"] = all(any(d["node"] == e["node"] for e in common_denials) for d in denials)
    checks["native_LessAtoms_places_denial_before_B_issue"] = bool(issues_b) and any(
        reachable(d["node"], issues_b[0]["node"], less_edges) for d in denials)
    if expected_accepts == 2:
        checks["C_own_application_precedes_denial"] = len(issues_c) == 1 and any(
            e["terms"][2] == issues_c[0]["terms"][2]
            and reachable(e["node"], d["node"], less_edges) for e in accepts for d in denials)
    else:
        checks["single_C_acceptance_is_first_and_C_never_issued_in_witness"] = len(accepts) == 1 and not issues_c
    for check, passed in checks.items():
        need(passed, case + ": native witness check failed: " + check, problems)
    remaining, ordered = set(nodes), []
    while remaining:
        ready = sorted(n for n in remaining if not any(a in remaining and b == n for a, b in edges))
        if not ready:
            raise ValueError(case + ": cyclic native protocol graph")
        ordered.extend(ready)
        remaining.difference_update(ready)
    rows = [{"node": n, "rule": nodes[n]["jgnLabel"],
             "actions": [a["jgnFactShow"] for a in nodes[n]["jgnMetadata"]["jgnActs"]]} for n in ordered]
    projection = {"status": "extracted", "lemma": lemma, "actual": verdict,
        "source_relative_to_evidence": source.relative_to(evidence).as_posix(), "source_sha256": sha(source),
        "graph_label": graph["jgLabel"], "checks": checks,
        "provider_issue_counts": {"B": len(issues_b), "C": len(issues_c)},
        "C_acceptance_count": len(accepts), "C_backend_event_count": len(selected("BackendExecuted", ("'A'", "'C'"))),
        "observed_HTTP_denials": denials, "C_acceptance_bindings": accepts,
        "nodes_one_topological_order": rows, "native_edges": graph["jgEdges"],
        "boundary": "One legal topological order of the native partial schedule, not a unique total schedule. Backend events share the acceptance rule and do not independently prove Python backend execution."}
    write_json(output / (case + ".witness.json"), projection)
    lines = ["# 原生 Tamarin 见证投影：" + case, "", "引理：`" + lemma + "`；原生结果：`" + verdict + "`。", "",
             "下表直接投影原生 JSON 图，为一种合法拓扑顺序，不表示唯一的全局执行顺序。"
             "HTTP、ACT 额度与后端事件属于符号模型；Python 的实际后端调用须读取单独的实现日志。", "",
             "| 节点 | 规则 | 原生动作事件 |", "|---|---|---|"]
    for row in rows:
        lines.append("| `" + row["node"] + "` | `" + row["rule"] + "` | "
                     + ("<br>".join("`" + a + "`" for a in row["actions"]) or "内部状态步骤") + " |")
    with (output / (case + ".witness.zh-CN.md")).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines) + "\n")
    return projection


def cell(value):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("|", "\\|").replace("\n", "<br>")


def report(evidence, output, audit):
    lines = ["# E2：源码、实际运行与 Tamarin 的独立核对报告", "",
        "固定参考版本：`" + REVISION + "`。原始证据目录：`" + evidence.name + "`。", "",
        "本报告从已完成的原始日志、元数据与原生轨迹生成，未预置安全性质应当成立或失败。"
        "原始证据未改写；本次审计的完整性结论为 **" + ("通过" if audit["all_checks_completed"] else "存在未完成／一致性问题") + "**。", "",
        "## 实现的实际观察", "",
        "| 场景 | C 的 Provider／A 联系预算 | C 被拒绝的 HTTP 状态与正文 | Provider 实际发放 B／C | C 成功应用数 | A 后端真实调用数 |", "|---|---|---|---|---|---|"]
    for name, data in audit["implementation"].items():
        result = data["result"]
        denials = [{"status": a["HTTP_status"], "body": a["body"]} for a in result["access_attempts"] if a["sender"] == "C" and a["HTTP_status"] != 200]
        lines.append("| `" + name + "` | " + cell([result["C_Provider_budget"], result["C_receiver_budget"]])
            + " | " + cell(denials) + " | " + cell(result["Provider_issuance_counts"])
            + " | " + str(result["C_application_success_count"]) + " | " + str(data["backend_event_count"]) + " |")
    lines += ["", "### 每次 ACT 与应用请求", "",
        "| 场景／请求 | OTK 原领取者 | ACT 初始额度 | A 受理后额度 | 解密内容等于 A 初始存储 | 后端增量 | 实际结果 |", "|---|---|---|---|---|---|---|"]
    for name, data in audit["implementation"].items():
        for session in data["result"]["sessions"]:
            lines.append("| `" + name + "/" + session["attempt"] + "` | " + cell(session["OTK_original_recipient"])
                + " | " + cell(session.get("ACT_initial_request_quota", "未收到 ACT"))
                + " | " + cell((session.get("A_ACT_after_application") or {}).get("communication_quota", "不适用"))
                + " | " + cell(session.get("decrypt_matches_A_record", "不适用"))
                + " | " + str(session["backend_delta"]) + " | " + cell(session["outcome"]) + " |")
    lines += ["", "场景 A 的 404 应与场景 B 初始零预算的 403 分别解释。原始状态还保存拒绝时的全局 OTK 池，"
        "便于检查拒绝是否发生在仍有 OTK 的情况下。借用的公有 OTK 在转交前是否仍在 A 本地未消费、"
        "提交者 C 的身份/PAC、完整 ACT 元数据和各次响应均可在原始各场景 `result.json`、`events.jsonl` 中复核。", "",
        "## Tamarin 的实际结果", "",
        "`verified`／`falsified` 的解释取决于查询类型：存在性查询的 `verified` 为找到见证，"
        "`falsified` 为无该轨迹；全轨迹查询的 `falsified` 才表示存在安全反例。", "",
        "| 引理 | 类型 | A：预算1 | B：预算0 | 移除转交 | 仅 A 拒绝 C | 反事实 ACT=0 |", "|---|---|---|---|---|---|---|"]
    model = audit["model"]
    for lemma in [*BASE, *ZERO, *ACT_ZERO]:
        kind = {**BASE, **ZERO, **ACT_ZERO}[lemma]
        values = [model["cases"][name]["results"].get(lemma, {}).get("actual", "未编入该配置") for name in CASE_FLAGS]
        lines.append("| `" + lemma + "` | `" + kind + "` | " + " | ".join("`" + v + "`" for v in values) + " |")
    lines += ["", "实际终局查询总数：**" + str(model["query_count"]) + "**。"
        "原生解析声明、查询类型、stdout 结论、单配置结果及汇总均已相互核对。", "",
        "### 原生见证", ""]
    for name, projection in audit["witnesses"].items():
        if projection["status"] == "extracted":
            lines.append("- `" + name + "`：[原生见证投影](" + name + ".witness.zh-CN.md)，[原生 JSON 哈希与机器核对](" + name + ".witness.json)。")
        else:
            lines.append("- `" + name + "`：" + cell(projection) + "。")
    lines += ["", "## 对应关系与解释边界", "",
        "实现实验使用真实 loopback HTTPS/mTLS、TLS 1.3 Agent 通道、未修改的 Provider `/access`、"
        "接收端身份／签名验证、DH/HKDF、ACT 加解密、token_is_valid、receive_conversation 和额度扣减。"
        "实际的 `local_agent.run` 由确定性的计数 LocalAgent 实现，返回普通无害响应；这里计数的是生产调用点的实际执行。", "",
        "CA、注册记录和签名材料为本地预置夹具；没有执行完整在线注册。发起端是使用生产 Agent.send/recv、"
        "C 自身证书/card/PAC/私钥和生产解密／存储函数的脚本；有界 TLS 监听器调用未修改的接收端 handler。"
        "它没有运行完整 Agent.connect/listen 生命周期，也没有调用外部 LLM、工具或部署服务。", "",
        "源码 ACT 初始请求额度独立取 Q_MAX=50。联系预算0和 ACT 请求额度0是两种不同状态。"
        "ACT_ZERO_QUOTA 只属于独立反事实模型对照，不能当作参考实现主实验的默认参数或实际运行结果。", "",
        "符号模型仅覆盖固定 A/B/C、两个 OTK、固定联系预算、理想身份绑定和 TLS、及时的首次普通应用。"
        "它把首次受理、50→49 扣减和正常返回的后端执行压缩为同一步；因此"
        "accepted_application_has_backend_execution 是该抽象的直接事件对应，不能单独证明 Python 原子性或后端可用性。"
        "实际后端执行由上面的独立 Python 日志支持。未展开注册、策略变更、撤销、50次全部请求、"
        "客户端扣减、并发、过期或任意恶意参与方；没有建立源码到模型的形式化精化证明。", "",
        "## 证据完整性", "",
        "- 原始 manifest SHA-256：`" + audit["original_manifest_sha256"] + "`。",
        "- 原始产物核对数：" + str(audit["archive"]["artifact_count"]) + "；固定 Git 源码／当前工作文件核对数：" + str(audit["archive"]["source_binding_count"]) + "。",
        "- 审计机器数据：[analysis.json](analysis.json)。原始输入和日志保持原样；该哈希绑定不是独立签名或外部认证。"]
    if audit["problems"]:
        lines += ["", "一致性／完整性问题：", ""] + ["- " + problem for problem in audit["problems"]]
    with (output / "REPORT.zh-CN.md").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    evidence = args.evidence.resolve()
    if evidence.parent != (HERE / "evidence").resolve():
        parser.error("--evidence must name one original archive under this directory's evidence/")
    manifest_path = evidence / "manifest.json"
    manifest = read(manifest_path)
    output = HERE / "audit" / evidence.name
    output.mkdir(parents=True, exist_ok=False)
    (output / ".gitattributes").write_text("* -text\n", encoding="utf-8")
    audit = {"created_utc": datetime.now(timezone.utc).isoformat(), "evidence": str(evidence),
             "original_manifest_sha256": sha(manifest_path), "auditor_sha256": sha(Path(__file__)),
             "python": platform.python_version(), "problems": [], "archive": {},
             "implementation": {}, "model": {"cases": {}, "query_count": 0}, "witnesses": {}}
    try:
        audit["archive"] = audit_archive(evidence, manifest, audit["problems"])
        audit["implementation"] = audit_implementation(evidence, manifest, audit["problems"])
        audit["model"] = audit_models(evidence, audit["problems"])
        for case, lemma in [("scenario_A_budget1", "transfer_after_C_exhaustion_completes"),
                            ("scenario_B_budget0", "zero_budget_C_first_request_without_issue")]:
            audit["witnesses"][case] = project_witness(evidence, output, audit["model"], case, lemma, audit["problems"])
        need(sha(manifest_path) == audit["original_manifest_sha256"], "Original manifest changed during audit", audit["problems"])
    except Exception as error:
        audit["problems"].append(type(error).__name__ + ": " + str(error))
    audit["all_checks_completed"] = not audit["problems"]
    # A partial audit still gets machine data. A full report requires the
    # original complete schema, so report errors are recorded explicitly.
    try:
        report(evidence, output, audit)
    except Exception as error:
        audit["problems"].append("Report generation: " + type(error).__name__ + ": " + str(error))
        audit["all_checks_completed"] = False
    audit["audit_artifact_sha256"] = {p.relative_to(output).as_posix(): sha(p) for p in sorted(output.rglob("*")) if p.is_file()}
    write_json(output / "analysis.json", audit)
    print("Audit: " + str(output))
    print("INTEGRITY CHECKS COMPLETE" if audit["all_checks_completed"] else "INCOMPLETE: " + "; ".join(audit["problems"]))
    return 0 if audit["all_checks_completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
