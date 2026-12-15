"""Payment-only worker. Advance native state one certified block at a time."""
from collections import deque


class Stream(Reader):
    def __init__(self, profile, pins, live, selected):
        data = loads(profile)
        self.current = StandardNativeLedger(data['genesis'], c)
        self.pins, self.wp, self.pin = pins, data['policy'], data['pin']
        if (not browser_access.test_network(self.current) or 'native_compute' in data['genesis']
                or not self.current.chain_id == data['chain'] == pins['chain']
                or self.pin != pins['pin'] or pins['height'] != 1):
            raise ValueError('Unexpected profile')
        history.require_dual_family_witnesses(self.wp)
        self.keys = fresh() if live else None
        self.owner = visitor_id(policy(self.keys)) if live else 'sponsor'
        self.selected, self.found = selected, None
        self.recent, self.seen = deque(maxlen=32), set()
        self.anchor = self.last = None
        self.ready = False

    def summary(self):
        account = self.current.state['accounts'].get(self.owner)
        if self.keys and account and account['policy'] != policy(self.keys):
            raise ValueError('Wrong holder')
        return dict(height=self.current.height, tip=self.current.tip, head=digest(self.last),
                    address=self.owner, known=bool(account), balance=account['balance'] if account else 0,
                    nonce=account['nonce'] if account else 0)

    def feed(self, raw, prior):
        self.ready = False
        seal, cp, proofs = map(loads, raw)
        block = seal['native_block']
        when = cp['statement']['issued_at']
        height = self.current.height + 1
        anchor, keys = history.authenticate(self.wp, self.pin, cp, at_unix=when,
            minimum_height=height, previous=self.anchor, backend=c)
        if self.anchor is None:
            history._observes_history(keys)(self.current, None)
        advanced = verify_certified(self.current, seal, witness_keys=keys)
        history._observes_history(keys, anchor)(advanced, block)
        execution = self.current.fork().commit(block)
        if (advanced.state_commitment() != execution['state_root'] or advanced.height != height
                or height != anchor['height'] or advanced.tip != anchor['block_id']):
            raise ValueError('Execution and checkpoint disagree')
        if height == 1 and (advanced.tip != self.pins['tip'] or digest(cp) != self.pins['head']):
            raise ValueError('Unexpected first checkpoint')
        for item, proof in zip(block['body']['transactions'], proofs, strict=True):
            txid = transaction_id(item)
            if txid in self.seen:
                raise ValueError('Repeated transaction')
            self.seen.add(txid)
            packet = submission.browser_settlement(advanced, cp, lambda h: block['body'], txid,
                                                    height, at_unix=when)
            settlement = digest(dict(packet=packet, certificate=block['certificate']))
            if digest(proof) != settlement:
                raise ValueError('Settlement mismatch')
            tx = item['body']
            if tx['kind'] not in ('transfer', 'sponsor_account'):
                continue
            payload = tx['payload']
            dest = payload.get('to', payload.get('account'))
            row = dict(id=txid, height=height, signed=len(block['certificate']), kind=tx['kind'],
                       amount=payload['amount'], to=dest, sender=tx['actor'], fee=payload['fee'],
                       settlement=settlement)
            if self.owner in (tx['actor'], dest):
                self.recent.append(row)
            if txid == self.selected and tx['kind']=='transfer':
                self.found = row
            if hasattr(self, 'payment') and txid == transaction_id(self.payment):
                del self.payment
        self.current, self.last, self.anchor = advanced, cp, anchor
        if prior and height == prior['height']:
            self.compare(prior)
        return height

    def compare(self, prior):
        actual = self.summary()
        if any(actual.get(k) != v for k,v in prior.items()):
            raise ValueError('Stored checkpoint conflicts')

    def finish_stream(self, height, prior):
        if height != self.current.height or (prior and prior['height'] > height):
            raise ValueError('Truncated history')
        if self.keys:
            self._fresh()
        if prior and prior['height'] == height:
            self.compare(prior)
        self.ready = True
        return dict(**self.summary(), activity=list(self.recent), found=self.found,
                    accounts=sorted(self.current.state['accounts']),
                    fee=self.current.genesis['native_fees']['transfer'],
                    validators=sorted(self.current.state['validators']), seen=len(self.seen))


operator_dispatch = dispatch
def dispatch(op,*args):
    global actor
    if op == 'begin_stream' and actor is None:
        actor = Stream(*args)
        return True
    if isinstance(actor,Stream):
        if op == 'feed':
            return actor.feed(*args)
        if op == 'finish_stream':
            return actor.finish_stream(*args)
        if not actor.ready or not actor.keys or op not in ('send','grant','identify'):
            raise ValueError('Incomplete verification or read only')
    return operator_dispatch(op,*args)
