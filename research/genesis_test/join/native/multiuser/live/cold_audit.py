"""Verify TEST history from public CID objects and two independently supplied roots.

No browser snapshots, private controller, JSON state dumps or credentials are needed.
"""
from importlib.metadata import version
import json
from pathlib import Path
import re
import sys

from cryptogenesis.codec import digest
from port import StandardNativeLedger, c, certified_time, loads, replay
from exercise import PILOT, SHOW, cid, raw, sha
from endurance import LOAD


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def restore(folder, first, last):
    seen = set()

    def read(ref):
        require(isinstance(ref, str) and re.fullmatch(r'bafkrei[a-z2-7]{52}', ref), 'CID')
        file = folder / ref
        require(file.stat().st_size <= 1048576, 'oversize')
        data = file.read_bytes()
        require(cid(data) == ref, 'object hash')
        seen.add(ref)
        value = loads(data)
        require(raw(value) == data, 'noncanonical')
        return value

    tip = read(last)
    keys = ('seals', 'checkpoints', 'receipts')
    require(set(tip) == {'schema', 'profile', *keys} and
            tip['schema'] == 'join-native-history-1', 'manifest')
    n = len(tip['seals'])
    require(1 <= n <= 40 and all(len(tip[k]) == n for k in keys), 'history length')
    roots = []
    for h in range(1, n + 1):
        prefix = {**tip, **{k: tip[k][:h] for k in keys}}
        ref = cid(raw(prefix))
        require(h != 1 or ref == first, 'wrong bootstrap')
        require(read(ref) == prefix, 'prefix')
        roots.append(ref)
    doc = read(tip['profile'])
    require(set(doc) == {'chain', 'genesis', 'policy', 'pin'}, 'profile')
    for key in keys:
        doc[key] = [read(ref) for ref in tip[key]]
    return doc, roots, tip['receipts'], len(seen)


def assignment(chain, roots, events):
    spec = dict(chain=chain, root=roots[len(events)-1], tip=events[-1]['block'],
                task='reconcile visitor grants, transfers and all ledger fees through the pinned tip')
    report = dict(grants=sum(e['action'] == 'sponsor_account' for e in events),
                  sent=sum(e['amount'] for e in events if e['action'] == 'transfer'
                           and e['actor'].startswith('guest-')),
                  fees=sum(e['fee'] for e in events), blocks=len(events))
    a = digest('join-check-spec-1', spec)
    b = digest('join-check-result-1', [a, report])
    return dict(spec=a, evidence=b, verdict=digest('join-review-1', [a, b, True]), report=report)


def match(plan, events):
    require(len(events) == len(plan), 'script count')
    names = ['sponsor', 'alice', 'bob', 'recipient']
    for step, event in zip(plan, events, strict=True):
        if ' ' in step:
            who, to, amount = step.split()
            require((event['action'], event['actor'], event['to'], event['amount']) ==
                    ('transfer', names[int(who)], to, int(amount)), 'transfer terms')
        else:
            expected = dict(grant='sponsor_account', replace='replace_validator',
                            growth='admit_capability').get(step, step)
            require(event['action'] == expected, 'script order')


def script_rows(events, track, records):
    # Visitor labels are controller metadata. Don't infer intent or attendance
    # from a certificate. Require the original roster of submitted IDs.
    require(len(records) == len(events), 'missing entries')
    selected = []
    for record, event in zip(records, events, strict=True):
        require(record['ids'] == [event['tx']] and record['cid'] == event['root']
                and record['height'] == event['height'], 'entry binding')
        label = record['track']
        if event['height'] == 1:
            require(label == 'bootstrap', 'bootstrap')
        elif label == track:
            selected.append(event)
        else:
            require(label == 'visitor' and (event['actor'].startswith('guest-')
                    or event['action'] == 'sponsor_account'), 'unexpected visitor')
    return selected


