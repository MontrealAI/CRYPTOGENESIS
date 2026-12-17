"""One-shot clients. Private fixture material never enters the proof store."""
import json
import secrets
import sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptogenesis import backup, wallet, ledger, certified_time
from cryptogenesis.codec import canonical
from port import c, fresh, policy, digest, transaction_id
from proof_mirror import raw, require, publish
from recognition import request, account
from proofs import restore, receipt, current


def send(value):
    print(raw(value).decode(), flush=True)


def expect_refusal(fn):
    try:
        fn()
    except ValueError:
        return
    raise ValueError('Expected refusal')


def first(data):
    _, chain, _ = restore(Path('survivor'), data['anchor'])
    holder = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(data['credential']))
    record = data['record']
    require(holder.public_key().public_bytes_raw().hex() == record['holder'], 'Wrong prior credential')
    keys = fresh()
    payload = dict(owner=account(record), policy=digest(policy(keys)), chain=chain.chain_id,
                   pins=data['anchor']['pins'], wallet=wallet.wallet_document(keys))
    # Save before submission so an interrupted response does not strand the wallet.
    publish(Path('return.bin'), raw(backup._seal(canonical(payload), data['password'])))
    send(dict(claim=request(chain, record, holder, keys),
              alternate=request(chain, record, holder, fresh())))


def second(data):
    bundle = json.loads(Path('return.bin').read_bytes())
    password = data['password']
    expect_refusal(lambda: backup._open(bundle, password+'!'))
    changed = dict(bundle, ciphertext=('B' if bundle['ciphertext'][0] == 'A' else 'A') +
                   bundle['ciphertext'][1:])
    expect_refusal(lambda: backup._open(changed, password))
    payload = backup._open(bundle, password)
    keys = wallet.validate_wallet(payload.pop('wallet'), c)
    anchor = data['anchor']
    require(payload['pins'] == anchor['pins'] and payload['chain'] == anchor['pins']['chain']
            and digest(policy(keys)) == payload['policy'], 'Wrong wallet or chain')
    owner = payload['owner']
    nonce = secrets.token_hex(32)
    send(dict(nonce=nonce))
    answer = json.loads(input())
    checks = []
    for mode in ('direct', 'relay'):
        doc, chain, rows = restore(Path(mode), anchor)
        # No receipt pointer, original portal or local transaction cache is needed.
        matches = [transaction_id(item) for seal in doc['seals']
                   for item in seal['native_block']['body']['transactions']
                   if item['body']['kind'] == 'sponsor_account'
                   and item['body']['payload']['account'] == owner]
        require(len(matches) == 1, 'No unique reward')
        ticket = dict(payload, tx=matches[0])
        old = receipt(doc, rows, ticket)
        expect_refusal(lambda: receipt(doc, rows, dict(ticket, tx='0'*64)))
        require(chain.state['accounts'][owner]['policy'] == policy(keys), 'Wrong owner')
        height = current(doc, chain, anchor, nonce, answer)
        checks.append(dict(receipt=old, height=height, balance=rows[-1]['accounts'][owner][0]))
    require(checks[0] == checks[1], 'Readers disagree')
    expect_refusal(lambda: current(doc, chain, anchor, 'changed', answer))
    expect_refusal(lambda: current(doc, chain, anchor, nonce, answer, answer['issued']+61))
    few = dict(answer, approvals=dict(list(answer['approvals'].items())[:1]))
    expect_refusal(lambda: current(doc, chain, anchor, nonce, few))
    # Even a still-valid prior checkpoint cannot substitute for the challenged head.
    earlier = dict(doc, checkpoints=doc['checkpoints'][:-1])
    expect_refusal(lambda: current(earlier, chain, anchor, nonce, answer))
    send(dict(verified=checks[0]))
    command = json.loads(input())
    require(command == dict(to='bob', amount=5, fee=9), 'Unexpected payment')
    current(doc, chain, anchor, nonce, answer)
    tx = chain.transaction('transfer', owner, dict(to='bob', amount=5))
    require(tx['payload']['fee'] == command['fee'], 'Fee changed')
    item = ledger.envelope(tx, wallet.sign_message(c, keys, ledger.tx_message(tx)))
    certified_time.preview_at_head(chain, [item])
    send(dict(item=item, tx=transaction_id(item)))
    final = json.loads(input())
    require(final['pins'] == payload['pins'] and final['height'] == height+1, 'Chain changed')
    later, advanced, results = restore(Path('final-reader'), final)
    require(later['seals'][:-1] == doc['seals'] and later['checkpoints'][:-1] == doc['checkpoints']
            and results[-1]['ids'] == [transaction_id(item)] and receipt(later, results, ticket) == old
            and advanced.state['accounts'][owner]['policy'] == policy(keys), 'Settlement mismatch')
    send(dict(height=advanced.height, settlement=results[-1]['settlements'][0],
              balance=results[-1]['accounts'][owner][0]))


if __name__ == '__main__':
    {'claim': first, 'restore': second}[sys.argv[1]](json.loads(input()))
