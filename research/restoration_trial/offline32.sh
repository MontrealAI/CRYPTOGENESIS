#!/bin/sh
# Hosted smoke run. Synthetic commitments only. Run inside the isolated container.
set -eu
python -B research/restoration_trial/checks34.py
PYTHONPATH="$PWD" python -B research/restoration_trial/checks35.py
PYTHONPATH="$PWD" python -B research/restoration_trial/checks36.py
export PYTHONDONTWRITEBYTECODE=1
suite=research/restoration_trial
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python -B research/genesis_test/constitutional_testnet/build_installed.py "$tmp/base"
pin=$(python -B "$suite/fixture32.py" "$tmp/review.zip")
python -B "$suite/bind32.py" "$tmp/review.zip" "$pin" >"$tmp/target"
python -B "$suite/build.py" --review32 "$tmp"/base/*.whl research/r2_restoration/opening.patch "$tmp/review.zip" "$tmp/dist" "$pin"
python -m pip install --disable-pip-version-check --no-index --no-deps --no-compile --target "$tmp/site" "$tmp"/dist/*.whl
PYTHONPATH="$tmp/site:$PWD" R31_OUT="$tmp/public" python -B "$suite/trial.py" >"$tmp/receipt"
cat "$tmp/receipt"
PYTHONPATH="$tmp/site" python -B "$suite/verify.py" "$tmp/public" "$tmp/receipt" "$tmp/target"
python -B "$suite/build.py" --forward32 "$tmp"/base/*.whl research/r2_restoration/opening.patch "$tmp/review.zip" "$tmp/forward-dist" "$pin"
python -m pip install --disable-pip-version-check --no-index --no-deps --no-compile --target "$tmp/forward-site" "$tmp"/forward-dist/*.whl
PYTHONPATH="$tmp/forward-site:$PWD" FORWARD_OUT="$tmp" python -B "$suite/forward_trial.py" >"$tmp/forward-receipt"
cat "$tmp/forward-receipt"
PYTHONPATH="$tmp/forward-site" python -B "$suite/forward_verify.py" "$tmp" "$tmp/forward-receipt" "$tmp/target"
