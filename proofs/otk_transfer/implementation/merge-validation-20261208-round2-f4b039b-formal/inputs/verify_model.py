"""Run the source-aligned finite theories, recording either terminal verdict.

Invoke with Python in the WSL distribution containing Tamarin and Maude.
The experiment runner supplies the archived input model and output directory.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time


CASES = {
    "scenario_A_budget1": [],
    "scenario_B_budget0": ["-DZERO_BUDGET"],
    "control_no_forward": ["-DZERO_BUDGET", "-DNO_FORWARD"],
    "control_receiver_denies": ["-DZERO_BUDGET", "-DDENY_C"],
    "control_ACT_quota0": ["-DZERO_BUDGET", "-DACT_ZERO_QUOTA"],
    "control_no_forward_budget1": ["-DNO_FORWARD"],
    "control_both_deny_budget1": ["-DDENY_C_BOTH"],
    "control_both_deny_budget0": ["-DZERO_BUDGET", "-DDENY_C_BOTH"],
}
RESULT = re.compile(r"^\s*(\w+)\s+\((all-traces|exists-trace)\):\s*(verified|falsified|analysis incomplete)\b", re.M)


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(cmd, directory, name, timeout):
    started = time.monotonic()
    expired = False
    with (directory / (name + ".stdout.txt")).open("wb") as out, (directory / (name + ".stderr.txt")).open("wb") as err:
        process = subprocess.Popen(cmd, stdout=out, stderr=err, start_new_session=True)
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            expired = True
            os.killpg(process.pid, signal.SIGTERM)
            try:
                code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                code = process.wait()
    record = {"command": cmd, "exit_code": code, "timeout": expired,
              "elapsed_seconds": round(time.monotonic() - started, 3)}
    save(directory / (name + ".command.json"), record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    prover = shutil.which("tamarin-prover")
    maude = shutil.which("maude")
    if not prover or not maude:
        parser.error("Tamarin and Maude must be on PATH")
    result = {"started_utc": datetime.now(timezone.utc).isoformat(),
              "model_sha256": sha(args.model), "cases": {}, "problems": [],
              "tools": {name: {"path": str(Path(path).resolve()), "sha256": sha(Path(path).resolve())}
                        for name, path in [("tamarin", prover), ("maude", maude)]}}
    for name, cmd in [("tamarin-version", [prover, "--version", "+RTS", "-N2", "-RTS"]),
                      ("maude-version", [maude, "--version"])]:
        rec = run(cmd, args.output, name, 30)
        if rec["exit_code"] or rec["timeout"]:
            result["problems"].append(name + " failed")
    for case, flags in CASES.items():
        target = args.output / case
        target.mkdir()
        print(f"[model/{case}] parse and prove", flush=True)
        base = [prover, *flags, "--quit-on-warning", "--derivcheck-timeout=30"]
        rts = ["+RTS", "-N2", "-RTS"]
        parsed = run([*base, "--parse-only", str(args.model), *rts], target, "parse", args.timeout)
        case_result = {"flags": flags, "parse": parsed, "results": {}}
        result["cases"][case] = case_result
        if parsed["exit_code"] or parsed["timeout"]:
            result["problems"].append(case + ": parse failed")
            continue
        parsed_text = (target / "parse.stdout.txt").read_text(encoding="utf-8")
        declarations = re.findall(r"^lemma\s+(\w+)\s*:\s*(all-traces|exists-trace)\b", parsed_text, re.M)
        lemma_types = dict(declarations)
        lemmas = re.findall(r"^lemma\s+(\w+)\b", parsed_text, re.M)
        if not lemmas or len(lemmas) != len(set(lemmas)):
            result["problems"].append(case + ": invalid parsed lemma inventory")
        case_result["parsed_lemmas"] = lemmas
        case_result["parsed_query_types"] = lemma_types
        if set(lemma_types) != set(lemmas):
            result["problems"].append(case + ": incomplete parsed query types")
        proof = run([*base, "--prove", "--output=" + str(target / "proof.spthy"),
                     "--output-json=" + str(target / "traces.json"),
                     "--output-dot=" + str(target / "traces.dot"), str(args.model), *rts], target, "verify", args.timeout)
        case_result["proof"] = proof
        output = (target / "verify.stdout.txt").read_text(encoding="utf-8", errors="replace")
        rows = RESULT.findall(output)
        for lemma, kind, verdict in rows:
            case_result["results"][lemma] = {"type": kind, "actual": verdict}
            if lemma_types.get(lemma) != kind:
                result["problems"].append(case + ": mismatched query type " + lemma)
        if proof["exit_code"] or proof["timeout"]:
            result["problems"].append(case + ": proof failed or timed out")
        if len(rows) != len(lemmas) or set(case_result["results"]) != set(lemmas):
            result["problems"].append(case + ": missing, duplicate or extra lemma results")
        if any(row[2] not in {"verified", "falsified"} for row in rows):
            result["problems"].append(case + ": incomplete analysis")
        for name in ["proof.spthy", "traces.json", "traces.dot"]:
            path = target / name
            if not path.is_file() or not path.stat().st_size:
                result["problems"].append(case + ": missing native artifact " + name)
        save(target / "results.json", case_result)
        print(f"[model/{case}] {len(rows)} verdicts", flush=True)
    if sha(args.model) != result["model_sha256"]:
        result["problems"].append("model changed during run")
    for name, tool in result["tools"].items():
        if sha(Path(tool["path"])) != tool["sha256"]:
            result["problems"].append(name + " executable changed during run")
    result["all_conclusive"] = not result["problems"]
    result["query_count"] = sum(len(c["results"]) for c in result["cases"].values())
    result["note"] = "No expected verdicts are encoded; falsified is a research result. ACT_QUOTA0 is a counterfactual control."
    save(args.output / "summary.json", result)
    return 0 if result["all_conclusive"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
