"""Read-only station1 audit of two separately pinned public TEST archives."""
import base64
import hashlib
import json
import lzma
from pathlib import Path
import sys
import tarfile


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def refuse(*args, **kwargs):
    raise RuntimeError('Keyless replay refuses signing')


def cid(value):
    raw = json.dumps(value, separators=(',', ':'), sort_keys=True, ensure_ascii=False).encode()
    return 'b' + base64.b32encode(bytes([1, 85, 18, 32]) + hashlib.sha256(raw).digest()).decode().lower().rstrip('=')


def supported(tx, capabilities):
    # Policy of this reader only. Stop BEFORE applying a change it cannot interpret.
    if tx['kind'] == 'admit_capability' and not capabilities:
        raise ValueError('Unsupported capability admission')


def locate(events, policy, chain):
    matches = [e for e in events if e['kind'] == 'sponsor_account'
               and e['ownerPolicy'] == policy and e['chain'] == chain]
    require(len(matches) == 1, 'Missing or repeated grant')
    return matches[0]


def rejects(action, expected):
    try:
        action()
    except ValueError as e:
        if str(e) == expected:
            return True
        raise
    raise ValueError('Refusal absent')


def source(path, expected):
    require(path.stat().st_size < 8 << 20, 'Input bound')
    packed = path.read_bytes()
    require(hashlib.sha256(packed).hexdigest() == expected, 'Wrong historical fixture')
    if path.name.endswith('.tar.xz'):
        import io
        with tarfile.open(fileobj=io.BytesIO(packed)) as f:
            data = f.extractfile('trial.json').read()
        return json.loads(data)['history']
    return json.loads(lzma.decompress(packed))


