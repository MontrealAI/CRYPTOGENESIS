#!/usr/bin/env bash
# $1 installed engine, $2 authenticated original public tree, $3 fresh output path
set -euo pipefail
umask 077
base=$(cd "$(dirname "$0")/../.." && pwd)
public=$(realpath "$2")
engine=$1
out=$3
mkdir "$out"
export TMPDIR=/dev/shm
run_test() {
    local name=$1 entry=$2
    shift 2
    taskset -c 0-3 "$engine" -IB "$base/$entry" "$public" "$@" >"$out/$name.json" 2>"$out/$name.log"
}
for name in duties-1-candidate duties-2-reference gap-1-reference gap-2-candidate \
    gap-3-candidate gap-4-reference duties-3-reference duties-4-candidate duties-5-audit
do
    run_test "$name" fast_measure.py "${name##*-}" "${name%%-*}"
done
for mode in candidate reference
do
    run_test "load-$mode" fast_load.py "$mode"
done
run_test refusals fast_refusals.py
run_test fork fast_fork.py
"$engine" -IB "$base/receipts/a3-fast/compare.py" "$out" >"$out/summary.json"
cat "$out/summary.json"
# Different four-CPU set. Keep this sensitivity experiment separate.
for mode in negative isolated competing
do
    taskset -c 4-7 "$engine" -IB "$base/early_seal.py" "$public" "$mode" \
        >"$out/early-$mode.json" 2>"$out/early-$mode.log"
done
taskset -c 4-7 "$engine" -IB "$base/recovery_share.py" "$public" >"$out/share.json" 2>"$out/share.log"
"$engine" -IB "$base/receipts/a3-fast/early_check.py" "$out" >"$out/early-summary.json"
cat "$out/early-summary.json"
taskset -c 0-3 "$engine" -IB "$base/return_worker.py" probe "$public" >"$out/return.json" 2>"$out/return.log"
"$engine" -IB "$base/receipts/a3-fast/return_check.py" "$out/return.json"
