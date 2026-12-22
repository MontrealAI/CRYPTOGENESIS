#!/usr/bin/env bash
# Called inside visitor.sh's authenticated disposable environment only.
set -euo pipefail
umask 077
ulimit -c 0
q=$(cd "$(dirname "$0")/.." && pwd)
field=$q/browser_visitor_field
export PYTHONDONTWRITEBYTECODE=1
native() {
  LD_LIBRARY_PATH="$STOCK/candidate/lib" \
  PYTHONPATH="$STOCK/candidate/baseline:$GRANTS_DIR:$ADAPTER_DIR:$field/disposable_db" \
    "$STOCK/python/bin/python3.12" -B "$@"
}
(cd "$field" && native -m unittest test_payment_h4_handoff test_payment_h4_handoff_join)
for variant in success wrong-origin wrong-actor missing-observation bad-stop; do
  native "$field/test_guarded_h2_round.py" --coordinator="$variant"
done
DISPOSABLE_PUBLIC_SNAPSHOT=1 native "$ADAPTER_DIR/test_disposable_public_proof_store.py"
DISPOSABLE_PUBLIC_VISITOR_LOOPBACK=1 DISPOSABLE_VISITOR_APPLICATION_BOUNDARY=1 \
DISPOSABLE_VISITOR_SNAPSHOT_BOUNDARY=1 DISPOSABLE_VISITOR_CID_CACHE=1 \
DISPOSABLE_VISITOR_WITNESS_RENEWAL=1 DISPOSABLE_VISITOR_DURABLE_PROOFS=1 \
  bash "$field/disposable_edge/run_browser_smoke.sh"
echo 'PASS disposable H4 and peer continuity'
