"""Cross-check the current round's stdout, proofs, command logs and trace exports."""

import ast
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


IMPL = Path("proofs/otk_transfer/implementation")
PREVIOUS = IMPL / "merge-validation/diagnostic/native"
E1 = IMPL.parent / "evidence/zero-budget-20261204T063709954991Z"
E2 = IMPL / "evidence/20261204T071700532503Z/model"
MODEL = IMPL / "saga_otk_source.spthy"
E1_TO_CASE = {
    "forwarding": "scenario_A_budget1",
    "zero_budget": "scenario_B_budget0",
    "no_forwarding": "control_no_forward_budget1",
    "zero_budget_no_forwarding": "control_no_forward",
    "deny_C": "control_both_deny_budget1",
    "zero_budget_deny_C": "control_both_deny_budget0",
}
VERDICT = re.compile(r"^[ \t]*(\w+) \((exists-trace|all-traces)\): (verified|falsified|analysis incomplete)\b", re.M)
FORMULA = re.compile(r'^lemma\s+(\w+)\s*:\s*(?:(all-traces|exists-trace)\s*)?"([^"]+)"', re.M)
WARNING = re.compile(r"^\s*(?:warning|error|fatal)\b", re.M | re.I)
KEY_QUERIES = (
    "normal_B_completes", "normal_C_completes", "transfer_after_C_exhaustion_completes",
    "successful_use_requires_issue_to_same_sender", "sender_uses_at_most_one_distinct_OTK",
    "zero_budget_C_never_issued", "zero_budget_C_uses_zero_OTKs",
    "zero_budget_C_first_request_without_issue", "accepted_application_has_positive_ACT_quota",
    "zero_ACT_quota_C_token_decrypted_and_application_rejected",
    "zero_ACT_quota_prevents_backend_execution",
)


def read(path):
    return path.read_text(encoding="utf-8")


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def binding(path, name):
    for node in ast.parse(read(path)).body:
        if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == name for target in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(f"Missing {name} in {path}")


def verdicts(text):
    return {name: {"type": kind, "actual": outcome} for name, kind, outcome in VERDICT.findall(text)}


def formulas(text):
    return [(name, kind or "all-traces", formula) for name, kind, formula in FORMULA.findall(text)]


def event_terms(graph, event, sender):
    return {terms[2].get("jgnShow", terms[2].get("jgnConst"))
            for node in graph["jgNodes"]
            for fact in (node.get("jgnMetadata") or {}).get("jgnActs", [])
            if fact["jgnFactName"] == event
            for terms in [fact["jgnFactTerms"]]
            if terms[1].get("jgnConst") == sender}


