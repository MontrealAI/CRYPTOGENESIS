"""Read only the approved spool's public proof objects. No payment or signer access."""
from pathlib import Path
import json
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from project import verify
from proof_mirror import PARTS, local, require, raw, cid, prefix
from port import replay, digest
from crosscheck import engine

home, folder = map(Path, sys.argv[1:3])
first, root = sys.argv[3:]
pins = json.loads((folder/'pins').read_bytes())
require(pins['cid']==first, 'Wrong first reference')
manifest = json.loads(local(folder, root))
doc = json.loads(local(folder, manifest['profile']))
for part in PARTS:
    doc[part] = [json.loads(local(folder,k)) for k in manifest[part]]
engine.keyless()
chain, _, rows = replay(doc,False,recover=True)
require(chain.height==len(rows) and cid(prefix(manifest,1))==first, 'Wrong height or prefix')
granted = set()
records = []
for h, row in enumerate(rows, 1):
    item, = doc['seals'][h-1]['native_block']['body']['transactions']
    tx, = row['ids']
    body = item['body']
    payload = body['payload']
    accounts = row['accounts']
    require(digest(item)==tx and sum(x[0] for x in accounts.values())==10000, 'Accounting')
    require(set(row['certificate'])=={'seat-a','seat-b','seat-c'},'Unexpected certificate')
    historical = cid(prefix(manifest,h))
    require(local(folder,historical)==prefix(manifest,h),'Wrong archived prefix')
    entry = dict(height=h, tx=tx, root=historical, receipt=manifest['receipts'][h-1],
                 kind=body['kind'], votes=row['certificate'], fee=row['fees'])
    if h>1:
        previous = rows[h-2]['accounts']
        expected = {n:list(v) for n,v in previous.items()}
        sender = body['actor']
        amount,fee = payload['amount'],payload['fee']
        require(fee==row['fees'] and body['nonce']==expected[sender][1], 'Nonce or fee')
        expected[sender][0] -= amount+fee
        expected[sender][1] += 1
        expected['fees'][0] += fee
        if body['kind']=='sponsor_account':
            guest = payload['account']
            require(sender=='sponsor' and amount==100 and guest not in expected and fee==14, 'Grant')
            expected[guest] = [100,0]
            granted.add(guest)
            entry['request'] = digest(body)
        else:
            require(body['kind']=='transfer' and payload['to']=='bob' and sender in granted and fee==9,
                    'Payment')
            expected['bob'][0] += amount
            entry.update(before=previous[sender], after=accounts[sender])
        require(expected==accounts,'Balance or nonce delta')
        entry['amount'] = amount
    records.append(entry)
require(len({r['tx'] for r in records})==len(rows),'Duplicate ID')
anchor = dict(pins=pins,root=root)
checks = [verify(home,folder,anchor,records[h-1]['receipt'])['proof'] for h in (2,len(rows))]
print(json.dumps(dict(scope='Local TEST only',chain=pins['chain'],first=first,root=root,history=records,
    signer_free_checks=checks,fees=accounts['fees'][0],total=10000,
    guests=sorted(accounts[n] for n in granted)),indent=2))
