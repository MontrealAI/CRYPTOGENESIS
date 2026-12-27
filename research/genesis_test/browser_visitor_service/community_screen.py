"""Native pre-dispatch admission, before the one-shot Ubuntu channel."""
from copy import deepcopy
from threading import Lock
from time import monotonic
from cryptogenesis import ledger
from cryptogenesis.codec import canonical
from community_h5_policy import check, pin, validate_head
from community_owner_pipe import parse
from community_public_seat import authorize


class Screen:
    """Serialize expensive proof checks. No visitor identifiers or IP storage."""
    def __init__(self, window, clock=monotonic):
        self.window=window
        self.clock=clock
        self.lock=Lock()
        self.next_check=self.next_grant=0

    def __call__(self,head,kind,wire):
        if not self.lock.acquire(blocking=False):
            return False
        try:
            self.window.guard()
            now=self.clock()
            if now<self.next_check or (kind=="grant" and now<self.next_grant):
                return False
            self.next_check=now+0.25
            if type(wire) is not bytes or not 0<len(wire)<=131072:
                return False
            try:
                item=parse(wire)
                body=item["body"]
                if kind=="pay":
                    check(body["kind"]=="transfer")
                    authorize(head,item)
                else:
                    check(kind=="grant" and set(item)=={"body","proof"} and validate_head(head)>0)
                    check(body["kind"]=="sponsor_account" and body["actor"]=="sponsor")
                    payload=body["payload"]
                    account,policy=payload["account"],payload["policy"]
                    ttl=body["valid_until"]-head.height
                    check(type(ttl) is int and 0<ttl<=12 and account not in head.state["accounts"])
                    check(set(policy)=={"keys","threshold","version"} and
                          type(policy["threshold"]) is int and policy["threshold"]==2 and
                          type(policy["version"]) is int and policy["version"]==1 and
                          set(policy["keys"])=={"ml-dsa-65","slh-dsa-sha2-128f"} and
                          len(set(policy["keys"].values()))==2 and account=="wallet-"+pin(policy)[:40])
                    expected=head.transaction("sponsor_account","sponsor",
                        dict(account=account,policy=policy,amount=25),valid_for=ttl)
                    check(canonical(body)==canonical(expected))
                    state=deepcopy(head.state)
                    head._payment(state,"sponsor_account","sponsor",payload)
                    head._authorize(policy,item["proof"],ledger.proof_message(expected),
                                    state["retired_families"],all_keys=True)
                    self.next_grant=self.clock()+1
            except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,RecursionError):
                return False
            self.window.guard()
            return True
        finally:
            self.lock.release()
