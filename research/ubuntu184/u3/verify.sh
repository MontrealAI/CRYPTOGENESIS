#!/usr/bin/env bash
# Reproducible offline checks. Never invoke a peer, a real signer process or an RPC endpoint.
set -euo pipefail
cd "$(dirname "$0")"
unset PYTHONPATH
smoke=${1:?original seven smoke ZIP}
lib=${2:?pinned crypto provider}
wasm=${3:?Wasmtime 51.0.0 x86_64 wheel}
forecast=${4:?original 250 forecast ZIP}
proofs=${5:?private U3 keyless ZIP}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
sha256sum --check --quiet SHA256SUMS
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$lib"
python3 -I -B - "$smoke" "$lib" "$wasm" "$tmp" <<'PY'
from pathlib import Path
from zipfile import ZipFile
from hashlib import file_digest
import sys
smoke,lib,wasm,tmp=map(Path,sys.argv[1:])
def check(path,expected):
    with path.open('rb') as stream:
        if file_digest(stream,'sha256').hexdigest()!=expected:
            raise ValueError('input SHA-256 mismatch')
check(smoke,'638e6f38d7d2d0bdd9f0004aed3fb46404233a4559298a737ec98a7070e840c0')
check(lib,'95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab')
check(wasm,'7c1f217950cff332bd3f6939f479dccb34130c47d959ce15ab49022d88ac8a89')
with ZipFile(smoke) as z:
    wheel=Path(z.extract('cryptogenesis_omega-1.1.0-py3-none-any.whl',tmp))
    for name in z.namelist():
        if name.startswith('smoke/native/'):
            z.extract(name,tmp)
check(wheel,'db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc')
for archive in (wheel,wasm):
    with ZipFile(archive) as z:
        z.extractall(tmp/'runtime')
PY
bash ../u2/verify.sh "$smoke" "$lib" "${@:6}"
python3 -I -B runner.py plan "$tmp/a.json"
cmp "$tmp/a.json" plan-25.json
python3 -I -B runner.py plan "$tmp/b.json" --adapter rotating --n 64 --committee 5 --proof-bytes 1073741824
cmp "$tmp/b.json" plan-64.json
export PYTHONPATH="$tmp/runtime"
export U3_HISTORY_NATIVE="$tmp/smoke/native"
python3 -B -m unittest -v test_u3 test_operations test_retention test_history test_cross_pool
python3 -B -c 'import contract,unittest,test_u2; unittest.main(test_u2)'
python3 -B history.py "$U3_HISTORY_NATIVE" 2dc98791e351b3d775481f142e2f943ce79a5e18f56c20ab08341a08a24ef833 7 | cmp history.json -
python3 -I -B retention.py "$forecast" --smoke "$smoke" > "$tmp/retention.json"
python3 -B - "$tmp/retention.json" <<'PY'
import json,sys
s=json.load(open(sys.argv[1]))
saved=json.load(open('retention.json'))
assert s['registered_250']==saved['registered_250']
for k in ('manifest_bytes','candidate_reversible_saving_bytes','original_manifest_count'):
    assert s['control'][k]==saved['control'][k]
print('Original 250 proof reservation HOLD reproduced')
PY
python3 -B read_controls.py "$proofs" | cmp cold.json -
echo 'All three signer-free U3 controls passed. No live participation or benchmark result.'
