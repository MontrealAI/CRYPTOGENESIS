"""Single private field session following four separately authenticated H3 reports.
The operator supplies the external cloud, custody and physical Safari interfaces.
No credential transport, implicit approval, or retry. Never reuse a run directory.
"""
from copy import deepcopy
from secrets import token_hex
from cryptogenesis.codec import canonical,loads
from cryptogenesis.submission import transaction_id
from fresh_h45_binding import bind_active
from fresh_h45_claims import journal
from fresh_h45_controller import run_once
from fresh_h45_exchange import RemoteOwner
from fresh_h45_handoff import OrderedBridge
from fresh_h45_history import publish
from fresh_h45_provider import digest,verify,SEATS
from fresh_h45_receipts import need,scope
from fresh_h45_rebind import transition,advance_remote
from fresh_h45_round import FreshRound
from fresh_h45_streams import PrivateCohort


# The installed gateway close timer fires ten seconds before provider STOP.
# The observed interval between consecutive seat probes was 19 seconds.
# This is a rejection floor, never a promise that human checks will fit.
def require_room(stop, clock, phase):
    sweeps = {"renew":3, "cutover":3, "connect":3, "sponsor":2, "admit-4":2, "admit-5":1}
    if not clock() + 19 * len(SEATS) * sweeps[phase] < stop - 10:
        raise TimeoutError("H45 insufficient window before " + phase)


def reviewed_cutover(stop,clock,inputs,new,decision,approval,window,edge,prior_pin):
    require_room(stop,clock,"cutover")
    # The independent reviewer can block on operator input. Complete the
    # review while the guest is still locked, then measure remaining time
    # again before requesting confirmation on the owner terminal.
    prepared=inputs(new,decision,approval)
    window()
    require_room(stop,clock,"cutover")
    print("MAC VERIFIED REBUILT DECISION",approval,flush=True)
    edge.arm(new,prior_pin,approval)
    window()
    require_room(stop,clock,"connect")
    return prepared


class PrivateIO:
    def __init__(self,provider,edge,owner,cohort,claim,renewed,publish_height,observe,clock):
        self.provider,self.edge,self.owner,self.cohort=provider,edge,owner,cohort
        self.claim,self.renewed,self.publish_height=claim,renewed,publish_height
        self.owner_observation,self.clock=observe,clock
        self.stage_phase=cohort.stage_phase
        self.provider_observation=provider.observe
        self.bound_channels=provider.bound_channels
        self.stop_and_reconcile=provider.stop_and_reconcile
        self.next=4
        self.payment=None
        self.ready=edge.open_once

    def renewal(self,run,stop):
        need(self.renewed is not None and run==self.owner.run and stop==self.owner.stop)
        renewed,self.renewed=self.renewed,None
        return renewed

    def read_grant(self,stop):
        need(self.next==4 and not hasattr(self,"grant_id"))
        raw=self.edge.read_once("grant-request.json",stop)
        grant=loads(raw,max_bytes=131072)
        need(raw in (canonical(grant),canonical(grant)+b"\n")
             and set(grant)=={"body","proof","id"}
             and digest(dict(body=grant["body"],proof=grant["proof"]))==grant["id"])
        self.grant_raw=raw
        self.grant_id=grant["id"]
        return grant

    def owner_sponsor(self,request,grant_id,stop):
        need(grant_id==self.grant_id and self.next==4)
        signed=self.owner.owner_sponsor(request,grant_id,stop)
        self.registration=transaction_id(signed)
        return signed

    def read_payment(self,stop):
        need(self.next==5 and self.payment is None)
        raw=self.edge.read_once("payment.wire.json",stop)
        payment=loads(raw,max_bytes=131072)
        need(raw==canonical(payment))
        self.payment=transaction_id(payment)
        return raw

    def owner_witness(self,height,seal,txid,stop):
        need(height==self.next and txid==(self.registration if height==4 else self.payment))
        return self.owner.owner_witness(height,seal,txid,stop)

    def publish_verified(self,height,seal,response,receipt,stop):
        need(height==self.next and self.clock()<stop==self.owner.stop
             and receipt["id"]==response["txid"]==(self.registration if height==4 else self.payment)
             and receipt["persisted"]==list(SEATS) and receipt["supply"]==10000)
        self.next=None
        info=self.publish_height(height,self.grant_id,self.registration,self.payment,seal,response["checkpoint"])
        need(info["height"]==height and self.clock()<stop)
        ident=self.grant_id if height==4 else self.payment
        need(self.edge.promote(info,ident,receipt,stop) is True)
        self.next=height+1
        return True

    def close_channels(self):
        try:
            self.edge.close()
        finally:
            try:
                self.cohort.close()
            finally:
                self.owner.exchange.__self__.stream.close()


