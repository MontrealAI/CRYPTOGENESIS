"""Rehearse migration on public TEST proof data only. Never accept a live chain directory."""
from contextlib import closing
import tempfile
import time

from archive import Archive, at, check, json, Path, profile_of, raw, sys, transaction_id
from capacity import Capacity


def rejected(fn, *args):
    try:
        fn(*args)
    except (ValueError, OSError):
        return
    raise AssertionError('Unexpected acceptance')


def qualify(data, roots, reconcile=None):
    doc, pins = data['doc'], data['pins']
    profile = profile_of(doc)
    n = len(doc['seals'])
    check(n == len(doc['receipts']) == len(doc['checkpoints']) and n >= 3, 'Shape')
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        def open_db(name, floor=None):
            return Archive(root/name, profile, pins, floor, budget=128 << 20)
        with closing(open_db('primary')) as a, closing(open_db('copy')) as b:
            a.reserve = 1 << 60
            first = raw(at(doc, 1))
            rejected(a.append, first)
            check(a.floor() is None, 'Disk pause failed')
            a.reserve = 64 << 20
            a.append(first)
            bad = at(doc, 2)
            bad['receipts'] = []
            rejected(a.append, raw(bad))
            rejected(a.append, first)
            check(a.chain.height == 1, 'Changed on rejection')
            gate = Capacity(root, reserve=64 << 20, sponsor_floor=0)
            rejected(gate.refresh, a, b)
            rejected(gate.refresh, a, a)
            start = time.monotonic()
            rosters = []
            for h in range(1, n+1):
                if h > 1:
                    a.append(raw(at(doc, h)))
                roster = sorted(a.chain.state['validators'])
                if not rosters or rosters[-1][1] != roster:
                    rosters.append((h, roster))
                if h in roots:
                    check(a.legacy_root() == roots[h], 'Different historical CID')
            while b.chain.height < n:
                before = b.chain.height
                for height in range(before+1, min(n, before+4)+1):
                    objects = a.objects(height)
                    key = next(iter(objects))
                    b.receive(key, objects.__getitem__)
                check(b.chain.height > before, 'Stalled')
            gate.refresh(a, b)
            chain, height, cid, grants = gate.snapshot
            rows = [dict(chain=chain, height=h, cid=roots[h]) for h in range(1, n+1)]
            check(gate.allows(rows, False) and not gate.allows(rows[:-1], False), 'Lag')
            empty = Capacity(root, reserve=1, sponsor_floor=a.chain.state['accounts']['sponsor']['balance'])
            empty.refresh(a, b)
            check(not empty.allows(rows, True) and empty.allows(rows, False), 'Grant separation')
            proof = a.floor()
            state = a.chain.state_commitment()
            tx = transaction_id(doc['seals'][2]['native_block']['body']['transactions'][0])
            check(b.legacy_root() == cid == roots[n], 'Replica drift')
            elapsed = time.monotonic()-start
        (root/'primary').unlink()
        rejected(open_db, 'copy', None)
        start = time.monotonic()
        with closing(open_db('copy', proof)) as recovered:
            check(recovered.chain.state_commitment() == state, 'State drift')
            check(recovered.lookup(tx) == (3, raw(at(doc, 3))), 'Lost old payment')
            result = dict(height=n, rosters=rosters, checkpoint=proof, state=state,
                          oldPayment=tx, legacyRoot=cid, grantHeadroom=grants,
                          replicaBytes=(root/'copy').stat().st_size,
                          coldSeconds=round(time.monotonic()-start, 3),
                          migrationAndReplicaSeconds=round(elapsed, 3))
            if reconcile:
                for h, expected in reconcile.items():
                    for attempt in range(2):
                        check(recovered.lookup(expected) == (h, raw(at(doc, h))), "Receipt mismatch")
                    check(recovered.floor() == proof, "Unexpected advance")
                result["reconciled"] = reconcile
            with recovered.db:
                recovered.db.execute('delete from proofs where h=?', (n,))
        rejected(open_db, 'copy', proof)
        return result


if __name__ == '__main__':
    roots = {int(l.split()[0]): l.split()[-1] for l in Path(sys.argv[2]).read_text().splitlines()
             if l and l.split()[0].isdecimal()}
    print(json.dumps(qualify(json.loads(Path(sys.argv[1]).read_bytes()), roots), indent=2))
