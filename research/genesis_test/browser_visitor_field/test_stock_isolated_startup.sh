#!/bin/sh
# Stock-only regression. No AWS, original volume, TTY unlock or native signer.
set -eu
[ "$#" -eq 2 ] || { echo 'usage: test_stock_isolated_startup.sh ABS_KIT ABS_SOURCE_DIR' >&2; exit 64; }
kit=$1
src=$2
for f in pending_recovery_guest.py pending_courier_io.py owner_pending_witness.py pending_stage_guest.py pending_observer.py; do
    PYTHONPATH=/invalid-poison "$kit/python/bin/python3.12" -ISB "$src/$f" --verify-stock-only
    if out=$(/usr/bin/python3 -ISB "$src/$f" --verify-stock-only 2>&1); then
        echo "Unsafe host-interpreter startup" >&2; exit 1
    fi
    [ "$out" = "HOLD: exact inactive native stock could not be loaded." ]
done
"$kit/python/bin/python3.12" -ISB -c 'import sys;sys.path.insert(0,sys.argv[1]);import pending_mac_native;print("PASS: exact Mac native context import after immutable baseline bind")' "$src"
echo "PASS: bundled -ISB imports; all five host-interpreter invocations refused"
