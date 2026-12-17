"""Reconcile the public TEST graph with every original receipt link. No signer or listener."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
DATA = HERE/'evidence'
PACKED = '2f5b15850bb46b122422a39411bb16823001f59f6a407d70a77aeb57436679ab'


def require(ok):
    if not ok:
        raise ValueError('Public TEST evidence mismatch')


def cid(data):
    b = bytes([1,85,18,32])+hashlib.sha256(data).digest()
    return 'b'+base64.b32encode(b).decode().lower().rstrip('=')


def verify(app, store):
    # The audited historical native reader verifies certificates, witnesses, transaction
    # IDs, pre-transition authority and economic conservation before any link comparison.
    verified = subprocess.check_output([sys.executable,'-I','-B',HERE.parent/'quorum/challenge/audit.py',
        app,DATA/'history.json.xz','--sha256',PACKED,'--export',store])
    require(verified==(DATA/'ledger.json').read_bytes())
    ledger = json.loads(verified)
    target = json.loads((store/'target.json').read_bytes())
    browser = json.loads((DATA/'observations.json').read_bytes())
    reports = [json.loads(r) for r in (DATA/'network.jsonl').read_bytes().splitlines()]
    network = reports.pop()
    links = json.loads((DATA/'links.json').read_bytes())
    cold = json.loads((DATA/'cold.json').read_bytes())
    require(target==browser['target'] and target['height']==11 and not browser['field_verified'])
    require(ledger['current_balance'] is None and ledger['total']==10000 and
            ledger['events'][8]['tx']==browser['below_quorum']['tx'] and
            ledger['historical_wallets']==[[n,2] for n in browser['historical_balances']])
    objects = list(store.glob('bafk*'))
    require(len(objects)==network['direct']+network['relay']==46 and
            sum(p.stat().st_size for p in objects)==network['payload'] and
            all(cid(p.read_bytes())==p.name for p in objects))
    manifest = json.loads((store/target['first']).read_bytes())
    prev = None
    for i,(event,link,report) in enumerate(zip(ledger['events'],links,reports,strict=True),1):
        key = event['chunk']
        chunk = json.loads((store/key).read_bytes())
        require(chunk['profile']==manifest['profile'] and chunk['previous']==prev and
                report['root']==key and report['height']==chunk['height']==event['height']==i)
        for part in ('checkpoints','receipts','seals'):
            if i>1:
                manifest[part].append(chunk[part])
            require(manifest[part][-1]==chunk[part])
        encoded = json.dumps(manifest,separators=(',',':'),sort_keys=True).encode()
        require(link==dict(height=i,manifest=cid(encoded),transaction=event['tx']))
        prev = key
    proof = cold['proof']
    require(prev==target['root']==proof['root'] and proof['current_balance'] is None and
            proof['writes'] is False and proof['proof']['cid']==ledger['events'][6]['receipt'] and
            proof['proof']['ids']==[links[6]['transaction']] and cold['transport']==network)
    print('Verified historical TEST only · 11 blocks · 11 original links · 10,000 TEST · no spendable balance')


if __name__=='__main__':
    os.umask(0o077)
    require(sys.flags.isolated and sys.dont_write_bytecode and __debug__ and len(sys.argv)==2)
    with TemporaryDirectory() as tmp:
        verify(Path(sys.argv[1]).resolve(),Path(tmp).resolve()/'objects')