def audit(folder, first, last, mode, index=None):
    require(__debug__ and version('wasmtime') == '51.0.0', 'use pinned runtime with checks')
    doc, roots, receipts, count = restore(folder, first, last)
    end, _, rows = replay(doc, False, recover=True)
    ledger = StandardNativeLedger(doc['genesis'], c)
    supply = sum(x['balance'] for x in ledger.state['accounts'].values())
    require(supply == 10000, 'supply')
    events, grants, transfers = [], set(), []
    work = None
    for h, (seal, row) in enumerate(zip(doc['seals'], rows, strict=True), 1):
        block = seal['native_block']
        item, = block['body']['transactions']
        body = item['body']
        p = body['payload']
        actor = body['actor']
        action = p.get('stage', p.get('action', body['kind']))
        terms = p.get('input', {})
        before = ledger.state['accounts']
        prior = {k: v['balance'] for k, v in before.items()}
        old = ledger.state.get('compute', {}).get('storage', {}).get('pages')
        receipt = ledger.commit(block)
        require(receipt['state_root'] == row['receipt']['state_root'], 'execution root')
        accounts = ledger.state['accounts']
        delta = {k: v['balance'] - prior.get(k, 0) for k, v in accounts.items()}
        compute = ledger.state.get('compute', {})
        jobs = compute.get('jobs', {})
        job = jobs.get('join-qualification')
        locked = sum(v['escrow'] for v in jobs.values())
        require(sum(x['balance'] for x in accounts.values()) + locked == supply, 'conservation')
        fee = row['fees']
        require(fee == delta['fees'] == p.get('fee', 0), 'fee collector')
        txid, = row['ids']
        require(txid == sha(raw(item)) and len(row['certificate']) >= 3, 'finality')
        require(not events or events[-1]['state'] != receipt['state_root'], 'unchanged state')
        if action in ('sponsor_account', 'transfer'):
            dest = p['account'] if action == 'sponsor_account' else p['to']
            require(delta[actor] == -p['amount'] - fee and delta[dest] == p['amount'], 'debit/credit')
            if action == 'sponsor_account':
                require(dest not in grants and dest not in prior and p['amount'] == 100, 'grant')
                grants.add(dest)
            else:
                transfers.append(item)
        if terms.get('job') == 'join-qualification':
            if action == 'job_commission':
                require(work is None and delta['sponsor'] == -40-fee, 'deposit')
                work = assignment(doc['chain'], roots, events)
                require([job[k] for k in ('sponsor', 'worker', 'reviewer', 'arbiter')] ==
                        ['sponsor', 'alice', 'bob', 'recipient'], 'principals')
            for key in ('spec', 'evidence', 'verdict'):
                if key in terms:
                    require(terms[key] == work[key], 'work commitment')
            if action == 'job_settle':
                require(job['status'] == 'settled' and job['escrow'] == 0
                        and delta['alice'] == 40-fee, 'worker payment')
        if mode != 'prefix' and action in ('replace_validator', 'commerce'):
            require(job and job['status'] == 'submitted' and job['escrow'] == 40, 'open liability')
        pages = compute.get('storage', {}).get('pages')
        if action == 'admit_capability' and mode != 'prefix':
            require((old, pages) == (80, 81), 'storage change')
        events.append(dict(height=h, block=ledger.tip, tx=txid, state=receipt['state_root'],
                           root=roots[h-1], receipt=receipts[h-1],
                           settlement=row['settlements'][0], signers=row['certificate'],
                           issued=doc['checkpoints'][h-1]['statement']['issued_at'],
                           action=action, actor=actor, to=p.get('to', p.get('account')),
                           amount=p.get('amount', terms.get('amount')), fee=fee,
                           escrow=locked, status=job and job['status'], pages=pages))
    require(ledger.tip == end.tip and events[0]['action'] == 'compute', 'wrong history')
    require(len({e['tx'] for e in events}) == len(events), 'duplicate')
    # A historical check of a stale envelope is different from observing a live retry.
    rejected = []
    for item in transfers:
        try:
            certified_time.preview_at_head(ledger, [item])
        except ValueError as exc:
            require('nonce' in str(exc) or 'expired' in str(exc), 'unexpected retry refusal')
            rejected.append(sha(raw(item)))
        else:
            raise ValueError('repeat accepted')
    if mode != 'prefix':
        plan = {'pilot': PILOT, 'load': LOAD, 'show': SHOW}[mode]
        require(locked == 0 and sum(e['action'] == 'job_settle' for e in events) == 1, 'settlement')
        selected = events[1:]
        if index is not None:
            records = json.loads(Path(index).read_bytes())
            require(all(r['chain'] == doc['chain'] for r in records), 'entry chain')
            selected = script_rows(events, mode, records)
        match(plan, selected)
        if mode == 'load':
            review, = [e for e in events if e['action'] == 'job_review']
            require(set(review['signers']) == {'seat-a', 'seat-b', 'seat-e'}, 'replacement vote')
    return dict(mode=mode, scripted=None if mode == 'prefix' else len(selected), objects=count, chain=doc['chain'], first=first, last=last,
                supply=supply, escrow=locked, fees=accounts['fees']['balance'],
                work=work, replayRefusals=rejected, events=events)


if __name__ == '__main__':
    print(json.dumps(audit(Path(sys.argv[1]), *sys.argv[2:]), indent=2))
