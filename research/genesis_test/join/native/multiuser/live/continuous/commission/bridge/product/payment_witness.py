"""Signer-free #260 observation of an exclusive TEST grant + two payments.

No RPC, signing, consensus, or authority to assert a physical outage.
The operator supplies independently captured pins and the participant supplies
the expected new policy digest and transaction IDs via a separate channel.
"""
from hashlib import sha256
import json
import re

from proofs import raw


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(value):
    return sha256(raw(value)).hexdigest()


def accounts(db):
    return {key: (value['balance'], value['nonce'], digest(value['policy']))
            for key, value in db.chain.state['accounts'].items()}


def prior_receipt(db, txid, height):
    h, data = db.lookup(txid)
    require(h <= height, 'Prior receipt beyond cut')
    return digest(json.loads(data)['receipts'])


class PaymentWitness:
    """Wrap a #260 follower on a single writer. Never authorizes a payment."""

    def __init__(self, observer, *, cut, prior, policy, recipient, amounts):
        db = observer.archive
        require(observer.follow and not observer.replica, 'Dedicated observer required')
        require(cut and observer.floor() == cut, 'Independent cut mismatch')
        require(re.fullmatch('[0-9a-f]{64}', policy), 'Expected public policy digest')
        require(len(amounts) == 2 and all(type(n) is int and n > 0 for n in amounts)
                and sum(amounts) + 18 <= 100,
                'Two positive TEST payments required')
        before = accounts(db)
        require(recipient in before and recipient not in ('sponsor', 'fees'), 'Wrong recipient')
        require(all(owner != policy for _, _, owner in before.values()), 'Existing sender policy')
        self.cut = dict(cut)
        self.last = dict(cut)
        self.prior = prior
        self.receipt = prior_receipt(db, prior, cut['height'])
        self.policy, self.recipient, self.amounts = policy, recipient, tuple(amounts)
        self.observer = observer
        self.ids = []
        self.sender = None
        self.before = before
        self.rows = []
        self.finished = False

    def observe(self):
        """Call immediately after each successful native append, before the next."""
        require(not self.finished and len(self.ids) < 3, 'Observation complete')
        db = self.observer.archive
        now = self.observer.floor()
        require(now['chain'] == self.cut['chain'] and now['height'] == self.last['height'] + 1,
                'Unexpected observation gap')
        h = now['height']
        objects = db.objects(h)
        chunk = json.loads(objects[now['link']])
        require(chunk['previous'] == self.last['link'], 'Wrong predecessor')
        block = json.loads(objects[chunk['seals']])['native_block']
        tx, = block['body']['transactions']
        txid = digest(tx)
        stored_h, row = db.lookup(txid)
        require(stored_h == h and txid not in self.ids and txid != self.prior, 'Duplicate or wrong ID')
        body = tx['body']
        actor, payload = body['actor'], body['payload']
        require(body['chain_id'] == now['chain'], 'Wrong chain')
        expected = self.before.copy()
        if not self.ids:
            require(body['kind'] == 'sponsor_account' and actor == 'sponsor' and
                    digest(payload['policy']) == self.policy and payload['amount'] == 100 and
                    payload['fee'] == 14, 'Unexpected TEST grant')
            target = payload['account']
            require(target.startswith('guest-') and target not in expected, 'Existing sender')
            expected[target] = (0, 0, self.policy)
        else:
            target = self.recipient
            require(body['kind'] == 'transfer' and actor == self.sender and
                    body['nonce'] == len(self.ids) - 1 and
                    payload == dict(to=target, amount=self.amounts[len(self.ids) - 1], fee=9),
                    'Unexpected TEST transfer')
        balance, nonce, owner = expected[actor]
        require(body['nonce'] == nonce, 'Nonce mismatch')
        expected[actor] = (balance - payload['amount'] - payload['fee'], nonce + 1, owner)
        for name, value in ((target, payload['amount']), ('fees', payload['fee'])):
            balance, nonce, owner = expected[name]
            expected[name] = (balance + value, nonce, owner)
        require(accounts(db) == expected, 'Balances, nonces or policies diverged')
        if not self.ids:
            self.sender = target
        self.before = expected
        self.ids.append(txid)
        self.rows.append(sha256(row).hexdigest())
        self.last = dict(now)

    def confirm_reopen(self, reopened, wallet_ids):
        require(len(self.ids) == 3 and self.ids == list(wallet_ids), 'Expected exact wallet IDs')
        db = reopened.archive
        require(not self.finished and self.observer.archive.db is not db.db
                and self.observer.archive.identity is None
                and db.path == self.observer.archive.path, 'Close and reopen the same observer')
        require(reopened.floor() == self.last and accounts(db) == self.before, 'Restart mismatch')
        require(prior_receipt(db, self.prior, self.cut['height']) == self.receipt, 'Prior receipt changed')
        for index, txid in enumerate(self.ids):
            h, data = db.lookup(txid)
            require(h == self.cut['height'] + 1 + index and sha256(data).hexdigest() == self.rows[index],
                    'Receipt mismatch on reopen')
        self.finished = True
        return dict(schema='test-payment-witness-1', cut=dict(self.cut), final=dict(self.last),
                    grant=self.ids[0], payments=self.ids[1:], rows=list(self.rows),
                    prior_receipt=self.receipt, accounts=digest(self.before),
                    physical_outage_verified=False, freshness_verified=False)
