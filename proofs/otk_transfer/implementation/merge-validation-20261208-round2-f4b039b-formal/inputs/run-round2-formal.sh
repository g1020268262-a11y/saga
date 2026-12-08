set -eu
root=proofs/otk_transfer/implementation
anchor=/mnt/c/Users/10202/.codex/worktrees/otk-model-consolidation
model=$root/saga_otk_source.spthy
out=$root/merge-validation-20261208-round2-f4b039b-formal
if [ -e "$out" ]; then
    out="$out-$(date -u +%Y%m%dT%H%M%S%NZ)"
fi
test ! -e "$out"
test "$(/mnt/d/Git/cmd/git.exe rev-parse HEAD)" = f4b039b236936a40bdce7c5cb45d3f02d109d4d1
cmp "$model" "$root/merge-validation/diagnostic/saga_otk_source.spthy"
(cd "$root/merge-validation" && sha256sum --check --quiet SHA256SUMS)
logs=$(mktemp -d "$anchor/round2-runner.XXXXXXXX")
printf '%s\n' "$out" > "$anchor/round2-formal-output-path.txt"
printf 'output=%s\nrunner_logs=%s\n' "$out" "$logs"
date -u +%FT%TZ > "$logs/runner-started-utc.txt"
python3 -B -c 'import json, sys; print(json.dumps(sys.argv[1:], indent=2))' \
    python3 -B "$root/verify_model.py" --model "$model" --output "$out" --timeout 180 \
    > "$logs/runner.argv.json"
code=0
python3 -B "$root/verify_model.py" --model "$model" --output "$out" --timeout 180 \
    >"$logs/runner.stdout.txt" 2>"$logs/runner.stderr.txt" || code=$?
printf '%s\n' "$code" > "$logs/runner.exit-code.txt"
date -u +%FT%TZ > "$logs/runner-finished-utc.txt"
for item in "$logs"/runner*; do
    target="$out/$(basename "$item")"
    test ! -e "$target"
    cp -- "$item" "$target"
    cmp "$item" "$target"
done
cat "$logs/runner.stdout.txt"
cat "$logs/runner.stderr.txt" >&2
exit "$code"