def check(port, doc, policy, mode):
    # Native path authenticates checkpoints at historical issuance, seals, execution
    # and complete transaction settlements. Re-read transitions for obligations.
    final, _, rows = port.replay(doc, False, recover=True)
    state = port.StandardNativeLedger(doc['genesis'], port.c)
    manifest = dict(schema='join-native-history-1', seals=[], checkpoints=[], receipts=[],
                    profile=cid({k: doc[k] for k in ('chain', 'genesis', 'policy', 'pin')}))
    events, moves, held, paid, admissions = [], [], [], [], []
    owner = None
    before_change = None
    for h, (seal, row) in enumerate(zip(doc['seals'], rows, strict=True), 1):
        block = seal['native_block']
        item, = block['body']['transactions']
        tx = item['body']
        who, kind, p = tx['actor'], tx['kind'], tx['payload']
        prior = state.state
        if kind == 'admit_capability':
            require(h == 18 and rejects(lambda: supported(tx, False),
                                        'Unsupported capability admission'), 'Compatibility')
            before_change = dict(height=state.height, tip=state.tip)
        supported(tx, True)
        state = port.verify_certified(state, seal)
        current = state.state
        a, b = prior['accounts'], current['accounts']
        require(state.tip == row['receipt']['block_hash'] and state.height == h, 'Divergent replay')
        require(set(row['certificate']) <= set(prior['validators']), 'Inactive seat')
        jobs = current.get('compute', {}).get('jobs', {})
        escrow = sum(job['escrow'] for job in jobs.values())
        require(escrow + sum(x['balance'] for x in b.values()) == 10000, 'TEST conservation')
        require(row['fees'] == p.get('fee', 0), 'Fee')
        for account in a:
            require(a[account]['policy'] == b[account]['policy'], 'Changed account authority')
            require(b[account]['nonce'] == a[account]['nonce'] + int(who == account), 'Account nonce')
        if who != 'governance':
            require(tx['nonce'] == a[who]['nonce'], 'Unused nonce')
        for part in ('seals', 'checkpoints', 'receipts'):
            manifest[part].append(cid(doc[part][h-1]))
        event = dict(height=h, chain=doc['chain'], kind=kind, tx=row['ids'][0],
                     settlement=row['settlements'][0], receipt=manifest['receipts'][-1],
                     prefix=cid(manifest), fee=row['fees'], escrow=escrow)
        events.append(event)
        if kind == 'sponsor_account':
            event['ownerPolicy'] = port.digest(p['policy'])
            if event['ownerPolicy'] == policy:
                owner = p['account']
                require(owner not in a and b[owner]['balance'] == p['amount'] == 100 and
                        b[owner]['policy'] == p['policy'], 'Ownership')
        if owner:
            event.update(balance=b[owner]['balance'], nonce=b[owner]['nonce'])
        if kind == 'transfer':
            dest = p['to']
            require(a[who]['balance'] - b[who]['balance'] == p['amount'] + row['fees'] and
                    b[dest]['balance'] - a[dest]['balance'] == p['amount'], 'Transfer')
        if escrow:
            held.append(h)
            require(escrow == 40 and set(jobs) == {'join-qualification'}, 'Escrow')
            job = jobs['join-qualification']
            if kind in ('replace_validator', 'advance_profile'):
                require(jobs == prior['compute']['jobs'] and b == a, 'Outstanding obligation changed')
                event['unchangedJob'] = port.digest(job)
        if p.get('action') == 'job_settle':
            job = prior['compute']['jobs']['join-qualification']
            worker = job['worker']
            require(worker == who and job['escrow'] == 40 and not escrow and
                    jobs['join-qualification']['status'] == 'settled' and
                    b[worker]['balance'] == a[worker]['balance'] + 40 - row['fees'], 'Settlement')
            paid.append(h)
        if kind == 'replace_validator':
            require(set(current['validators']) ==
                    (set(prior['validators']) - {p['outgoing']}) | {p['incoming']}, 'Roster transition')
            moves.append(dict(height=h, incoming=p['incoming'], outgoing=p['outgoing']))
        if kind == 'advance_profile':
            admissions.append([h,p['stage']])
        if kind == 'admit_capability':
            require(prior['compute']['storage']['pages'] == 80 and current['compute']['storage']['pages'] == 81
                    and b == a and jobs == prior['compute']['jobs'], 'Storage transition')
    require(state.tip == final.tip and state.state_commitment() == final.state_commitment(), 'Terminal state')
    grant = locate(events, policy, doc['chain'])
    require(grant['height'] == 2, 'Grant lookup')
    require(rejects(lambda: locate(events + [grant], policy, doc['chain']), 'Missing or repeated grant')
            and rejects(lambda: locate(events, policy, 'other-chain'), 'Missing or repeated grant'),
            'Claim binding')
    balances = [[e['height'], e['balance'], e['nonce']] for e in events if 'balance' in e]
    if mode == 'legacy':
        require(balances == [[2,100,0],[3,107,0],[4,93,1]] and
                cid(manifest) == 'bafkreidft7lpsd2qik6ywx45f6wrvnjexkpn763k4mitvjd6i3tpxj5cwe', 'LEGACY')
    else:
        require(held == list(range(7,13)) and paid == [13] and admissions == [[6,'compute'],[10,'commerce']]
                and [m['height'] for m in moves] == [9,14] and 'seat-e' in rows[14]['certificate']
                and all('seat-c' not in r['certificate'] for r in rows[14:]) and before_change['height'] == 17
                and balances[-1] == [19,70,2] and events[-1]['kind'] == 'transfer', 'Registry succession')
    for e in events:
        del e['chain']
    return dict(chain=doc['chain'], height=state.height, root=cid(manifest), state=state.state_commitment(),
                grant=grant['tx'], fees=sum(r['fees'] for r in rows), held=held, payouts=paid, moves=moves,
                admissions=admissions, restrictedReaderStop=before_change, events=events)


def main(node, registry, legacy):
    require(__debug__ and (node/'STATION.version').read_text().strip() == 'station1', 'Expected station1')
    sys.path[:0] = [str(node), str(node/'research/genesis_test/join/native/web')]
    import port
    port.StandardCrypto.sign = port.crypto.OpenSSLCrypto.sign = port.crypto.OpenSSLCrypto.generate = refuse
    result = dict(scope='Historical TEST only. Separate chains. No live balance or custody assertion.')
    for mode, path, sha, policy in (
        ('registry', registry, '07581f1de7e0b86da65d9038becba669b3f5184e838fe761a8b79ccb140d8068',
         '1a2d58313c8635184b30bf11b332ba46180b2bfbbe14ead6298446b28bc19be8'),
        ('legacy', legacy, 'e3b39fd21360e61e5b133f45ee8bcaeefbd574cde2242350c7c744b5358041a9',
         'c8658b978e42485e9b3227694189e9df34067063377443d750b3a408dfa015e9')):
        result[mode] = check(port, source(path, sha), policy, mode)
    require(result['registry']['chain'] != result['legacy']['chain'], 'Expected independent histories')
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__ == '__main__':
    main(*[Path(x).resolve() for x in sys.argv[1:]])
