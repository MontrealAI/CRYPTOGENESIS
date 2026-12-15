"""Signer-free replay of one synthetic TEST history. Use the pinned source in a clean Linux venv."""
import gzip
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import archive, codec, crypto, history
from qualification.chartered_controller import (
    HEAD, Controller, StandardCrypto, StandardNativeLedger, anchor, verify_payment,
)
from sovereign_compute import native

PINS = {
  "bundle": "cd38c3b006d2d273c05de34aeac719528845cd6c9f8bd76124f91dfa2d66a2fc",
  "size": 9422045,
  "source": "552b04f417dc5202360b0850f0b0db3ae6efc437",
  "wheel": "58fccdcc5e838da01b4bfcd63cadc4f41a3ca7aef6f83f90bea953a9c5d2da0b",
  "initial": "dbe9efaca84c8f0db03cc83fefea9fd7c8e1f25d2655e2a9d5c67e5dec1d1356",
  "policy": "36825331ba46a59f7dea485e4aa7c064950bca506f4713aa9be3e00438a23d7c",
  "final": "f9638459591be2de950b54535ce54dad5fbeb0cf66379d0e7aeae6cc2ba6c09b",
  "history": "805eae5f65f2e3485631533fa776f4ddacada6f4ef85c07b41213c410727f755",
  "tx": "cb3cfdbff7cf3ec5ca464daba01296cd6fe669402253e183984e37dcb3c77556",
  "tip": "d0592910d95e05ff9c46cb102ee4a70db8a234ba3f6b918d71f1de5ce70d584dc3ea170192260b93a06d8f6f1fa1a712:6d85155e12b51795f2f18cf84d63f488d1c5a8717d133655731fb798a4df74072c1a1d4a4e1cd38bcf8fb74c8b872f8d",
  "root": "b89f1109eecbbd7d13c3bbd4d0b58ca763b44d435633765dac47882ece16ee16ca889329d49432af96fc47068ae9dc37:38dae05161ce5780064b6ef9283b70c04b72dc8b6ef348f036e102d85901a5a3cdbd356b4955125db17e47d9ffb02960",
  "module": "0abaccaeaa974d01cec3c573db92a417c40922762b7813b9acd39efc713e71fb",
  "chain": "cd298313c77d9258d95dd410cc0a98a2a9fd65764703de3a1f7c4147ba955d9102ae1ba6c54bde3eee2eb42e1fca5957:bb866d13802be65685a74e20936ac698c568482495a5a355dea7a89cfba48eaaf47a07d572dda26757605a31ef3c7b5a",
  "start": "338631aff4995a461a15e39b53cd96b296b3b50d1542735271103dc7819792b68244a3fa09b751502bea7d66a2be300f:38e6ac69d1ae6b6f880ae3e07a82efc737f1449581d5a019a990fd9dfcbc6a16f216fbc38932b3577dc62dc98e99cb74"
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def blocked(*args, **kwargs):
    raise RuntimeError("signing and key generation disabled")


for cls in (crypto.OpenSSLCrypto, StandardCrypto):
    cls.sign = cls.generate = blocked


def read_bundle(path):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == PINS['bundle'], 'bundle digest')
    header, data = gzip.decompress(raw).split(b'\n', 1)
    meta = codec.loads(header)
    require(meta['schema'] == 'sovereign.continuity.v1' and meta['scope'] == 'local TEST',
            'unsupported receipt')
    require(all(meta[k] == PINS[k] for k in ('source', 'wheel')), 'build')
    for k in ('policy', 'initial', 'final'):
        require(sha256(codec.canonical(meta[k])).hexdigest() == PINS[k], k)
    require(sha256(data).hexdigest() == PINS['history'], 'history')
    return meta, data


def restart_trial(root, genesis, blocks, floor, payment, meta):
    """Recreate both process exits with certified inputs. No network, new blocks or live store."""
    db = root / 'rehearsal'
    ctl = Controller.create(db, genesis)
    try:
        for h, block in enumerate(blocks, 1):
            if h not in (18, 24):
                ctl.record(block)
                ctl.apply()
                if h == 7:
                    require(anchor(ctl.ledger) == floor, 'wallet floor')
                    ticket = ctl.submit(payment)
                    require(ticket['accepted'] and not ticket['duplicate'], 'queue')
                continue
            ctl.close()
            # A child gets just one block, public origin and retained checkpoint.
            raw = codec.canonical(dict(genesis=genesis, floor=floor, block=block))
            proc = subprocess.run([sys.executable, '-IB', __file__, '--cut', str(db)],
                                  input=raw, timeout=180)
            require(proc.returncode == 73, 'interruption')
            with closing(sqlite3.connect(db / 'ledger.sqlite3')) as store:
                applied, = store.execute('SELECT max(height) FROM blocks').fetchone()
                record, = store.execute('SELECT value FROM metadata WHERE key=?', (HEAD,)).fetchone()
                require(applied == (17 if h == 18 else 24) and codec.loads(record) == block,
                        'durable cut')
            ctl = Controller(db, genesis, floor)
            chain = ctl.ledger
            rules = chain.state['founder_authority']['continuity']
            observed = dict(**anchor(chain), state_root=chain.state_commitment(),
                            revision=rules['revision'],
                            verifier=codec.digest('certified-verifier', rules['verification']))
            require(meta['restart'][str(h)] == observed, 'restart receipt')
            retry = ctl.submit(payment)
            require(retry['id'] == ticket['id'] and
                    ticket['transaction_id'] == retry['transaction_id'] == PINS['tx'], 'retry identity')
            if h == 18:
                require(retry['status'] == 'pending' and retry['duplicate'], 'pending retry')
            else:
                require(retry == meta['payment-receipt'] == ctl.submit(payment), 'lost acknowledgment')
        require(ctl.ledger.tip == PINS['tip'] and ctl.ledger.state_commitment() == PINS['root']
                and ctl.submit(payment) == meta['payment-receipt'], 'terminal commitments')
    finally:
        ctl.close()


