#!/usr/bin/env bash
# One isolated valueless TEST stage. Keep private operator state out of the evidence tree.
set -euo pipefail
engine="$RUNNER_TEMP/scale-env/bin/python"
library=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
# Use exactly the same pinned native EVP provider in keyless reconstruction.
echo "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab  $library" | sha256sum --check -
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$library"
scripts="$GITHUB_WORKSPACE/scripts/scale_test"
trial="$RUNNER_TEMP/scale/$1"
operators=$2
epochs=$3
extra=("${@:4}")
if (( operators >= 100 )); then extra+=(--require-disjoint); fi
public="$GITHUB_WORKSPACE/scale-public/$1"
mkdir -p "$public"
test ! -e "$trial"
mkdir -p "$trial"
retain_public() {
    if [[ -d "$trial/native" ]]; then
        mv "$trial/native" "$public/"
    fi
}
trap retain_public EXIT
cp "$scripts/stage-plan.json" "$RUNNER_TEMP/scale/stage-plan.json"
cp "$scripts/stage-plan.json" "$public/"
df -B1 "$trial" > "$public/workspace-start.txt"
awk '/MemAvailable|SwapTotal/{print}' /proc/meminfo > "$public/host-start.txt"
test "$(df -B1 --output=avail "$trial" | tail -1)" -ge 4294967296
test "$(awk '/MemAvailable/{print $2}' /proc/meminfo)" -ge 4194304
export MALLOC_ARENA_MAX=2 SOV_TEST_DISK_FREE_FLOOR_BYTES=268435456
awk '/oom_kill/{print}' /proc/vmstat > "$trial/kernel-start.txt"
status=0
"$engine" "$scripts/profile_memory.py" "$trial" "$engine" qualification.committee_rotation_campaign \
    "$trial/native" --libcrypto "$library" --operators "$operators" --paged-contacts "$operators" \
    --incremental-payees --bounded-follower-sync --share-runtime-code --share-public-proofs \
    --duty-epochs "$epochs" "${extra[@]}" --shared-public-proof-reservation 335544320 || status=$?
awk '/oom_kill/{print}' /proc/vmstat > "$trial/kernel-end.txt"
df -B1 "$trial" > "$public/workspace-end.txt"
cp "$trial"/kernel-*.txt "$trial"/profile-summary.json "$public/"
gzip -c "$trial/profile-samples.jsonl" > "$public/profile-samples.jsonl.gz"
if [[ $status -eq 0 ]]; then
    cmp "$trial/stdout.json" "$trial/native/report.json"
    cp "$trial/stdout.json" "$public/campaign-stdout.json"
    bash "$scripts/replay.sh" "$engine" "$trial/native" || status=$?
else
    tail -n 20 "$trial/stderr.log"
fi
if [[ -d "$trial/native/seals" ]]; then
    "$engine" -I "$scripts/audit_duties.py" "$trial/native" > "$trial/native/keyless-duty-audit.json"
    "$engine" "$scripts/check_stage.py" "$trial" "$operators" "$epochs" "$GITHUB_SHA" "$(git rev-parse HEAD^{tree})" > "$trial/native/verified-local-stage.json"
    "$engine" - "$trial/native/verified-local-stage.json" <<'PY'
import json
import sys

with open(sys.argv[1]) as source:
    assessment = json.load(source)
print(json.dumps(assessment, sort_keys=True))
if not assessment["gate_pass"]:
    raise SystemExit("The installed stage failed one or more evidence requirements")
PY
else
    exit 1
fi
exit "$status"
