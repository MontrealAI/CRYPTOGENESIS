set -euo pipefail
cd "$(dirname "$0")"/app
export PATH="$(pwd)/../venv/bin:$PATH" CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export TEST_Y_READBACK="../../finalsite/test-y/TEST-Y-H15.zip"
id=352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0
python3 -B -s -m unittest -v checks
python3 -B -s -m verify ../../repo/docs/test-y/ledger > ../from-directory.json
cmp ../from-directory.json ../report.json
rc=0; python3 -B -s -m verify "$TEST_Y_READBACK" --transition > ../admission.json || rc=$?
test "$rc" = 3
cmp ../admission.json ../../finalsite/test-y/transition.json
python3 -B -s -m verify "$TEST_Y_READBACK" --reconcile "$id" > ../recovery.json
python3 -B -s -m verify ../../repo/docs/test-y/ledger --reconcile "$id" > ../second.json
cmp ../recovery.json ../second.json
rc=0; python3 -B -s -m verify "$TEST_Y_READBACK" --reconcile "$(printf '%064d' 0)" > ../absent.json || rc=$?
test "$rc" = 4
python3 -IB - <<'PY'
import json
from pathlib import Path
def load(name):return json.loads(Path(name).read_bytes())
r=load('../report.json')
p=load('../../finalsite/test-y/network.json')
assert r['status']=='VERIFIED_PREFIX' and r['freshness']=='UNKNOWN'
assert r['head']==load('../../repo/docs/test-y/ledger/witness-15')['claim']
assert r['verified_blocks']==len(r['receipts'])==p['height']==15
assert r['supply_atoms']==p['supply_atoms']==str(10**18)
assert r['visitor']=={'amount_atoms':1838,'fee_atoms':27,'balance_atoms':8135}
for actual,expected in zip(r['receipts'],p['receipts'],strict=True):
 assert all(actual[k]==v for k,v in expected.items())
assert sum(x.get('execution',{}).get('status')=='committed' for x in r['receipts'])==9
a=load('../admission.json')
assert a['status']=='HOLD' and a['reason']=='NO_ADMITTED_TRANSITION' and not a['permissions'] and len(a['rejected_kind_tags'])==37
f=load('../recovery.json'); u=load('../absent.json')
assert f['status']=='FINALIZED_IN_PREFIX' and f['receipt']['height']==13 and not f['retry'] and not f['permissions']
assert u['status']=='UNRESOLVED' and u['receipt']==None and not u['retry']
print('Native ZIP and directory replay agree. 15 receipts, 9 committed executions, 37 refused kind tags. Supply',r['supply_atoms'],r['visitor'])
PY