def replay(path, root):
    meta, data = read_bundle(path)
    file = root / 'history.jsonl'
    file.write_bytes(data)
    header, *blocks, footer = map(codec.loads, data.splitlines())
    genesis = header['genesis']
    require('opening_continuity' in genesis and len(blocks) == footer['height'] == 41, 'draft history')
    policy, initial, final = (meta[k] for k in ('policy', 'initial', 'final'))
    pin = history.policy_digest(policy)
    now = final['statement']['issued_at']
    old, _ = history.authenticate(policy, pin, initial, at_unix=initial['statement']['issued_at'])
    end, keys = history.authenticate(policy, pin, final, previous=old, at_unix=now)
    require(old['height'] == 7 and old['block_id'] == PINS['start'] and
            old['chain_id'] == PINS['chain'] == end['chain_id'] and end['height'] == 41 and
            end['block_id'] == PINS['tip'] and end['state_root'] == PINS['root'], 'checkpoints')
    check = history._observes_history(keys, old, end)

    def observe(chain, block):
        check(chain, block)
        state, h = chain.state, chain.height
        locked = native.locked_supply(state)
        require(sum(a['balance'] for a in state['accounts'].values()) + locked == 10**18, 'supply')
        require({k: v['policy'] for k, v in state['accounts'].items()} ==
                {k: v['policy'] for k, v in genesis['accounts'].items()}, 'account policies')
        if h < 7:
            return
        rules = state['founder_authority']['continuity']
        require(rules['revision'] == sum(h >= cut for cut in (11, 18, 22, 30)), 'revision')
        require(locked == (30 if h < 25 else 13 if h == 25 else 0), 'escrow')
        jobs = state['compute']['jobs']
        if h < 25:
            require([jobs[k]['escrow'] for k in ('earned', 'unused')] == [17, 13], 'open jobs')
        if h >= 25:
            require(jobs['earned']['status'] == 'settled', 'settlement')
        if h >= 26:
            require(jobs['unused']['status'] == 'refunded', 'refund')
        if h == 18:
            from base64 import b64decode
            module = rules['verification']['program']['module']
            require(module.encode() not in codec.canonical(genesis) and
                    sha256(b64decode(module)).hexdigest() == PINS['module'], 'new verifier')

    chain = archive.verify_archive(file, expected_chain_id=PINS['chain'], expected_tip=PINS['tip'],
                                   observe_state=observe, ledger_type=StandardNativeLedger,
                                   crypto=StandardCrypto())
    require(chain.height == 41 and chain.state_commitment() == PINS['root'], 'replay')
    payment, = blocks[23]['body']['transactions']
    require(sha256(codec.canonical(payment)).hexdigest() == PINS['tx'], 'original payment')
    result = verify_payment(file, policy, pin, initial, final, meta['payment-receipt'], payment,
                            at_unix=now, retained=old)
    require((result['height'], result['amount'], result['fee'], result['nonce']) == (24, 7, 9, 2),
            'payment effect')
    floor = {k: old[k] for k in ('chain_id', 'height', 'block_id')}
    restart_trial(root, genesis, blocks, floor, payment, meta)
    print('TEST 552b04f | 41 blocks | restart 18/24 | payment 1 x 7 | fee 9 | escrow 0')
    print(json.dumps(dict(transaction=PINS['tx'], tip=chain.tip, root=chain.state_commitment())))


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--cut':
        item = codec.loads(sys.stdin.buffer.read())
        controller = Controller(Path(sys.argv[2]), item['genesis'], item['floor'])
        controller.record(item['block'])
        if item['block']['body']['height'] == 24:
            controller.apply()
        os._exit(73)
    elif len(sys.argv) == 2:
        with TemporaryDirectory() as directory:
            replay(Path(sys.argv[1]), Path(directory))
    else:
        raise SystemExit('Supply the path to 552b04f-h41.bin')
