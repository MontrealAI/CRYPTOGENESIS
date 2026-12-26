"""Public Community 00001 seat, used only with a reconciled authenticated H5+ view."""
from hashlib import sha256
from cryptogenesis import history
from cryptogenesis.certified_time import preview_at_head
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from qualification.unified_network import verify_certified
from guarded_h2_round import SEATS, RUNTIME
from payment_seat_mount import PaymentMount, OPS
from community_h5_policy import check, pin, validate_head, TIP, WITNESS


def authorize(head, item):
    remaining = validate_head(head)
    check(set(item)=={"body","proof","signatures","approvals"} and item["approvals"]=={})
    body = item["body"]
    p = body["payload"]
    ttl = body["valid_until"]-head.height
    check(body["chain_id"]==head.chain_id and type(ttl) is int and ttl>0)
    if body["kind"]=="sponsor_account":
        check(remaining>0 and body["actor"]=="sponsor" and ttl<=12)
        policy = p["policy"]
        check(p["account"]=="wallet-"+pin(policy)[:40] and p["account"] not in head.state["accounts"])
        check(set(policy)=={"threshold","version","keys"} and policy["threshold"]==2 and
              policy["version"]==1 and set(policy["keys"])=={"ml-dsa-65","slh-dsa-sha2-128f"})
        expected = head.transaction("sponsor_account","sponsor",
            dict(account=p["account"],policy=policy,amount=25),valid_for=ttl)
    else:
        check(body["kind"]=="transfer" and body["actor"].startswith("wallet-") and
              item["proof"]=={} and p["fee"]==9 and ttl<=100)
        expected = head.transaction("transfer",body["actor"],dict(to=p["to"],amount=p["amount"]),valid_for=ttl)
    check(canonical(expected)==canonical(body))
    preview_at_head(head,[item])
    return transaction_id(item)


def verify_floor(head, retained, renewed, profile, backend, now, stop):
    validate_head(head)
    policy = profile["policy"]
    check(pin(profile["pin"])==WITNESS and now<stop and policy["witness_threshold"]==2
          and len(policy["witnesses"])==3)
    history.require_dual_family_witnesses(policy)
    previous = None
    for cp,at in ((retained,retained["statement"]["issued_at"]),(renewed,now)):
        check(len(cp["approvals"])==2)
        row,keys = history.authenticate(policy,profile["pin"],cp,at_unix=at,backend=backend,
                                      minimum_height=head.height,previous=previous)
        check(row["height"]==head.height and row["block_id"]==head.tip
              and row["state_root"]==head.state_commitment())
        if previous is not None:
            check(row["issued_at"]>previous["issued_at"] and cp["statement"]["valid_until"]>stop)
        previous = row
    return row,keys


class PublicSeat(PaymentMount):
    def inspect_parent(self,parent):
        check(not self.attempted and self.io is None)
        validate_head(parent)
        self.parent=parent
        return self.observe()

    def preflight(self, remaining):
        check(self.io is not None and remaining>0 and self.phase=="restore")
        self._writable()
        check(not self.checked)
        self.checked=True
        # MountSession.observe rechecks the exclusive lease and physical
        # device. The stock subprocess accepts restore first, never preflight.
        self.mount.lease()
        self._writable()
        return dict(self.report,local_fence_verified=True)

    def observe(self):
        self.verify_window()
        check(self.mount.observe()=={"device":self.device,"mode":"ro"})
        row = loads(canonical(self.attest()))
        check(row["seat"]==self.seat and row["runtime"]==RUNTIME
              and row["height"]==self.parent.height and row["tip"]==self.parent.tip
              and row["state"]==self.parent.state_commitment() and row["authority"] is False
              and row["pending"]==[] and row["active_round"] is False
              and row["mount_read_only"] is True and row["runtime_inventory_verified"] is True
              and row["approval_sha256"]==self.approval and row["binding"]==self.binding
              and self.mount.observe()=={"device":self.device,"mode":"ro"})
        return row

    def attach(self, *, parent, floor_tip, read_phase, **inputs):
        check(not self.attempted and pin(floor_tip)==TIP)
        validate_head(parent)
        self.parent,self.phase,self.read_phase = parent,"restore",read_phase
        self.checked=False
        self.report=loads(canonical(inputs["report"]))
        super().attach(funded_wallet=None,chain=parent.chain_id,payment_id_lookup=None,**inputs)

    def call(self, op, *args, remaining):
        check(self.io is not None and remaining>0 and op in OPS and len(args)==OPS[op])
        self._writable()
        prior,self.phase = self.phase,"hold"
        if op=="restore":
            check(self.checked and prior=="restore" and list(args)==self.stock_restore)
            after = "admit"
        elif op=="measure":
            check(prior in ("admit","pending"))
            after = prior
        elif op=="admit":
            check(prior=="admit")
            self.expected = authorize(self.parent,args[0])
            check(self.read_phase(self.parent.height+1)==dict(parent=self.parent.tip,txid=self.expected))
            after = "pending"
        elif op=="poll":
            check(prior=="pending")
            after = prior
        else:
            check(op=="accept" and prior=="pending")
            seal,fragments = args
            block = seal["native_block"]
            item, = block["body"]["transactions"]
            check(transaction_id(item)==self.expected and len(block["certificate"])==3
                  and set(block["certificate"])<=set(SEATS))
            advanced = verify_certified(self.parent,seal)
            validate_head(advanced)
            check(advanced.height==self.parent.height+1 and block["body"]["parent_hash"]==self.parent.tip)
            cp = history.assemble(fragments)
            check(len(cp["approvals"])==2 and cp["statement"]["block_id"]==advanced.tip
                  and cp["statement"]["state_root"]==advanced.state_commitment())
            after = "admit"
        self._writable()
        result = self.io.call(op,*args,remaining=remaining)
        if op=="accept":
            check(result["height"]==advanced.height and result["tip"]==advanced.tip
                  and result["ids"]==[self.expected] and result["checkpoint"]==cp)
            self.parent = advanced
        self.phase = after
        return result
