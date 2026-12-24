"""Serialize the H5+ owner, stock quorum, independent persistence and publisher."""
from threading import Lock
from cryptogenesis import history
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from community_h5_policy import check, validate_head
from community_owner_pipe import parse, encode


class Coordinator:
    def __init__(self, *, owner, cohort, head, profile, backend, publish, phase, lookup):
        from community_screen import Screen
        self.screen=Screen(owner.window)
        validate_head(head)
        check(cohort.head is head and cohort.state=="observed" and owner.window is cohort.window
              and cohort.profile==profile and cohort.backend is backend)
        self.cohort=cohort
        self.owner,self.rounds,self.head = owner,cohort.rounds,head
        self.profile,self.backend = profile,backend
        self.publish,self.phase,self.lookup = publish,phase,lookup
        self.lock = Lock()
        self.state = "locked"

    @classmethod
    def first_window(cls, *, stream, archive, cohort, retained, **kwargs):
        from community_bootstrap import send_floor
        from community_owner_pipe import Client
        check(cohort.state=="observed" and cohort.head.height==5)
        validate_head(cohort.head)
        window=cohort.window
        send_floor(stream,window,archive)
        from community_persistence import receipt
        from community_owner_pipe import encode
        rows={s:cohort.rounds.measure(s,cohort.head,r) for s,r in cohort.reports.items()}
        stream.write(encode(receipt(window,cohort.head,retained,rows)))
        return cls(owner=Client(stream,window),cohort=cohort,head=cohort.head,
                   profile=cohort.profile,backend=cohort.backend,**kwargs)

    def _publish(self,head,cp,seal,receipt):
        self.owner.window.guard()
        check(self.publish(head,cp,seal,receipt) is True)
        from community_persistence import receipt as report, summaries
        evidence=report(self.owner.window,head,cp,summaries(self.rounds,head))
        check(self.owner.ask("confirm",dict(checkpoint=cp,proof=evidence))==dict(height=head.height,tip=head.tip))
        self.head=head
        self.state="ready"

    def restore(self,roster,retained,floor_tip):
        with self.lock:
            check(self.state=="locked")
            self.state="hold"
            result=self.owner.ask("renew",{})
            cp=result["checkpoint"]
            check(history.assemble(result["witness_fragments"])==cp)
            self.anchor,self.keys=self.cohort.activate(roster,retained,cp,floor_tip)
            self._publish(self.head,cp,None,None)

    def transact(self,kind,wire):
        check(kind in ("grant","pay") and type(wire) is bytes and 0<len(wire)<=131072)
        request=parse(wire)
        check(request["body"]["kind"]==("sponsor_account" if kind=="grant" else "transfer"))
        check(self.lock.acquire(blocking=False))
        try:
            self.owner.window.guard()
            check(self.state=="ready")
            # Trusted validator of visitor proof, freshness and abuse budget.
            # No owner request or state change on preflight refusal.
            check(self.screen(self.head,kind,wire) is True)
            self.owner.window.guard()
            self.state="hold"
            answer=self.owner.ask("admit",request)
            txid,item=answer["id"],answer["item"]
            if item is None:
                status=self.lookup(txid)
                check(status["id"]==txid)
                self.state="ready"
                return status
            check(transaction_id(item)==txid)
            if kind=="grant":
                check(wire==encode(dict(body=item["body"],proof=item["proof"])))
            else:
                check(canonical(item)==wire)
            head=self.head
            check(self.phase(head.height+1,head.tip,txid) is True)
            proposed,seal=self.rounds.offer_exact(head,canonical(item),txid,self.keys)
            signed=self.owner.ask("witness",seal)
            advanced,anchor,receipt=self.rounds.accept_witnessed(head,seal,signed,
                self.profile["policy"],self.profile["pin"],self.anchor,self.backend,txid)
            check(proposed.tip==advanced.tip and receipt["id"]==txid and
                  len(set(receipt["persisted"]))==4 and receipt["supply"]==10000)
            cp=signed["checkpoint"]
            self.anchor,self.keys=history.authenticate(self.profile["policy"],self.profile["pin"],cp,
                at_unix=self.owner.window.guard(),minimum_height=advanced.height,
                previous=self.anchor,backend=self.backend)
            check(self.anchor==anchor)
            self._publish(advanced,cp,seal,receipt)
            return dict(id=txid,status="Finalized")
        finally:
            self.lock.release()
