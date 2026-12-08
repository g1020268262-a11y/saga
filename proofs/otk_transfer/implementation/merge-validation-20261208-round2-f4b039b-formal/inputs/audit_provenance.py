"""Verify the source revision and historical byte bindings without copying old evidence."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys


GIT = "/mnt/d/Git/cmd/git.exe"
BASE = "5470267acc71f751f41f5be09edccdd3554d168e"
CANDIDATE = "f4b039b236936a40bdce7c5cb45d3f02d109d4d1"
OTK = Path("proofs/otk_transfer")
IMPL = OTK / "implementation"
MODEL = IMPL / "saga_otk_source.spthy"
E1 = OTK / "evidence/zero-budget-20261204T063709954991Z"
E2 = IMPL / "evidence/20261204T071700532503Z"
PREVIOUS = IMPL / "merge-validation"
PYTHON_FILES = (
    "saga/agent.py", "saga/common/contact_policy.py", "saga/common/crypto.py",
    "saga/config.py", "saga/provider/provider.py",
)
HISTORY = (OTK / "audit", OTK / "evidence", IMPL / "evidence")


def git(*arguments):
    return subprocess.check_output([GIT, *map(str, arguments)])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob_sha(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def counts(data):
    crlf = data.count(b"\r\n")
    return {"CRLF": crlf, "LF": data.count(b"\n") - crlf, "CR": data.count(b"\r") - crlf}


def normalized(data):
    return data.replace(b"\r\n", b"\n")


def read_json(path):
    return json.loads(path.read_bytes())


def main(archive, original):
    problems = []
    if git("rev-parse", f"{CANDIDATE}^").decode().strip() != BASE:
        problems.append("Unexpected candidate parent")
    delta = git("diff", "--name-only", BASE, CANDIDATE).decode().splitlines()
    if delta != [str(MODEL)]:
        problems.append("Candidate changes files outside the verified model")
    before = git("show", f"{BASE}:{MODEL}")
    expected = b"#ifdef not (DENY_C | DENY_C_BOTH)"
    replacement = b"#ifdef not DENY_C & not DENY_C_BOTH"
    formal = MODEL.read_bytes()
    if not (before.splitlines()[92] == expected and before.count(expected) == 1
            and before.replace(expected, replacement, 1) == formal
            and formal == git("show", f"{CANDIDATE}:{MODEL}")
            == (archive / "inputs" / MODEL.name).read_bytes()
            == (PREVIOUS / "diagnostic" / MODEL.name).read_bytes()):
        problems.append("Formal model differs from the approved one-line edit or the tested snapshots")
    for filename in ("verify_model.py", "check_merge_results.py", "analyze_evidence.py"):
        if (archive / "inputs" / filename).read_bytes() != git("show", f"{CANDIDATE}:{IMPL / filename}"):
            problems.append(f"Script snapshot differs from candidate: {filename}")
    previous_check = subprocess.run(
        ["sha256sum", "--check", "--quiet", "SHA256SUMS"], cwd=PREVIOUS,
        capture_output=True, text=True, check=False,
    )
    if previous_check.returncode:
        problems.append("Previous round archive failed its SHA256SUMS verification")
    history_head = git("ls-tree", "-rz", CANDIDATE, "--", *HISTORY)
    history_parent = git("ls-tree", "-rz", BASE, "--", *HISTORY)
    if history_head != history_parent:
        problems.append("Historical Git trees differ")
    tracked = []
    for item in history_head.split(b"\0"):
        if not item:
            continue
        metadata, encoded = item.split(b"\t", 1)
        path = encoded.decode("utf-8")
        tracked.append(path)
        if git_blob_sha(Path(path).read_bytes()) != metadata.decode().split()[2]:
            problems.append(f"Historical archive differs from tracked bytes: {path}")

    e1_manifest = read_json(E1 / "manifest.json")
    e2_manifest = read_json(E2 / "manifest.json")
    normalization = []
    expected_e1_differences = set()
    for name in PYTHON_FILES:
        path = Path("inputs") / name
        current = (E1 / path).read_bytes()
        local = (original / E1 / path).read_bytes()
        manifest_sha = e1_manifest["input_hashes"][name]["snapshot_sha256"]
        current_sha, local_sha = sha(current), sha(local)
        expected_e1_differences.add(str(path))
        valid = (local_sha == manifest_sha == e1_manifest["artifacts"][str(path)]
                 and current_sha != local_sha
                 and normalized(current) == normalized(local)
                 and current == normalized(current)
                 and local == normalized(local).replace(b"\n", b"\r\n"))
        if not valid:
            problems.append(f"E1 snapshot mismatch extends beyond verified CRLF/LF conversion: {name}")
        normalization.append({"file": str(path), "manifest_sha256": manifest_sha,
                              "original_checkout_sha256": local_sha, "git_checkout_sha256": current_sha,
                              "original_checkout_line_endings": counts(local),
                              "git_checkout_line_endings": counts(current),
                              "original_normalized_sha256": sha(normalized(local)),
                              "git_normalized_sha256": sha(normalized(current)),
                              "confirmed_crlf_to_lf_only": valid})

    log_name = "mongodb.log"
    log_path = original / E2 / log_name
    log_sha = sha(log_path.read_bytes())
    log_expected = e2_manifest["artifact_sha256"][log_name]
    if log_expected != log_sha or (E2 / log_name).is_file():
        problems.append("E2 MongoDB log does not have the expected local-only hash binding")
    for path, manifest_files, documented_exceptions in (
            (E1, e1_manifest["artifacts"], expected_e1_differences),
            (E2, e2_manifest["artifact_sha256"], {log_name})):
        observed = {name for name, checksum in manifest_files.items()
                    if not (path / name).is_file() or sha((path / name).read_bytes()) != checksum}
        if observed != documented_exceptions:
            problems.append(f"Unexpected artifact hash discrepancies under {path}: {sorted(observed)}")
    print(json.dumps({
        "candidate_commit": CANDIDATE, "previous_candidate_commit": BASE,
        "changed_paths": delta, "model_sha256": sha(formal), "previous_candidate_sha256": sha(before),
        "previous_diagnostic_sha256": sha((PREVIOUS / "diagnostic" / MODEL.name).read_bytes()),
        "previous_archive_sha256sums_ok": previous_check.returncode == 0,
        "previous_archive_sha256sums_sha256": sha((PREVIOUS / "SHA256SUMS").read_bytes()),
        "historical_tracked_files_checked": len(tracked),
        "historical_manifest_sha256": {"E1": sha((E1 / "manifest.json").read_bytes()),
                                      "E2": sha((E2 / "manifest.json").read_bytes())},
        "historical_manifest_file_counts": {"E1": len(e1_manifest["artifacts"]),
                                            "E2": len(e2_manifest["artifact_sha256"])},
        "e1_line_ending_checks": normalization,
        "e2_mongodb_log": {"original_sha256": log_sha, "manifest_sha256": log_expected,
                           "present_in_git_checkout": (E2 / log_name).is_file()},
        "problems": problems,
    }, indent=2))
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
