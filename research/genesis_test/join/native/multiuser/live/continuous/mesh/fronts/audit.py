"""Read only the public proof directory. No wallet or signer material required."""
import json
import sys
from pathlib import Path
from port import replay, digest
from exercise import cid, raw

folder = Path(sys.argv[1])
pins = json.loads((folder/'pins').read_bytes())
feed = json.loads((folder/'feed').read_bytes())
assert feed['closed'] and len(feed['entries']) == 7
root = feed['entries'][-1]['cid']


def read(key):
    import re
    assert re.fullmatch('bafkrei[a-z2-7]{52}', key)
    data = (folder/key).read_bytes()
    assert cid(data) == key
    return json.loads(data)


m = read(root)
doc = read(m['profile'])
parts = ('seals', 'receipts', 'checkpoints')
for part in parts:
    doc[part] = [read(key) for key in m[part]]
chain, _, rows = replay(doc, False, recover=True)
assert chain.height == len(rows) == 7 and chain.chain_id == pins['chain']
assert pins['head'] == digest(doc['checkpoints'][0]) and pins['tip'] == rows[0]['receipt']['block_hash']
records, granted, paid = [], set(), set()
for height, row in enumerate(rows, 1):
    tx, = row['ids']
    item, = doc['seals'][height-1]['native_block']['body']['transactions']
    body = item['body']
    payload = body['payload']
    accounts = row['accounts']
    assert digest(item) == tx and sum(v[0] for v in accounts.values()) == 10000
    assert row['certificate'] == ['seat-a', 'seat-b', 'seat-c']
    prefix = {**m, **{k:m[k][:height] for k in parts}}
    entry = feed['entries'][height-1]
    assert entry['height'] == height and entry['ids'] == [tx] and read(entry['cid']) == prefix
    assert height > 1 or entry['cid'] == pins['cid']
    rec = dict(height=height, tx=tx, root=entry['cid'], receipt=m['receipts'][height-1],
               kind=body['kind'], votes=row['certificate'], fee=row['fees'])
    if height > 1:
        previous = rows[height-2]['accounts']
        expected = {n:list(v) for n,v in previous.items()}
        sender = body['actor']
        amount, fee = payload['amount'], payload['fee']
        assert fee == row['fees'] and body['nonce'] == expected[sender][1]
        expected[sender][0] -= amount+fee
        expected[sender][1] += 1
        expected['fees'][0] += fee
        if height <= 4:
            guest = payload['account']
            assert body['kind'] == 'sponsor_account' and sender == 'sponsor' and fee == 14
            assert guest not in expected and amount == 100 and entry['requests'] == [digest(body)]
            expected[guest] = [100,0]
            granted.add(guest)
            rec.update(request=digest(body))
        else:
            assert body['kind'] == 'transfer' and payload['to'] == 'bob' and fee == 9
            assert sender in granted and sender not in paid
            paid.add(sender)
            expected['bob'][0] += amount
            rec.update(before=previous[sender], after=accounts[sender])
        assert expected == accounts
        rec['amount'] = amount
    records.append(rec)
assert len(granted) == 3 and paid == granted and len({r['tx'] for r in records}) == 7
balances = sorted(accounts[n] for n in granted)
assert balances == [[84,1],[85,1],[86,1]]
print(json.dumps(dict(scope='Local TEST only',chain=pins['chain'],first=pins['cid'],root=root,
    history=records,fees=accounts['fees'][0],total=10000,guests=balances),indent=2))
