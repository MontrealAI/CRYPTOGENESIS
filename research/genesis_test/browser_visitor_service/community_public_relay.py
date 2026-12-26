"""Public side of an authenticated, private controller pipe. No owner session."""
from threading import Lock
from types import SimpleNamespace
import re
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from community_h5_policy import check, CHAIN, pin


class VisitorRelay:
    def __init__(self, chain_id, *, verified_head, protected, exchange, admit_budget):
        check(pin(chain_id)==CHAIN)
        self.journal=SimpleNamespace(chain_id=chain_id)
        self.view=verified_head
        self._protected=protected
        self._exchange=exchange
        self._budget=admit_budget
        self._lock=Lock()

    def check_window(self):
        check(self._protected() is True)

    def _call(self, kind, wire):
        self.check_window()
        check(self._lock.acquire(blocking=False))
        try:
            check(self._budget(kind,len(wire)) is True)
            raw=self._exchange(kind,wire)
            self.check_window()
            check(type(raw) is bytes and 0<len(raw)<=512)
            reply=loads(raw)
            check(canonical(reply)==raw and set(reply)=={"id","status"}
                  and type(reply["id"]) is str and re.fullmatch("[0-9a-f]{64}",reply["id"])
                  and reply["status"] in ("Unknown","Finalized"))
            return reply
        finally:
            self._lock.release()

    def submit(self, kind, wire):
        """Return the validated controller reply from this one exchange."""
        check(type(wire) is bytes and 0<len(wire)<=131072)
        value=loads(wire)
        check(type(value) is dict and canonical(value)==wire)
        body=value["body"]
        check(body["chain_id"]==self.journal.chain_id)
        if kind=="grant":
            check(set(value)=={"body","proof"} and body["kind"]=="sponsor_account"
                  and body["actor"]=="sponsor" and 2<=body["nonce"]<102
                  and body["payload"]["amount"]==25 and body["payload"]["fee"]==14)
        else:
            check(kind=="pay" and body["kind"]=="transfer" and body["actor"].startswith("wallet-")
                  and body["payload"]["fee"]==9)
        reply=self._call(kind,wire)
        if kind=="pay":
            check(reply["id"]==transaction_id(value))
        return reply

    def _submit(self, kind, wire):
        return self.submit(kind,wire)["id"]

    def grant(self,wire):
        return self._submit("grant",wire)

    def payment(self,wire):
        return self._submit("pay",wire)

    def status(self,txid):
        check(type(txid) is str and re.fullmatch("[0-9a-f]{64}",txid))
        row=self._call("status",txid.encode("ascii"))
        check(row["id"]==txid)
        return row