def commission(*,prior,prior_pin,rows,prior_raw,plan,funded,ttl,backend,roster,stream,
               operator,edge,observe,inputs,archive,claims,output,clock,reservation=None,preview=None):
    """Caller must guarantee an outer STOP even if credential or config loading fails."""
    run=plan["run"]
    stop=plan["stop"]["at"]
    cohort=None
    attempted=False
    def finish(actual):
        nonlocal attempted
        need(actual==run and not attempted)
        attempted=True
        return operator.stop_and_reconcile(run)
    try:
        bind_active(plan,prior,prior_pin,rows,int(clock()))
        need(prior["retained"]==digest(funded["retained"]) and
             plan["sponsor_scope"]==digest(scope(funded,ttl)))
        def window():
            start=int(clock())
            challenge=token_hex(32)
            obs=operator.observe("gateway-ready",challenge)
            verify(operator.plan,obs,challenge,"gateway-ready",start,int(clock()))
            need(operator.bound_channels(run,plan["phone_route"],plan["owner_channel"],
                operator.authority,prior["reports"]) is True)
        need(operator.plan==plan and operator.authority==prior_pin)
        from fresh_h45_locked_exchange import controller,pack
        # Verify fresh provider state before transmitting the packet. The
        # authenticated channel check occurs after the locked comparison.
        start=int(clock())
        challenge=token_hex(32)
        verify(plan,operator.observe("gateway-ready",challenge),challenge,
               "gateway-ready",start,int(clock()))
        packet,packet_pin=pack(plan,prior,rows,prior_raw,edge.initial_assets(),funded.get('prior_checkpoint'))
        need(operator.locked_pin==packet_pin)
        require_room(stop,clock,"renew")
        operator.locked_receipt=controller(stream,packet,packet_pin)
        window()
        bridge=OrderedBridge(stream,run,prior_pin,stop)
        owner=RemoteOwner(run,prior_pin,stop,bridge.exchange,clock)
        require_room(stop,clock,"renew")
        claim=journal(claims,"controller",run,prior_pin)
        need(claim(run,"run",prior_pin) is True)
        renewed=owner.renewal(run,stop)
        seals,checkpoints=[],[]
        def snapshot(height,grant=None,sponsor=None,payment=None,seal=None,checkpoint=None):
            need(height==3+len(seals)+(seal is not None))
            if seal is not None:
                seals.append(deepcopy(seal))
                checkpoints.append(deepcopy(checkpoint))
            return publish(funded,renewed=renewed,new_seals=seals,checkpoints=checkpoints,
                           out=output/("proof-"+str(height)),stop=stop,retained_pin=prior["retained"],
                           ttl=ttl,grant_id=grant,sponsor_id=sponsor,payment_id=payment,clock=clock,**archive)
        window()
        current=snapshot(3)
        rebuilt,independent=edge.prepare_closed(current,stop)
        proposal=transition(funded,plan,prior,prior_pin,rows,prior_raw,renewed,backend,
                            rebuilt,independent,int(clock()))
        new,decision=proposal
        review=getattr(operator,'review_renewal',None)
        if review is not None:
            review(prior,rows,renewed,rebuilt)
        approval=operator.confirm_rebuild(proposal,prior_pin,renewed,current)
        need(operator.plan==new and operator.authority==approval)
        advance_remote(owner,bridge,plan,prior,proposal,approval,rows,int(clock()))
        window()
        from fresh_h45_cutover import Gate
        if reservation is not None:
            need(claims==reservation.root and ttl==1)
            edge.reserved_raw=reservation.original()
        edge=Gate(stream,edge)
        prepared=reviewed_cutover(stop,clock,inputs,new,decision,approval,window,edge,prior_pin)
        cohort=PrivateCohort(new,decision,approval,rows,window)
        cohort.connect(claims,prepared,renewed)
        reports={s:v["report"] for s,v in rows.items()}
        first=reports[SEATS[0]]
        rounds=FreshRound(output/"round",cohort.channels,{s:r["identity"] for s,r in reports.items()},
                          first["profile"],first["package_sha256"],stop,clock=clock)
        final_claim=journal(claims,"controller",run,approval)
        consumed=False
        def latch(actual,phase,ref):
            nonlocal consumed
            if phase=="run":
                need(not consumed and actual==run and ref==approval)
                consumed=True
                return True
            need(consumed)
            require_room(stop,clock,phase)
            if phase=='sponsor' and reservation is not None:
                need(actual==run)
                return reservation.reserve_once(run,prior_pin,preview,approval,ref,io.grant_raw)
            return final_claim(actual,phase,ref)
        io=PrivateIO(operator,edge,owner,cohort,latch,renewed,snapshot,observe,clock)
        io.stop_and_reconcile=finish
        return run_once(new,decision,approval,funded,ttl,backend,roster,rounds,io,clock)
    finally:
        try:
            if cohort is None or not cohort.closed:
                try:
                    edge.close()
                finally:
                    try:
                        if cohort is not None:cohort.close()
                    finally:
                        stream.close()
        finally:
            # Failure before run_once still needs immediate closeout. Once
            # run_once has taken responsibility, do not repeat an ambiguous STOP.
            try:
                if not attempted:
                    finish(run)
            finally:
                operator.ensure_closed(run)
