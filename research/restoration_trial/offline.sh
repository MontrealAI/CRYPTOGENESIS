#!/bin/sh
# Hosted smoke run. Synthetic commitments only. Run inside the isolated container.
set -eu
export PYTHONDONTWRITEBYTECODE=1
suite=research/restoration_trial
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python -B research/genesis_test/constitutional_testnet/build_installed.py "$tmp/base"
python -B - >"$tmp/target" <<'PY'
from hashlib import sha256,sha384,sha3_384
import json
def placeholder(name):
    b=('synthetic TEST '+name).encode()
    if name in ('constitution','charter','assurance'):
        return sha384(b).hexdigest()+':'+sha3_384(b).hexdigest()
    return sha256(b).hexdigest()
print(json.dumps({k:placeholder(k) for k in 'package pdf constitution charter assurance supplement register scope cases minimum'.split()}))
PY
python -B "$suite/build.py" "$tmp"/base/*.whl research/r2_restoration/opening.patch "$tmp/target" "$tmp/dist"
python -m pip install --disable-pip-version-check --no-index --no-deps --no-compile --target "$tmp/site" "$tmp"/dist/*.whl
PYTHONPATH="$tmp/site:$PWD" R31_OUT="$tmp/public" python -B "$suite/trial.py" >"$tmp/receipt"
cat "$tmp/receipt"
PYTHONPATH="$tmp/site" python -B "$suite/verify.py" "$tmp/public" "$tmp/receipt" "$tmp/target"
