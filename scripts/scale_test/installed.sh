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
    if [[ -f "$trial/combined-service.jsonl" ]]; then
        mv "$trial/combined-service.jsonl" "$public/"
        (cd "$public" && sha256sum combined-service.jsonl > combined-service.sha256)
    fi
}
trap retain_public EXIT
if (( operators > 100 )); then
    plan="$GITHUB_WORKSPACE/scale-public/host.json"
    echo "${PLAN_SHA256:?}  $plan" | sha256sum --check -
    cp "$plan" "$RUNNER_TEMP/scale/stage-plan.json"
    mapfile -t budget < <("$engine" "$scripts/read_budget.py" "$plan" "$operators" "$epochs" "$GITHUB_SHA" "$(git rev-parse HEAD^{tree})")
    test "${#budget[@]}" = 7
    proof=${budget[0]}
    if [[ -n "${EXACT_N:-}" ]]; then
        extra+=(--founding-size "${budget[4]}" --committee-size "${budget[5]}" --duty-committee-size "${budget[6]}")
    fi
    export SOV_TEST_DISK_FREE_FLOOR_BYTES=${budget[1]} SCALE_PSS=${budget[2]} SCALE_OS_KIB=${budget[3]}
    test "${SCALE_STOP_AT:?}" -gt "$(date +%s)"
else
    proof=$("$engine" -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["runtime"]["public_proof_reservation_bytes"])' "$scripts/stage-plan.json")
    cp "$scripts/stage-plan.json" "$RUNNER_TEMP/scale/stage-plan.json"
    export SOV_TEST_DISK_FREE_FLOOR_BYTES=268435456
    test "$(df -B1 --output=avail "$trial" | tail -1)" -ge 4294967296
    test "$(awk '/MemAvailable/{print $2}' /proc/meminfo)" -ge 4194304
fi
cp "$RUNNER_TEMP/scale/stage-plan.json" "$public/"
df -B1 "$trial" > "$public/workspace-start.txt"
awk '/MemAvailable|SwapTotal/{print}' /proc/meminfo > "$public/host-start.txt"
export MALLOC_ARENA_MAX=2
awk '/oom_kill/{print}' /proc/vmstat > "$trial/kernel-start.txt"
status=0
"$engine" "$scripts/profile_memory.py" "$trial" "$engine" qualification.committee_rotation_campaign \
    "$trial/native" --libcrypto "$library" --operators "$operators" --paged-contacts "$operators" \
    --incremental-payees --bounded-follower-sync --share-runtime-code --share-public-proofs \
    --duty-epochs "$epochs" "${extra[@]}" --shared-public-proof-reservation "$proof" || status=$?
awk '/oom_kill/{print}' /proc/vmstat > "$trial/kernel-end.txt"
df -B1 "$trial" > "$public/workspace-end.txt"
cp "$trial"/kernel-*.txt "$trial"/profile-summary.json "$public/"
if [[ -e "$trial/progress.jsonl" ]]; then cp "$trial/progress.jsonl" "$public/"; fi
gzip -1 -c "$trial/profile-samples.jsonl" > "$public/profile-samples.jsonl.gz"
if [[ $status -eq 0 ]]; then
    cmp "$trial/stdout.json" "$trial/native/report.json"
    cp "$trial/stdout.json" "$public/campaign-stdout.json"
    bash "$scripts/replay.sh" "$engine" "$trial/native" || status=$?
else
    if (( operators > 100 )); then
        "$engine" "$scripts/failure_summary.py" "$trial" "$public"
        exit "$status"
    fi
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
print(json.dumps({k: assessment[k] for k in ("gate_pass", "checks", "metrics")}, sort_keys=True))
if not assessment["gate_pass"]:
    raise SystemExit("The installed stage failed one or more evidence requirements")
PY
else
    exit 1
fi
exit "$status"
