"""Compose #318, #319, #314, and #317. Fake AWS/SSH edges; real framed OS pipes."""
from copy import deepcopy
from contextlib import contextmanager
from pathlib import Path
import contextlib,io,os,sys,tempfile,threading,time,types,unittest
from unittest.mock import Mock,patch

import pending_aws_eice as a
import pending_courier_io as c
import pending_eice_operator as o
import pending_recovery_guest as g
import pending_remote as r
import owner_pending_witness as ow
from test_pending_aws_eice import setup
from test_pending_eice_operator import boot_receipts
from pending_two_phase import H

class FakeSocketProcess:
    """Local only; streams are dedicated OS pipe pairs."""
    def __init__(self,worker):
        qr,gw=os.pipe()
        gr,qw=os.pipe()
        self.stdin=os.fdopen(qw,"wb",buffering=0)
        self.stdout=os.fdopen(qr,"rb",buffering=0)
        self.err=None
        def serve():
            try:worker(gr,gw)
            except Exception as e:self.err=e
            finally:
                os.close(gr);os.close(gw)
        self.t=threading.Thread(target=serve,daemon=True);self.t.start()
    def wait(self,timeout):
        self.t.join(timeout)
        if self.t.is_alive():raise AssertionError("guest did not close")
        return 1 if self.err is not None else 0

def run_case(base,bad=False):
    import test_pending_aws_eice
    clock=int(time.time())
    with patch.object(test_pending_aws_eice,"NOW",clock):
        plan,pconfig,cloud,kw=setup()
        kw["clock"]=lambda:clock
        states={}
        stage={}
        events=[]
        processes={}
        for n in o.SEATS:
            x=base/n;x.mkdir(mode=0o700)
            stage[n]=x
        def spawn(argv):
            n=argv[-2];assert argv[-1]==a.GUEST_ENTRY and n not in processes
            expected=plan["seats"][n]
            root=stage[n]
            initial=dict(identity=expected,run=plan["run"],runtime=plan["runtime"],stop=plan["latest_stop"],
                         frame_bytes=262144,claim_root=str(root),seat=n,provider_plan_sha=o.digest(plan))
            events.append((n,"ssh"))
            journal=dict(schema="community-00001-pending-round-preflight/1",seat=n,
                         id=plan["pending"],parent=plan["parent"],binding=expected["binding"],
                         queue="one-exact-id",journal="existing-bound-predecision",
                         commitment=expected["journal"],resubmit_authorized=False)
            class Mount:
                pin=expected["volume"]
                mode="empty"
                def diagnostic_readonly(self):
                    self.mode="ro";events.append((n,"ro"))
                def observe(self):return {"device":self.pin,"mode":self.mode}
                def open_pending(self,*,consume_barrier,recheck_ro,open_fixed_stock):
                    assert self.mode=="ro"
                    consume_barrier();recheck_ro()
                    self.mode="rw";events.append((n,"rw"))
                    return open_fixed_stock()
                def close(self):self.mode="empty";events.append((n,"unmounted"))
            class Stock:
                def call(self,op,*args):
                    assert states[n].mode=="rw"
                    events.append((n,op))
                    return {"op":op}
                def close(self):events.append((n,"stock-closed"))
            states[n]=Mount()
            def worker(ri,wo):
                def armed(bridge,scope,sp,claim,operator,cap,check):
                    r.Guest(bridge,scope,sp,claim,lambda:r.read_operator_pin(operator,sp,scope["run"]),check).serve(
                        r.Frames(ri,wo,max_frame=cap,stop=scope["stop"]))
                def wait(root,run,plan_sha,until,fd,verify):
                    return g.read_scoped_stage(root,run,plan_sha,until,ri,verify)
                def mock_witness(scope,raw):
                    assert raw==b"mock-authenticated-bare-H2"
                    return scope,H(scope),{}
                g.serve(initial,root,states[n],lambda:journal,lambda *_:Stock(),mock_witness,
                        frames_cls=lambda *_,**kw:r.Frames(ri,wo,**kw),serve_armed=armed,wait_stage=wait)
            p=FakeSocketProcess(worker);processes[n]=p
            return p
        kw["spawn"]=spawn
        adapter=a.AwsEice(plan,pconfig,"/fixture/aws",**kw)
        adapter.ssh_argv=lambda n,cmd,t:["fake-ssh",n,cmd]
        authority=dict(plan_sha=o.digest(plan),approval=dict(o.ACTION),not_before=plan["not_before"],
                       expires=plan["latest_stop"],decision="f"*64)
        def send(argv,input,**kwargs):
            assert argv[-1]==c.GUEST_STAGE
            n=argv[-2]
            cfg=dict(seat=n,run=plan["run"],provider_plan_sha=o.digest(plan),stop=plan["latest_stop"])
            out=c.accept_packet(input,cfg,stage[n])
            if out["ok"]=="scope":assert (stage[n]/"owner-scope-ready.json").exists()
            return types.SimpleNamespace(stdout=c.wire(out))
        courier=c.KnownEiceStage(adapter,send)
        def finish(p,sessions,witness,window):
            scope=dict(run=p["run"],runtime=p["runtime"],id=p["pending"],h2_tip=p["parent"],stop=clock+80,
                       devices={n:p["seats"][n]["volume"] for n in o.SEATS},
                       bindings={n:p["seats"][n]["binding"] for n in o.SEATS})
            peers={n:sessions[n].bind(scope) for n in o.SEATS}
            courier.deposit_scope(p,scope,witness,sessions,window,authority)
            report={"scope":H(scope),"seats":{n:peers[n].attest_now() for n in o.SEATS}}
            if bad:
                bad_report=deepcopy(report)
                bad_report["seats"].pop(o.SEATS[-1])
                courier.deposit_barrier(p,scope,bad_report,sessions,window,H(bad_report))
            else:
                want=H(report)
                assert courier.deposit_barrier(p,scope,report,sessions,window,want)==want
                for n in o.SEATS:peers[n].prepare(report,want)
                assert {n:peers[n].attest_now() for n in o.SEATS}==report["seats"]
                for n in o.SEATS:peers[n].attach(report["seats"][n],window)
                for n in o.SEATS:
                    for op,args in [("restore",({},{})),("poll",([],)),("accept",({},[])),("measure",())]:
                        assert peers[n].request(op,*args)=={"op":op}
                return dict(height=3,parent=p["parent"],pending=p["pending"],checkpoint_pin="c"*64,seal_pin="d"*64,
                            receipt_pins={n:f"{i:064x}" for i,n in enumerate(o.SEATS,1)})
        def run():
            return o.active(plan,b"private-approved-mock",verify_authority=lambda _:authority,
                    stage_boot_only=boot_receipts,provider=adapter,verify_provider=lambda e,q,p:e,
                    open_fenced_ro=lambda p,n,window:adapter.bootstrap_pending(n,262144),
                    renew_h2_once=lambda p,ss,w:b"mock-authenticated-bare-H2",
                    finish_exact=finish,claim_once=lambda *a:None,clock=lambda:clock)
        if bad:
            with unittest.TestCase().assertRaises(RuntimeError):run()
            assert not [x for x in events if x[1] in ("rw","restore")]
        else:
            assert run().h3["height"]==3
            assert len([x for x in events if x[1]=="rw"])==4
        assert set(processes)==set(o.SEATS) and all(not x.t.is_alive() and x.err is None for x in processes.values())
        assert cloud.state=="stopped" and not cloud.rules
        assert len([e for e in events if e[1]=="ssh"])==4
        assert len([e for e in events if e[1]=="unmounted"])==4

