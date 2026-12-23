"""Negative and simulated sequencing tests only, no hardware, keys or launch."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from copy import deepcopy
import fresh_h45_controller as controller
from fresh_h45_provider import ACTION,GENESIS,H3,RUNTIME,SEATS,digest,inspect,verify
from fresh_h45_owner import Owner
from fresh_h45_round import FreshRound
from fresh_h45_receipts import scope
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id


def fixture(funded):
    row=lambda i:dict(host=f"{i:064x}",volume=f"{i+10:064x}",fingerprint=f"{i+20:064x}",
                      binding=f"{i+30:064x}",approval=f"{i+40:064x}")
    seats={n:row(i) for i,n in enumerate(SEATS,1)}
    gateway={"host":"e"*64,"fingerprint":"f"*64}
    p=dict(schema="community-00001-private-fresh-h45-provider-plan/1",run="a"*64,runtime=RUNTIME,
        genesis=GENESIS,floor=H3,bundle="b"*64,bootstrap="c"*64,gateway_build="d"*64,
        owner_source="1"*64,seats=seats,gateway=gateway,baseline="2"*64,
        stop=dict(control="3"*64,targets=[x["host"] for x in seats.values()]+[gateway["host"]],at=200),
        cleanup=dict(control="4"*64,at=200),approved_from=100,expires=200,action=deepcopy(ACTION))
    p.update(sponsor_scope=digest(scope(funded,1)),owner_channel="6"*64,phone_route="7"*64)
    decision=dict(schema="community-00001-private-fresh-h45/1",run=p["run"],plan=digest(p),
                  retained=digest(funded["retained"]),reports="8"*64,channel=p["owner_channel"])
    def report(phase,ch):
        running=phase in ("validators-only","gateway-ready")
        h={r["host"]:dict(volume=r["volume"],fingerprint=r["fingerprint"],
                          status="running" if running else "stopped") for r in seats.values()}
        h[gateway["host"]]=dict(volume=None,fingerprint=gateway["fingerprint"],
                               status="running" if phase=="gateway-ready" else "stopped")
        return dict(challenge=ch,plan_sha=digest(p),observed_at=120,hosts=h,
           stop=dict(p["stop"],armed=phase!="closed"),cleanup=dict(p["cleanup"],armed=phase!="closed"),
           baseline=p["baseline"],temporary_rules=phase=="gateway-ready",budget_cad_cents=0,
           free_plan=True,phase=phase,gateway_private=phase=="gateway-ready")
    return p,decision,report


def exercise(funded):
    t=TestCase()
    p,d,report=fixture(funded)
    t.assertFalse(inspect(p)["can_activate"])
    for change in (dict(grant_nonce=0),dict(grant_count=2),dict(grant_amount=101),dict(public_opening=True),
                   dict(new_genesis=True),dict(incremental_cad_cents=1),dict(original_wallet_excluded=1)):
        with t.assertRaises(ValueError):
            inspect(p|dict(action=ACTION|change))
    for phase in ("stopped","validators-only","gateway-ready","closed"):
        ch="9"*64
        obs=report(phase,ch)
        verify(p,obs,ch,phase,119,120)
        for bad in (dict(stop={}),dict(cleanup={}),dict(free_plan=False),
                    dict(budget_cad_cents=1),dict(challenge="0"*64),dict(hosts={})):
            with t.assertRaises(ValueError):
                verify(p,obs|bad,ch,phase,119,120)
    confirm,claim=Mock(return_value=True),Mock(return_value=True)
    owner=Owner(funded,p,d,digest(d),1,None,lambda:120,confirm,claim)
    signer=Mock()
    with t.assertRaises(ValueError):
        owner.witness(5,{},"0"*64,signer)
    signer.assert_not_called()
    claim.assert_not_called()
    with t.assertRaises(ValueError):
        Owner(funded,p,d,digest(d),2,None,lambda:120,confirm,claim)
    confirm.return_value=False
    with t.assertRaises(ValueError):
        owner.renew(signer)
    signer.assert_not_called()
    rounds=Mock(spec=FreshRound)
    rounds.deadline=200
    io=Mock()
    io.provider_observation.side_effect=report
    io.bound_channels.return_value=True
    io.claim.return_value=True
    io.ready.return_value=True
    io.publish_verified.return_value=True
    def invoke():
        return controller.run_once(p,d,digest(d),funded,1,None,None,rounds,io,lambda:120)
    io.renewal.side_effect=TimeoutError
    with t.assertRaises(TimeoutError):
        invoke()
    io.stop_and_reconcile.assert_called_once_with(p["run"])
    io.close_channels.assert_called_once()
    io.owner_sponsor.assert_not_called()
    io.renewal.side_effect=None
    io.renewal.return_value={}
    grant=dict(body={"fixture":1},proof={})
    signed=grant|dict(approvals={},signatures={})
    payment=dict(body={"fixture":2},proof={},approvals={},signatures={})
    io.read_grant.return_value=grant|dict(id=digest(grant))
    io.read_payment.return_value=canonical(payment)
    io.owner_sponsor.return_value=signed
    io.owner_witness.return_value=dict(checkpoint={})
    def stage(run,height,record,stop):
        return {s:digest(dict(run=run,height=height,seat=s,record=record)) for s in SEATS}
    io.stage_phase.side_effect=stage
    def observation(kind,challenge,stop):
        return dict(run=p["run"],decision=digest(d),kind=kind,challenge=challenge,at=120,
                    id=digest(grant) if kind in ("grant","registration-verified") else transaction_id(payment))
    io.owner_observation.side_effect=observation
    def advance(parent,seal,response,policy,witness_pin,previous,backend,txid):
        h=parent.height+1
        return SimpleNamespace(height=h,tip=str(h),round_envelope_budget=65536),{},dict(id=txid,persisted=list(SEATS),height=h,supply=10000)
    rounds.accept_witnessed.side_effect=advance
    rounds.offer_exact.side_effect=lambda parent,*args:(SimpleNamespace(tip=str(parent.height+1)),{})
    with patch.object(controller,"verified_h3_renewal",return_value=({},{})), \
         patch.object(controller,"check_intent",return_value="wallet-fixture"), \
         patch.object(controller.history,"authenticate",return_value=({},{})):
        result=invoke()
        t.assertEqual(result["tip"],"5")
        t.assertEqual(rounds.offer_exact.call_count,2)
        t.assertEqual(io.owner_sponsor.call_count,1)
        t.assertEqual(io.stop_and_reconcile.call_count,2)
        io.owner_observation.side_effect=lambda *args:observation(*args)|dict(id="f"*64)
        with t.assertRaises(ValueError):
            invoke()
        t.assertEqual(io.owner_sponsor.call_count,1)
        t.assertEqual(io.stop_and_reconcile.call_count,3)
    print("Fresh controller guards, owner refusals, mocked sequencing and closeout PASS")


def restart():
    from fresh_h45_claims import journal
    from tempfile import TemporaryDirectory
    from pathlib import Path
    t=TestCase()
    with TemporaryDirectory() as root:
        p=Path(root).resolve()
        for role, phases in (("owner",("sponsor","registration","payment")),
                             ("controller",("sponsor","admit-4","admit-5"))):
            for phase in phases:
                t.assertTrue(journal(p,role,"a"*64,"b"*64)("a"*64,phase,"c"*64))
                for run in ("a"*64,"d"*64):
                    with t.assertRaises(FileExistsError):
                        journal(p,role,run,"e"*64)(run,phase,"f"*64)
        claim=journal(p,"owner","a"*64,"b"*64)
        p.chmod(0o755)
        with t.assertRaises(ValueError):
            claim("a"*64,"renew","f"*64)
    print("Persistent claims, changed-run refusal and directory drift PASS")
