"""Exact between-Start failure phase and actual local broker boot frame smoke."""
from contextlib import contextmanager
import copy,json,os,socket,tempfile,threading,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from test_pending_config_assembly import fixture,authority
import pending_config_assembly as asm
import trusted_sole_operator as sole
import pending_eice_operator as op
import cloudshell_host_bridge as bridge

class Case(unittest.TestCase):
    def test_failures_located_and_stop_independent(self):
        plan=asm.assemble(fixture("/private/out"))["plan"]
        approval=authority(fixture("/private/out"))
        for bad in ("start","started-readback","boot"):
            with self.subTest(bad=bad),tempfile.TemporaryDirectory() as d:
                observe=sole.run_trace(d,plan)
                def start(q):
                    if bad=="start":raise RuntimeError("sensitive SPIFFE private text")
                def read(provider,v,p,phase,clock):
                    if bad=="started-readback" and phase=="started":
                        raise RuntimeError("never export AWS args")
                    return {}
                def stage(*_):
                    if bad=="boot":raise RuntimeError("never export raw SSH stderr")
                    raise AssertionError("must not stage before verified started readback")
                stop=Mock()
                owner=Mock()
                opn=Mock()
                f=SimpleNamespace(start_existing_exact=start,stop_existing_exact_and_cleanup=stop)
                with patch.object(op,"_read",side_effect=read),self.assertRaises(RuntimeError):
                    op.active(plan,approval,verify_authority=json.loads,provider=f,verify_provider=None,
                              open_fenced_ro=opn,renew_h2_once=owner,finish_exact=Mock(),claim_once=Mock(),
                              stage_boot_only=stage,clock=lambda:1950,progress=observe)
                rows=[json.loads(p.read_bytes()) for p in sorted(Path(d).glob("pending-diag-*.json"))]
                phases=[j["phase"] for j in rows]
                self.assertIn("hold-"+bad,phases)
                self.assertEqual(phases[-4:],["stop-enter","stop-call-return","closed-readback-enter","closed-dual-readback-pass"])
                self.assertNotIn("boot-cohort-enter",phases if bad!="boot" else [])
                for row in rows:
                    self.assertEqual(set(row),{"run","plan_sha","context","phase","seat","sequence"})
                    self.assertEqual(row["run"],plan["run"]);self.assertEqual(row["plan_sha"],asm.digest(plan))
                stop.assert_called_once();owner.assert_not_called();opn.assert_not_called()

    def test_same_socket_boot_protocol_and_per_seat_trace(self):
        q=fixture("/private/out");proof=authority(q)
        blobs=asm.assemble(q,proof,asm.sha(proof))
        cfg=asm.decode(blobs["host_broker.json"])
        plan=asm.decode(blobs["plan.json"]);plan["latest_stop"]=int(time.time())+25
        scope=SimpleNamespace(c=cfg)
        phases=[];seen=[]
        proofrow=lambda n:dict(mode="root-only-staged",seat=n,stock_inventory=1448,
                              original_mutation=False,AWS=False,activation=False)
        with tempfile.TemporaryDirectory(prefix="bootwire-") as d:
            local=str(Path(d)/"control.sock")
            orig_connect=socket.socket.connect
            def connect(sock,addr):
                self.assertEqual(addr,"/run/sole-aws-broker/control.sock")
                return orig_connect(sock,local)
            def transport(s,n,claims,env):
                self.assertIs(s,scope);seen.append(n)
                return bridge.canonical(proofrow(n))+b"\n"
            with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as listen:
                listen.bind(local);listen.listen(4);listen.settimeout(4)
                def serve():
                    for _ in range(4):
                        conn,_=listen.accept()
                        bridge.serve_connection(conn,scope,Path(d))
                with patch.object(bridge,"boot_on_fixed_seat",side_effect=transport),patch.object(socket.socket,"connect",connect):
                    thread=threading.Thread(target=serve,daemon=True);thread.start()
                    actual=sole.boot_only(plan,lambda:None,lambda phase,seat:phases.append((phase,seat)))
                    thread.join(5)
                    self.assertFalse(thread.is_alive())
            self.assertEqual(actual,{n:proofrow(n) for n in op.SEATS})
            self.assertEqual(seen,list(op.SEATS))
            self.assertEqual(phases,[ (phase,n) for n in op.SEATS for phase in
               ("boot-connect-enter","boot-connect-pass","boot-packet-sent","boot-ack-pass","boot-receipt-read") ])

    def test_start_pending_state_is_polled_but_never_storage_acceptance(self):
        import sys,types
        if "pending_remote" not in sys.modules:
            stub=types.ModuleType("pending_remote");stub.Frames=object;stub.RemoteSeat=object
            sys.modules["pending_remote"]=stub
        from test_pending_aws_eice import setup
        from pending_aws_eice import AwsEice
        for mode in ("normal","wrong-pending-map","wrong-running-attachment"):
            with self.subTest(mode=mode):
                plan,cfg,f,kw=setup()
                calls=[]
                def fake(argv,timeout):
                    verb=argv[argv.index("--cli-read-timeout")+3]
                    calls.append((verb,f.state))
                    value=f.aws(argv,timeout)
                    if verb=="start-instances":f.state="pending"
                    if verb=="describe-instances" and f.state=="pending" and mode=="wrong-pending-map":
                        value["Reservations"][0]["Instances"][0]["BlockDeviceMappings"][0]["Ebs"]["VolumeId"]="vol-00000099"
                    if verb=="describe-volumes":
                        if f.state=="pending":
                            value["Volumes"][0]["Attachments"][0]["State"]="attaching"
                        if f.state=="running" and mode=="wrong-running-attachment":
                            value["Volumes"][0]["Attachments"][0]["State"]="attaching"
                    return value
                kw["argv_json"]=fake
                kw["sleep"]=lambda _:setattr(f,"state","running")
                vendor=AwsEice(plan,cfg,Path("/fixture/aws"),**kw)
                events=[];vendor.progress=lambda x:events.append(x)
                vendor.read_only(plan,"b"*64)
                ev=len(events)
                if mode=="normal":
                    vendor.start_existing_exact(plan)
                    self.assertIn("running-storage-acceptance-pass",events[ev:])
                    self.assertIn(("describe-volumes","running"),calls)
                else:
                    with self.assertRaises(RuntimeError):vendor.start_existing_exact(plan)
                    self.assertNotIn("running-storage-acceptance-pass",events[ev:])
                self.assertIn(("describe-instances","pending"),calls)
                self.assertNotIn(("describe-volumes","pending"),calls)
                self.assertEqual(sum(v=="start-instances" for v,_ in calls),1)

    def test_stop_transition_requires_late_exact_storage(self):
        import sys,types
        if "pending_remote" not in sys.modules:
            stub=types.ModuleType("pending_remote");stub.Frames=object;stub.RemoteSeat=object
            sys.modules["pending_remote"]=stub
        from test_pending_aws_eice import setup
        from pending_aws_eice import AwsEice
        for changed in (False,True):
            plan,cfg,f,kw=setup()
            calls=[]
            def fake(argv,timeout):
                verb=argv[argv.index("--cli-read-timeout")+3]
                calls.append((verb,f.state))
                value=f.aws(argv,timeout)
                if verb=="stop-instances":f.state="stopping"
                if verb=="describe-volumes" and f.state=="stopped" and changed:
                    value["Volumes"][0]["Attachments"][0]["State"]="detached"
                return value
            kw["argv_json"]=fake
            kw["sleep"]=lambda _:setattr(f,"state","stopped")
            vendor=AwsEice(plan,cfg,Path("/fixture/aws"),**kw)
            vendor._mutations_started=True
            f.state="running"
            if changed:
                with self.assertRaises(RuntimeError):vendor.stop_existing_exact_and_cleanup(plan)
            else:vendor.stop_existing_exact_and_cleanup(plan)
            self.assertIn(("describe-instances","stopping"),calls)
            self.assertNotIn(("describe-volumes","stopping"),calls)
            self.assertIn(("describe-volumes","stopped"),calls)
            self.assertEqual(sum(v=="stop-instances" for v,_ in calls),1)

    def test_diagnostics_no_throw_and_no_raw(self):
        p=asm.assemble(fixture("/private/out"))["plan"]
        with tempfile.TemporaryDirectory() as d:
            note=sole.run_trace(d,p)
            note("provider-start-enter","raw-arn-not-a-seat")
            note("arbitrary error text")
            self.assertFalse(list(Path(d).iterdir()))
            note("provider-start-enter")
            v=list(Path(d).iterdir())
            self.assertEqual(len(v),1)
            before=v[0].read_bytes()
            sole.run_trace(d,p)("start-api-enter") # same sequence, never clobber
            self.assertEqual(v[0].read_bytes(),before)
        note("stop-enter") # vanished diagnostic path cannot break STOP

if __name__=="__main__":unittest.main(verbosity=2)
