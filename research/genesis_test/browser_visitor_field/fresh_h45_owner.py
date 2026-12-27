"""Private owner-side protocol. No network, unlock, shell, or key export.

Only call from measured local custody after validating the independently
pinned run decision, four readbacks, provider controls and owner channel.
Use the existing vault-bound journal and two enrolled witness callbacks.
"""
from copy import deepcopy
from hashlib import sha256
from cryptogenesis import history
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from fresh_h45_receipts import check_floor, check_intent, registration, settlement, scope, need
from fresh_h45_provider import inspect, digest, pin
from h3_payment_readback import verified_h3_renewal


class Owner:
    def __init__(self, funded, plan, decision, approved_pin, ttl, backend, clock, confirm, claim):
        self.plan = deepcopy(plan)
        self.floor = check_floor(funded)
        self.bank = scope(funded,ttl)
        self.profile = funded["profile"]
        self.policy = self.profile["policy"]
        self.funded, self.ttl = funded, ttl
        self.clock, self.confirm, self.claim = clock, confirm, claim
        self.backend = backend
        self.stop = plan["stop"]["at"]
        self.run = plan["run"]
        self.authority = approved_pin
        expected = dict(schema="community-00001-private-fresh-h45/1",run=self.run,
                        plan=inspect(self.plan)["plan_sha"],retained=digest(funded["retained"]),
                        reports=decision["reports"],channel=self.plan["owner_channel"])
        need(pin(expected["reports"]) and canonical(decision)==canonical(expected)
             and digest(expected)==approved_pin and digest(self.bank)==plan["sponsor_scope"])
        self.reports = expected["reports"]
        self.phase = "renew"
        self.window()

    def window(self):
        now = int(self.clock())
        need(self.plan["approved_from"] <= now < self.stop < now+self.policy["maximum_age_seconds"])
        need(self.confirm(self.authority,self.reports,self.run,self.stop) is True)
        need(int(self.clock()) < self.stop)

    def begin(self, phase, ref):
        self.window()
        need(self.phase == phase and pin(ref))
        self.phase = "hold"
        need(self.claim(self.run,phase,ref) is True)
        self.window()

    def renew(self, sign_fragments):
        self.begin("renew",digest(self.funded["retained"]))
        now = int(self.clock())
        need(now > self.funded["anchor"]["issued_at"])
        cp = history.assemble(sign_fragments(self.floor,now))
        self.anchor,_ = verified_h3_renewal(self.floor,self.funded["retained"],cp,
            tip_pin=self.floor.tip,retained_pin=digest(self.funded["retained"]),
            witness_policy=self.policy,witness_pin=self.profile["pin"],backend=self.backend,
            now=int(self.clock()),stop=self.stop)
        self.window()
        self.phase = "sponsor"
        return cp

    def sponsor(self, request, independently_seen_id, journal_once):
        request = deepcopy(request)
        self.begin("sponsor",independently_seen_id)
        self.grant_id = independently_seen_id
        self.account = check_intent(self.funded,request,self.grant_id,self.ttl)
        self.window()
        # Trusted local courier holds a journaled envelope, never submits here.
        signed = deepcopy(journal_once(self.bank.copy(),request))
        need(set(signed)=={"body","proof","signatures","approvals"} and signed["approvals"]=={}
             and canonical(signed["body"])==canonical(request["body"])
             and canonical(signed["proof"])==canonical(request["proof"]))
        from cryptogenesis.certified_time import preview_at_head
        preview_at_head(self.floor,[signed])
        self.sponsor_id = transaction_id(signed)
        self.window()
        self.phase = "registration"
        return signed

    def witness(self, height, seal, independently_seen_id, sign_fragments):
        need(type(height) is int and height in (4,5))
        phase = "registration" if height==4 else "payment"
        self.begin(phase,independently_seen_id)
        seal = deepcopy(seal)
        if height==4:
            need(self.sponsor_id==independently_seen_id)
            head, account = registration(self.funded,seal,self.sponsor_id,self.grant_id,self.ttl)
            need(account==self.account)
            self.four = seal
        else:
            head = settlement(self.funded,self.four,self.sponsor_id,self.grant_id,
                              self.ttl,seal,independently_seen_id)
        self.window()
        now = int(self.clock())
        fragments = sign_fragments(head,now)
        cp = history.assemble(fragments)
        anchor,keys = history.authenticate(self.policy,self.profile["pin"],cp,
            at_unix=int(self.clock()),minimum_height=height,previous=self.anchor,backend=self.backend)
        need(len(fragments)==len(cp["approvals"])==2 and anchor["height"]==height
             and anchor["state_root"]==head.state_commitment() and anchor["block_id"]==head.tip
             and anchor["issued_at"]==now and cp["statement"]["valid_until"]>self.stop)
        history._observes_history(keys,anchor)(head,seal["native_block"])
        self.window()
        self.anchor = anchor
        self.phase = "payment" if height==4 else "done"
        return dict(schema="community-00001-next-checkpoint/1",txid=independently_seen_id,
                    seal_digest=sha256(canonical(seal,max_bytes=head.round_envelope_budget)).hexdigest(),
                    checkpoint=cp,witness_fragments=fragments)
