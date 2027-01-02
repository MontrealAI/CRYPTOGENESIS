"""Exact mixed R3.18 native intake adapter for a private/local trial only.
No live listener, no funding signer, no automatic grants, no role transport.
Use exclusively an independently authenticated witnessed head.
"""
from cryptogenesis.submission import TransactionPool, transaction_id
from cryptogenesis.codec import loads,canonical
from cryptogenesis import ledger as L
from public_read_poc import need

class NativeIntake:
    def __init__(self, root, origin, sponsor):
        self.pool=TransactionPool(root,origin)
        self.origin=origin
        self.sponsor=sponsor
    def _body(self, raw, ledger):
        item=loads(raw)
        body=L._object(item['body'])
        need(body.get('chain_id')==self.origin==ledger.chain_id,'WRONG_CHAIN')
        return item,body
    def participant(self, raw, ledger):
        item,body=self._body(raw,ledger)
        need(body.get('kind') in ('transfer','compute'),'PUBLIC_KIND_REFUSED')
        return self.pool.submit(item,ledger)
    def funding_internal(self, raw, ledger, *, approved_account, approved_amount):
        """Only an existing authorized, already signed sponsor envelope; never public."""
        item,body=self._body(raw,ledger)
        payload=body.get('payload',{})
        need(body.get('kind')=='sponsor_account' and body.get('actor')==self.sponsor and
             payload.get('account')==approved_account and payload.get('amount')==approved_amount,
             'FUNDING_SCOPE')
        return self.pool.submit(item,ledger)
    def reconcile(self, ledger, witnessed_blocks):
        """Internal: caller has verified every certificate and witness checkpoint."""
        self.pool._plans(ledger,witnessed_blocks,reserve=False,count=1)
    def status(self,identity):
        return self.pool.receipt(identity)


