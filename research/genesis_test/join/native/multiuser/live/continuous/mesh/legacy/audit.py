"""Replay the public synthetic fixture offline, with no wallet or signing roles."""
import hashlib
import json
import lzma
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from archive import check, engine
from port import digest
from proof_mirror import cid, raw, require
from proofs import current, receipt, restore, retain


def audit(folder):
    engine.keyless()
    result = json.loads((folder/'result.json').read_bytes())
    packed = (folder/'history.json.xz').read_bytes()
    live = (folder/'head.json').read_bytes()
    require(hashlib.sha256(packed).hexdigest() == result['archive_sha256'] and
            hashlib.sha256(live).hexdigest() == result['live_proof_sha256'], 'Evidence digest')
    with lzma.open(folder/'history.json.xz') as f:
        data = f.read(4 << 20)
        require(len(data) < 4 << 20, 'Unexpected archive size')
    doc = json.loads(data)
    require(raw(doc) == data and len(doc['seals']) == 4, 'Canonical four-block history')
    with TemporaryDirectory() as work:
        dest = Path(work)
        anchor = retain(dest, doc)
        require(anchor == result['anchor'], 'Anchor')
        observed = check(dest, anchor['pins'], anchor['root'])
        _, _, rows = restore(dest, anchor)
        earlier = dict(doc, **{k: doc[k][:3] for k in ('seals', 'checkpoints', 'receipts')})
        target = retain(dest, earlier)
        _, chain, _ = restore(dest, target)
        proof = json.loads(live)
        # This authenticates a past observation at issue time only.
        current(earlier, chain, target, proof['nonce'], proof['answer'], proof['answer']['issued'])
    tx = [s['native_block']['body']['transactions'][0]['body'] for s in doc['seals']]
    owner = tx[1]['payload']['account']
    ticket = dict(owner=owner, policy=digest(tx[1]['payload']['policy']), chain=doc['chain'],
                  tx=result['claim']['tx'])
    claim = receipt(doc, rows, ticket)
    payment = result['payment']
    require(claim == result['claim'] and result['current_at_recovery'] ==
            dict(receipt=claim, balance=107, height=3) and tx[2]['payload']['to'] == owner and
            tx[2]['payload']['amount'] == 7 and rows[2]['accounts'][owner] == [107, 0], 'Restored balance')
    require(tx[3]['actor'] == owner and tx[3]['kind'] == 'transfer' and
            tx[3]['payload'] == dict(to='bob', fee=9, amount=5) and payment['height'] == 4 and
            rows[3]['ids'] == [payment['tx']] and rows[3]['settlements'] == [payment['settlement']] and
            cid(raw(doc['receipts'][3])) == payment['receipt'] and observed['accounts'][owner] ==
            [payment['balance'], 1] == [93, 1] and observed['fees'] == result['fees'] == 41 and
            all(sum(a[0] for a in row['accounts'].values()) == result['total'] == 10000 for row in rows),
            'Post-recovery settlement')
    for route in result['paths'].values():
        require(route['root'] == target['root'] and route['first'] == anchor['pins']['cid'], 'Wrong route')
    print('Historical TEST only • 4 native blocks • 1 grant • 100 → 107 → 93 TEST')
    print('Claim', claim['tx'])
    print('Payment', payment['tx'])
    print('Root', anchor['root'])


if __name__ == '__main__':
    audit(Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).parent/'evidence')
