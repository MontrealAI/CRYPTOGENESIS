"""Two one-shot admissions on the existing four-seat H3 restore boundary.

Never install behind the returning-wallet decision. The launcher must supply
a separately approved run, a pinned floor and authenticated phase records.
This module does not sign, acquire credentials, open a disk or start a host.
"""
from copy import deepcopy
from cryptogenesis.certified_time import preview_at_head
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from payment_seat_mount import PaymentMount, OPS
from fresh_h45_receipts import check_floor, check_intent, registration, settlement, need


class FreshSeat(PaymentMount):
    def attach(self, *, funded, ttl, observe_phase, **inputs):
        self.parent = check_floor(funded)
        self.funded, self.ttl, self.observe_phase = funded, ttl, observe_phase
        self.phase = "restore"
        super().attach(funded_wallet=funded["grant_account"],chain=self.parent.chain_id,
                       payment_id_lookup=None, **inputs)

    def _admission(self, item):
        head = self.parent
        txid = transaction_id(item)
        record = self.observe_phase(head.height + 1)
        need(record["parent"] == head.tip and record["txid"] == txid)
        need(set(item) == {"body","proof","signatures","approvals"} and item["approvals"] == {})
        if head.height == 3:
            need(set(record) == {"parent","txid","grant_id"})
            self.grant_id, self.sponsor_id = record["grant_id"], txid
            self.new = check_intent(self.funded,dict(body=item["body"],proof=item["proof"]),
                                    self.grant_id,self.ttl)
        else:
            need(head.height == 4 and set(record) == {"parent","txid"} and item["proof"] == {})
            expected = head.transaction("transfer",self.new,dict(to="alice",amount=7),valid_for=100)
            need(canonical(item["body"]) == canonical(expected) and expected["nonce"] == 0)
        preview_at_head(head,[item])
        self.expected = txid

    def call(self, op, *args, remaining):
        need(self.io is not None and remaining > 0 and op in OPS and len(args)==OPS[op])
        self._writable()
        prior = self.phase
        need(prior != "hold")
        self.phase = "hold"
        if op == "restore":
            need(prior == "restore" and list(args) == self.stock_restore)
            next_phase = "admit"
        elif op == "measure":
            need(prior in ("admit","pending","done"))
            next_phase = prior
        elif op == "admit":
            need(prior == "admit")
            self._admission(args[0])
            next_phase = "pending"
        elif op == "poll":
            need(prior == "pending")
            next_phase = prior
        else:
            need(op == "accept" and prior == "pending")
            seal = args[0]
            if self.parent.height == 3:
                advanced, account = registration(self.funded,seal,self.sponsor_id,self.grant_id,self.ttl)
                need(account == self.new)
                self.four = deepcopy(seal)
                next_phase = "admit"
            else:
                advanced = settlement(self.funded,self.four,self.sponsor_id,self.grant_id,
                                      self.ttl,seal,self.expected)
                next_phase = "done"
        self._writable()
        result = self.io.call(op,*args,remaining=remaining)
        if op == "accept":
            need(result["height"] == advanced.height and result["tip"] == advanced.tip
                 and result["ids"] == [self.expected])
            self.parent = advanced
        self.phase = next_phase
        return result