class Cases(unittest.TestCase):
    def test_complete_same_pipe_four_seat_barrier_and_cleanup(self):
        with tempfile.TemporaryDirectory(prefix="pending-courier-fixture-") as d:run_case(Path(d))
    def test_partial_report_does_not_transition_any_seat_and_stops(self):
        with tempfile.TemporaryDirectory(prefix="pending-courier-fixture-") as d:run_case(Path(d),True)
    def test_preview_is_local_and_never_claims_native_VERIFIED(self):
        plan,*_=setup()
        with tempfile.TemporaryDirectory(prefix="pending-courier-fixture-") as d:
            p=Path(d)/"plan.json";p.write_bytes(c.wire(plan));p.chmod(0o600)
            out=io.StringIO()
            with patch.object(sys,"argv",["pending_courier_io.py","preview",str(p)]),contextlib.redirect_stdout(out):
                c.cli()
            value=g.decode(out.getvalue().encode())
            self.assertFalse(value["writes"]);self.assertFalse(value["network"]);self.assertFalse(value["can_activate"])
            self.assertEqual(len(list(Path(d).iterdir())),1)
    def test_owner_only_replays_exact_id_and_witnesses_without_grant(self):
        plan,*_=setup();prior=types.SimpleNamespace(height=2,tip=plan["parent"],chain_id="TEST",round_envelope_budget=65536)
        after=types.SimpleNamespace(height=3,tip="9"*64,chain_id="TEST",state={"accounts":{"test":{"balance":10000}}})
        env={"body":{"kind":"sponsor_account","actor":"sponsor"}}
        seal={"native_block":{"body":{"transactions":[env]},"certificate":{"a":0,"b":0,"c":0}}}
        canonical=lambda doc,**kw:r._canonical(doc)
        auth=dict(plan_sha=o.digest(plan),approval=dict(o.ACTION),not_before=plan["not_before"],expires=plan["latest_stop"],
                  decision="f"*64)
        for changed in (False,True):
            with tempfile.TemporaryDirectory(prefix="pending-owner-witness-fixture-") as d:
                p=Path(d)
                raw,req,_=c.make_h3_request(plan,seal,prior,canonical,lambda _:plan["pending"],lambda *_:after)
                if changed:
                    req["txid"]="0"*64
                    req["request_id"]=c.h(canonical({k:v for k,v in req.items() if k!="request_id"}))
                c.publish(p,"seal-3.json",raw)
                c.publish(p,"witness-3-request.json",canonical(req)+b"\n")
                local=Mock()
                local.root=p;local.head=prior;local.s={"run_id":plan["run"],"stop":plan["latest_stop"]}
                local.keys={x:None for x in ow.WITNESSES};local.tip={2:prior.tip}
                local.a=dict(canonical=canonical,transaction_id=lambda _:plan["pending"],verify_certified=lambda *_:after)
                if changed:
                    with self.assertRaises(RuntimeError):ow.witness_pending_exact(local,plan,auth)
                    self.assertEqual(local.witness.call_count,1)
                else:
                    ow.witness_pending_exact(local,plan,auth)
                    self.assertEqual(local.witness.call_args_list,[unittest.mock.call(),unittest.mock.call(plan["pending"],req["request_id"])])
                    self.assertEqual(local.head.tip,after.tip)
                    self.assertEqual(len(list(p.glob("pending-field-*.json"))),1)
                local.grant.assert_not_called();local.bind.assert_not_called();local.advance.assert_not_called()

    def test_atomic_no_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="pending-courier-fixture-") as d:
            p=Path(d)
            c.publish(p,"authority.json",b"first")
            with self.assertRaises(FileExistsError):c.publish(p,"authority.json",b"second")
            self.assertEqual((p/"authority.json").read_bytes(),b"first")
            self.assertEqual([q.name for q in p.iterdir()],["authority.json"])
if __name__=="__main__":unittest.main()
