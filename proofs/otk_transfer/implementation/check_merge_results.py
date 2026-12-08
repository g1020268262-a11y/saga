"""Compare native consolidated results with the immutable E1 and E2 archives.

No proof result is manufactured here. A failed comparison blocks retirement of E1.
"""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "evidence/zero-budget-20261204T063709954991Z/summary.json"
PREVIOUS = HERE / "evidence/20261204T071700532503Z/model/summary.json"
MAP = {
    "forwarding": "scenario_A_budget1",
    "zero_budget": "scenario_B_budget0",
    "no_forwarding": "control_no_forward_budget1",
    "zero_budget_no_forwarding": "control_no_forward",
    "deny_C": "control_both_deny_budget1",
    "zero_budget_deny_C": "control_both_deny_budget0",
}
COUNTS = {
    "scenario_A_budget1": 13, "scenario_B_budget0": 16,
    "control_no_forward": 16, "control_receiver_denies": 16,
    "control_ACT_quota0": 18, "control_no_forward_budget1": 13,
    "control_both_deny_budget1": 13, "control_both_deny_budget0": 16,
}

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def pair(row):
    return row["type"], row["actual"]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    args = parser.parse_args()
    merged, old, previous = map(load, (args.summary, OLD, PREVIOUS))
    problems = []
    for label, report in (("merged", merged), ("E1", old), ("E2", previous)):
        if report.get("all_conclusive") is not True or report.get("problems"):
            problems.append(label + ": incomplete verification")
    if merged.get("model_sha256") != hashlib.sha256(
            (HERE / "saga_otk_source.spthy").read_bytes()).hexdigest():
        problems.append("Merged summary does not bind current model bytes")
    cases = merged["cases"]
    if set(cases) != set(COUNTS) or merged.get("query_count") != 121:
        problems.append("Unexpected case inventory or query count")
    for name, count in COUNTS.items():
        rows = cases.get(name, {}).get("results", {})
        if len(rows) != count or any(
                row.get("actual") not in {"verified", "falsified"}
                for row in rows.values()):
            problems.append(name + ": incomplete terminal results")
    checked = {"E1": 0, "E2": 0}
    for label, baseline, mapping in (
            ("E1", old, MAP),
            ("E2", previous, {name: name for name in previous["cases"]})):
        if set(mapping) != set(baseline["cases"]):
            problems.append(label + ": baseline case inventory mismatch")
        for source, target in mapping.items():
            actual = cases.get(target, {}).get("results", {})
            for lemma, row in baseline["cases"][source]["results"].items():
                checked[label] += 1
                if lemma not in actual or pair(row) != pair(actual[lemma]):
                    problems.append(f"{label}/{source}/{lemma}: result differs or missing")
    if checked != {"E1": 69, "E2": 79}:
        problems.append("Baseline query count mismatch")
    print(json.dumps({"compared_queries": checked, "passed": not problems,
                      "problems": problems}, indent=2))
    return int(bool(problems))

if __name__ == "__main__":
    raise SystemExit(main())
