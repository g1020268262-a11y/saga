set -eu
root=proofs/otk_transfer/implementation
git=/mnt/d/Git/cmd/git.exe
out=$1
original=$2
run_recorded() {
    local stem=$1 code=0
    shift
    python3 -B -c 'import json, sys; print(json.dumps(sys.argv[1:], indent=2))' "$@" >"$stem.argv.json"
    "$@" >"$stem.stdout.json" 2>"$stem.stderr.txt" || code=$?
    printf '%s\n' "$code" >"$stem.exit-code.txt"
    printf '%s exit=%s\n' "$(basename "$stem")" "$code"
    cat "$stem.stderr.txt" >&2
    return "$code"
}
set +e
run_recorded "$out/provenance" python3 -B "$out/inputs/audit_provenance.py" "$out" "$original"
provenance=$?
set -e
mv "$out/provenance.stdout.json" "$out/source-and-history.json"
legacy_log=$root/evidence/20261204T071700532503Z/mongodb.log
python3 -B "$out/inputs/review_log_metadata.py" "$original/$legacy_log" >"$out/e2-log-review.json"
"$git" diff --no-color --unified=0 5470267acc71f751f41f5be09edccdd3554d168e f4b039b236936a40bdce7c5cb45d3f02d109d4d1 \
  -- "$root/saga_otk_source.spthy" >"$out/candidate.diff"
{
    printf 'distribution=%s\n' "$WSL_DISTRO_NAME"
    printf 'working_directory=isolated Git worktree repository root under WSL\n'
    uname -srm
    python3 --version
    dot -V 2>&1
    "$git" version
    "$git" rev-parse HEAD
} >"$out/environment.txt"
regression=0
run_recorded "$out/regression" python3 -B "$root/check_merge_results.py" "$out/summary.json" || regression=$?
independent=0
run_recorded "$out/independent-audit" python3 -B "$out/inputs/audit_round2.py" "$out" || independent=$?
test "$provenance" -eq 0 && test "$regression" -eq 0 && test "$independent" -eq 0