def main(archive):
    problems = []

    def require(condition, message):
        if not condition:
            problems.append(message)

    summary = load(archive / "summary.json")
    prior = load(PREVIOUS / "summary.json")
    source = load(archive / "source-and-history.json")
    checker = load(archive / "regression.stdout.json")
    inputs = archive / "inputs"
    expected_flags = binding(inputs / "verify_model.py", "CASES")
    expected_counts = binding(inputs / "check_merge_results.py", "COUNTS")
    require(expected_flags == binding(inputs / "analyze_evidence.py", "CASE_FLAGS")
            and set(expected_flags) == set(expected_counts)
            and binding(inputs / "check_merge_results.py", "MAP") == E1_TO_CASE,
            "Runner and auditors have differing case inventories")
    archived_model = inputs / MODEL.name
    historical_model = E2.parent / "inputs" / IMPL / MODEL.name
    definitions = formulas(read(archived_model))
    require(len(definitions) == 18 and definitions == formulas(read(historical_model)),
            "The 18 E2 formula definitions differ")
    restrictions = re.compile(r'^(?:restriction|axiom)\s+(\w+)\s*:\s*"([^"]+)"', re.M)
    require(restrictions.findall(read(archived_model)) == restrictions.findall(read(historical_model))
            == [("UniqueSetup", "All #i #j. Setup() @i & Setup() @j ==> #i = #j")]
            and "_restrict" not in read(archived_model), "Restriction inventory differs")
    require(sha(MODEL) == sha(archived_model) == summary["model_sha256"] == source["model_sha256"]
            == prior["model_sha256"] and not source["problems"], "Model/source binding differs")
    require(summary["all_conclusive"] and not summary["problems"] and summary["query_count"] == 121
            and set(summary["cases"]) == set(expected_flags), "Native summary is not complete")
    require(read(archive / "runner.exit-code.txt").strip() == "0"
            and not read(archive / "runner.stderr.txt"), "Native runner reported an exception")
    require(load(archive / "runner.argv.json") ==
            ["python3", "-B", str(IMPL / "verify_model.py"), "--model", str(MODEL),
             "--output", str(archive), "--timeout", "180"], "Run invocation does not bind the new output path")
    require(checker["passed"] and checker["compared_queries"] == {"E1": 69, "E2": 79}
            and not checker["problems"] and read(archive / "regression.exit-code.txt").strip() == "0"
            and not read(archive / "regression.stderr.txt"), "Original regression checker failed")
    for tool, version in (("tamarin", "Tamarin version 1.12.0"), ("maude", "3.5.1")):
        stamp = archive / (tool + "-version")
        record = load(stamp.with_suffix(".command.json"))
        require(version in read(stamp.with_suffix(".stdout.txt")) and not record["timeout"]
                and record["exit_code"] == 0
                and not WARNING.search(read(stamp.with_suffix(".stderr.txt")))
                and sha(Path(summary["tools"][tool]["path"])) == summary["tools"][tool]["sha256"],
                f"{tool}: version command or executable hash failed")

    per_case = {}
    raw_results = {}
    for case, macros in expected_flags.items():
        folder = archive / case
        parsed = folder / "parse.stdout.txt"
        proof = read(folder / "proof.spthy")
        stdout = read(folder / "verify.stdout.txt")
        rows = verdicts(stdout)
        raw_results[case] = rows
        recorded = summary["cases"][case]
        parsed_formulas = formulas(read(parsed))
        count = expected_counts[case]
        require(len(VERDICT.findall(stdout)) == len(rows) == len(parsed_formulas) == count
                and all(row["actual"] in {"verified", "falsified"} for row in rows.values())
                and rows == recorded["results"] and load(folder / "results.json") == recorded
                and {name: kind for name, kind, _ in parsed_formulas}
                == recorded["parsed_query_types"] == {name: row["type"] for name, row in rows.items()},
                f"{case}: raw, parsed and recorded query rows differ")
        require(formulas(proof) == parsed_formulas and
                "All wellformedness checks were successful" in proof and
                not re.search(r"\b(?:sorry|analysis incomplete)\b", proof),
                f"{case}: proof is incomplete or lacks a positive wellformedness check")
        require(parsed.read_bytes() == (PREVIOUS / case / "parse.stdout.txt").read_bytes()
                and rows == prior["cases"][case]["results"],
                f"{case}: formal run and prior diagnostic differ")
        historical_parse = E2 / case / "parse.stdout.txt"
        if historical_parse.is_file():
            require(parsed.read_bytes() == historical_parse.read_bytes(),
                    f"{case}: formal parser output differs from E2")
        base = [*macros, "--quit-on-warning", "--derivcheck-timeout=30"]
        for mode, field in (("parse", "parse"), ("verify", "proof")):
            command = load(folder / f"{mode}.command.json")
            arguments = ["--parse-only"] if mode == "parse" else [
                "--prove", "--output=" + str(folder / "proof.spthy"),
                "--output-json=" + str(folder / "traces.json"),
                "--output-dot=" + str(folder / "traces.dot"),
            ]
            require(command == recorded[field] and recorded["flags"] == macros
                    and command["exit_code"] == 0 and not command["timeout"]
                    and command["command"][1:] == base + arguments + [str(MODEL), "+RTS", "-N2", "-RTS"]
                    and Path(command["command"][0]).resolve() == Path(summary["tools"]["tamarin"]["path"]),
                    f"{case}: invocation differs or failed for {mode}")
            stderr = read(folder / f"{mode}.stderr.txt")
            require(not WARNING.search(stderr) and not WARNING.search(read(folder / f"{mode}.stdout.txt"))
                    and ("Theory loaded" if mode == "parse" else "Theory closed") in stderr,
                    f"{case}: indicated warnings or missing phase marker for {mode}")

        graphs = load(folder / "traces.json")["graphs"]
        labels = [graph["jgLabel"] for graph in graphs]
        dot_file = folder / "traces.dot"
        dot = subprocess.run(["dot", "-Tdot", "-o", "/dev/null", str(dot_file)],
                             capture_output=True, text=True, check=False)
        require(dot.returncode == 0 and not dot.stderr
                and labels == re.findall(r'^digraph "([^"]+)" \{', read(dot_file), re.M),
                f"{case}: JSON or DOT trace export invalid")
        traces = {name for name, row in rows.items() if (row["type"], row["actual"])
                  in {("exists-trace", "verified"), ("all-traces", "falsified")}}
        require(len(labels) == len(traces)
                and {name for name in rows if sum(f"NB_{name}-" in s for s in labels) == 1} == traces
                and all(graph["jgNodes"] and graph["jgEdges"] for graph in graphs),
                f"{case}: missing graph witness or counterexample")
        for graph in graphs:
            if "NB_successful_use_requires_issue_to_same_sender-" in graph["jgLabel"]:
                issued_to_b = event_terms(graph, "ProviderIssue", "'B'")
                accepted_from_c = event_terms(graph, "RequestAccepted", "'C'")
                require(bool((issued_to_b & accepted_from_c) - {None}),
                        f"{case}: same OTK does not appear in both identity counterexample events")
        per_case[case] = {"queries": len(rows), "proof_seconds": recorded["proof"]["elapsed_seconds"],
                          "verdict_counts": dict(Counter(row["actual"] for row in rows.values())),
                          "json_and_dot_graphs": len(graphs),
                          "witnesses": sum(rows[name]["type"] == "exists-trace" for name in traces),
                          "counterexamples": sum(rows[name]["type"] == "all-traces" for name in traces),
                          "key_verdicts": {name: rows[name]["actual"] for name in KEY_QUERIES if name in rows}}

    comparisons = []
    for name, path, case_map in (
            ("E1", E1, E1_TO_CASE),
            ("E2", E2, {case: case for case in load(E2 / "summary.json")["cases"]})):
        baseline = load(path / "summary.json")
        require(baseline["all_conclusive"] and not baseline["problems"] and set(case_map) == set(baseline["cases"]),
                f"{name}: baseline case inventory is invalid")
        for old_case, new_case in case_map.items():
            old = baseline["cases"][old_case]["results"]
            baseline_raw = verdicts(read(path / old_case / "verify.stdout.txt"))
            require({lemma: {key: row[key] for key in ("type", "actual")} for lemma, row in old.items()}
                    == baseline_raw, f"{name}/{old_case}: baseline summary differs from raw stdout")
            for lemma, row in baseline_raw.items():
                current = raw_results[new_case].get(lemma, {})
                comparison = "match" if current == row else "different_or_missing"
                comparisons.append((name, old_case, new_case, lemma, row["type"], row["actual"],
                                    current.get("type", ""), current.get("actual", ""), comparison))
    counts = {name: dict(Counter(row[-1] for row in comparisons if row[0] == name)) for name in ("E1", "E2")}
    require(counts == {"E1": {"match": 69}, "E2": {"match": 79}}, "Original query verdicts differ")
    with (archive / "query-comparison.tsv").open("x", encoding="utf-8", newline="") as handle:
        table = csv.writer(handle, delimiter="\t", lineterminator="\n")
        table.writerow(("baseline", "baseline_case", "current_case", "lemma", "baseline_type",
                        "baseline_verdict", "formal_type", "formal_verdict", "comparison"))
        table.writerows(comparisons)
    print(json.dumps({"configurations_completed": len(per_case),
                      "terminal_queries": sum(item["queries"] for item in per_case.values()),
                      "traces": sum(item["json_and_dot_graphs"] for item in per_case.values()),
                      "total_witnesses": sum(item["witnesses"] for item in per_case.values()),
                      "total_counterexamples": sum(item["counterexamples"] for item in per_case.values()),
                      "regression": counts,
                      "unique_historical_case_lemma_pairs": len({(r[2], r[3]) for r in comparisons}),
                      "cases": per_case, "problems": problems}, indent=2))
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
