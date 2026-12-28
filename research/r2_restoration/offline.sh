#!/bin/sh
# Run from repository root inside the no-network test container.
set -eu
export PYTHONDONTWRITEBYTECODE=1
suite=research/r2_restoration
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
python -B research/genesis_test/constitutional_testnet/build_installed.py "$root/dist"
python -B "$suite/install.py" "$root"/dist/*.whl "$root/installed"
PYTHONPATH="$root/installed:$PWD" R2_OUT="$root/public" python -B "$suite/trial.py" >"$root/receipt"
cat "$root/receipt"
export PYTHONPATH="$root/installed"
python -B "$suite/verify.py" "$root/public" "$root/receipt"
python -B "$suite/test_boundaries.py" "$root/public"
python -B "$suite/custody.py" "$root/public/origin"
