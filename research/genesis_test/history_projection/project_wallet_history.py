"""Project an authenticated native TEST feed to #283's read-only portable format.

Run in the reviewed original v3.3.3 Python environment. Use independently supplied
pins. A valid historical result proves no current liveness or service availability.
This command has no listener, signing, wallet secret, network or publishing role.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

from cryptogenesis import browser_access, codec, history, ledger, submission, wallet_network
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger

sys.path.insert(0, str(Path(__file__).resolve().parent))
from segments import cid, publish

MIB = 1 << 20
PARTS = ('seals', 'receipts', 'checkpoints')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path, limit=MIB):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        require(stat.S_ISREG(os.fstat(fd).st_mode), 'expected regular evidence file')
        raw = f.read(limit + 1)
    require(0 < len(raw) <= limit, 'evidence file size')
    return codec.loads(raw, max_bytes=limit)


def feed_bytes(entry, hints):
    feed = dict(schema='node-native-feed-2', entries=[entry])
    if hints:
        feed['sealParts'] = hints
    return codec.canonical(feed, max_bytes=16384)


def project(folder, *, profile_pin, first, head, mode, transaction=None, receipt=None, through=None):
    require((transaction is None) == (receipt is None), 'payment ID and receipt pin must be paired')
    for pin in [first, head] + ([] if transaction is None else [transaction, receipt]):
        require(re.fullmatch('[a-f0-9]{64}', pin), 'invalid receipt or checkpoint pin')
    profile = load(folder / 'profile.json')
    # A captured operator profile has its own independently approved SHA-256.
    # Its witness policy pin is distinct from the wallet network profile pin.
    if through is not None:
        require(type(through) is int and 1 <= through <= 128, 'invalid capture height')
        require(set(profile) == {'chain', 'genesis', 'policy', 'pin'}
                and sha(codec.canonical(profile)) == profile_pin, 'wrong operator profile')
        profile = dict(schema=wallet_network.PROFILE, chain_id=profile['chain'],
                       genesis=profile['genesis'], witness_policy=profile['policy'],
                       witness_pin=profile['pin'], minimum_height=1)
        profile_pin = wallet_network.profile_pin(profile)
    require(wallet_network.inspect_profile(profile, profile_pin) == 'research', 'TEST profile required')
    g = profile['genesis']
    c = StandardCrypto()
    current = StandardNativeLedger(g, c)
    require(browser_access.test_network(current) and 'founder_authority' not in g
            and g['native_asset'] == {'symbol': 'TEST', 'decimals': 0}
            and profile['minimum_height'] == 1, 'unsupported TEST profile')
    require(g.get('validator_membership') == ledger.VALIDATOR_REPLACEMENT_PROFILE
            and len(g['validators']) == len(g['governors']) == 4, 'expected four opening seats')
    expanded = mode == 'v2'
    require((expanded and g.get('validator_capacity') == ledger.EXPANDED_TEST_PROFILE)
            or (mode == 'legacy' and 'validator_capacity' not in g), 'unexpected capacity profile')
    wp, pin = profile['witness_policy'], profile['witness_pin']
    history.require_dual_family_witnesses(wp)
    latest = (load(folder / 'head.json') if through is None
              else load(folder / f'accept-{through}.json', codec.MAX_BYTES)['checkpoint'])
    require(sha(codec.canonical(latest)) == head, 'wrong signed head')
    tip, keys = history.authenticate(wp, pin, latest, at_unix=latest['statement']['issued_at'],
                                    minimum_height=1, backend=c)
    require(1 <= tip['height'] <= 128, 'history exceeds browser window')
    require(through is None or tip['height'] == through, 'wrong capture height')
    history._observes_history(keys)(current, None)
    compact = codec.canonical(dict(chain=current.chain_id, genesis=g, policy=wp, pin=pin))
    require(len(compact) <= MIB, 'profile exceeds browser limit')
    payload = dict(profile=compact.decode(), seals=[], receipts=[], checkpoints=[])
    remaining = 32*MIB - len(compact)
    blocks = {cid(compact): compact}
    hints = []
    link = None
    previous, target, pins = None, None, None
    seen = set()
    for h in range(1, tip['height'] + 1):
        response = (None if through is None
                    else load(folder / f'accept-{h}.json', codec.MAX_BYTES))
        cp = (load(folder / f'{h}.json') if through is None else response['checkpoint'])
        when = cp['statement']['issued_at']
        anchor, witnesses = history.authenticate(wp, pin, cp, at_unix=when,
            minimum_height=h, previous=previous, backend=c)
        require(anchor['height'] == h and when <= tip['issued_at'], 'checkpoint sequence')
        if h == 1:
            require(sha(codec.canonical(cp)) == first, 'wrong first checkpoint')
        seal_limit = current.round_envelope_budget if expanded else MIB
        seal = load(folder / f'seal-{h}.json', seal_limit)
        block = seal['native_block']
        advanced = verify_certified(current, seal, witness_keys=witnesses)
        history._observes_history(witnesses, anchor)(advanced, block)
        require((advanced.height, advanced.tip, advanced.state_commitment()) ==
                (h, anchor['block_id'], anchor['state_root']), 'seal differs from witness')
        receipts = []
        for item in block['body']['transactions']:
            txid = submission.transaction_id(item)
            require(txid not in seen, 'duplicate settlement')
            seen.add(txid)
            packet = submission.browser_settlement(advanced, cp, lambda _: block['body'],
                                                  txid, h, at_unix=when)
            proof = dict(certificate=block['certificate'], packet=packet)
            if txid == transaction:
                require(item['body']['kind'] == 'transfer', 'expected native transfer')
                require(sha(codec.canonical(proof)) == receipt, 'original receipt mismatch')
                target = h
            receipts.append(proof)
        if through is not None:
            expected = dict(checkpoint=cp, head=sha(codec.canonical(cp)), height=h,
                            tip=advanced.tip, ids=[r['packet']['id'] for r in receipts],
                            receipts=receipts)
            require(codec.canonical(response) == codec.canonical(expected),
                    'accepted result differs from native replay')
        objects = dict(seals=codec.canonical(seal, max_bytes=seal_limit),
                       receipts=codec.canonical(receipts, max_bytes=MIB),
                       checkpoints=codec.canonical(cp, max_bytes=MIB))
        remaining -= sum(map(len, objects.values()))
        require(remaining >= 0, 'history exceeds 32 MiB')
        for name in PARTS:
            payload[name].append(objects[name].decode())
        seal_cid, hint = publish(objects['seals'], blocks.__setitem__)
        if hint is not None:
            require(expanded, 'segmented seals require v2')
            hints.append([seal_cid, hint])
            remaining -= len(blocks[hint])
        for k in ('receipts', 'checkpoints'):
            blocks[cid(objects[k])] = objects[k]
        refs = {k: cid(objects[k]) for k in PARTS}
        chunk = codec.canonical(dict(schema='node-native-chunk-1', height=h, previous=link,
                                     profile=cid(compact), **refs), max_bytes=4096)
        remaining -= len(chunk)
        link = cid(chunk)
        blocks[link] = chunk
        if h == 1:
            manifest = dict(schema='join-native-history-1', profile=cid(compact),
                            **{k: [refs[k]] for k in PARTS})
            blocks[cid(codec.canonical(manifest))] = codec.canonical(manifest)
            pins = dict(chain=current.chain_id, pin=pin, height=1, head=first,
                        tip=advanced.tip, cid=cid(codec.canonical(manifest)))
        current, previous = advanced, anchor
    require(transaction is None or target is not None, 'payment absent')
    require(current.tip == tip['block_id'] and current.state_commitment() == tip['state_root']
            and (through is None or sha(codec.canonical(cp)) == head),
            'head differs from authenticated prefix')
    entry = dict(height=current.height, chain=current.chain_id, tip=current.tip, cid=link,
                 ids=[r['packet']['id'] for r in receipts])
    feed = feed_bytes(entry, hints)
    require(len(feed) <= remaining, 'feed and history exceed browser budget')
    report = dict(scope='historical TEST only', mode=mode, pins=pins, through=current.height,
                  tip=current.tip, feed_sha256=sha(feed), objects=len(blocks), segmented=len(hints))
    blob = None
    if transaction is not None:
        value = dict(schema='sovereign-test-payment-history-1', id=transaction, payload=payload)
        blob = json.dumps(value, separators=(',', ':'), ensure_ascii=True).encode('ascii')
        require(len(blob) <= 40*MIB, 'portable file exceeds 40 MiB')
        report.update(payment_height=target, receipt=receipt, sha256=sha(blob))
    return blob, report, feed, blocks


def save(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as out:
        out.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--mode', choices=('legacy', 'v2'), required=True)
    parser.add_argument('--through', type=int,
                        help='Read captured operator accept-N.json results through height N')
    for field in ('profile-pin', 'first', 'head'):
        parser.add_argument('--' + field, required=True)
    parser.add_argument('--transaction')
    parser.add_argument('--receipt')
    opts = vars(parser.parse_args())
    output = opts.pop('output')
    blob, report, feed, blocks = project(**opts)
    output.mkdir(mode=0o700)
    (output/'ipfs').mkdir(mode=0o700)
    for name, data in blocks.items():
        save(output/'ipfs'/name, data)
    if blob is not None:
        save(output/'payment.json', blob)
    index = codec.canonical(dict(schema='test-history-retention-1', feed=cid(feed),
                                 anchor=report['pins']['cid'], objects=sorted(blocks)),
                            max_bytes=65536)
    report['retention_cid'] = cid(index)
    save(output/'index.json', index)
    save(output/'report.json', codec.canonical(report))
    save(output/'feed.json', feed)
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
