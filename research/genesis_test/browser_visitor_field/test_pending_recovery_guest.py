"""Sanitized guest bootstrap tests with fake mounts and owner stage."""
import json,time,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import pending_recovery_guest as g

def pins(n):return f"{n:064x}"
def inputs():
    now=int(time.time());n="seat-a"
    identity=dict(host=pins(1),volume=pins(2),host_fingerprint=pins(3),binding=pins(4),journal=pins(5))
    initial=dict(seat=n,identity=identity,runtime=pins(6),run=pins(7),stop=now+60,
                 provider_plan_sha=pins(8),frame_bytes=65536,claim_root="/private/mock-claims")
    scope=dict(stop=now+40,run=initial["run"],id=pins(9),h2_tip=pins(10),runtime=initial["runtime"],
               devices={n:identity["volume"]},bindings={n:identity["binding"]})
    report=dict(seat=n,binding=identity["binding"],commitment=identity["journal"],
                queue="one-exact-id",journal="existing-bound-predecision",resubmit_authorized=False,
                id=pins(9),parent=pins(10))
    return initial,scope,report

class Guest(unittest.TestCase):
    def test_RO_response_then_same_bootstrap_transfers_to_armed_runner(self):
        i,s,r=inputs();mount,attest,opener,auth,frames,armed=(Mock() for _ in range(6))
        mount.observe.return_value={"device":i["identity"]["volume"],"mode":"ro"}
        attest.return_value=r
        auth.return_value=(s,pins(11),{"checkpoint":"mock-only"})
        def stage(path,run,plan,stop,stdin,valid):
            self.assertEqual((run,plan,stop,stdin),(i["run"],i["provider_plan_sha"],i["stop"],0))
            frames.return_value.send.assert_called_once_with({"event":"fenced-original-ro","seat":i["seat"],
                                              "run":i["run"],"identity":i["identity"]})
            opener.assert_not_called()
            return valid(s,b"fresh-witness-generated-in-test")
        g.serve(i,Path("/private/mock-op"),mount,attest,opener,auth,frames_cls=frames,
                serve_armed=armed,wait_stage=stage)
        frames.assert_called_once_with(0,1,max_frame=i["frame_bytes"],stop=i["stop"])
        bridge,sc,sp,*_=armed.call_args.args
        self.assertIs(bridge.mount,mount)
        self.assertEqual((sc,sp),(s,pins(11)))
        opener.assert_not_called()
    def test_journal_change_refuses_without_emitting_RO_ready(self):
        i,s,r=inputs();r["commitment"]=pins(200)
        m,frame,driver,op=Mock(),Mock(),Mock(),Mock()
        m.observe.return_value={"device":i["identity"]["volume"],"mode":"ro"}
        with self.assertRaises(RuntimeError):
            g.serve(i,Path("/private/mock"),m,lambda:r,op,Mock(),frames_cls=frame,serve_armed=driver)
        frame.assert_not_called();driver.assert_not_called();op.assert_not_called();m.close.assert_called_once()
    def test_stale_or_foreign_scope_refuses_before_armed(self):
        for key,val in [("stop",1),("run",pins(52)),("h2_tip",pins(53))]:
            i,s,r=inputs();s[key]=val
            m,driver,op,verify=Mock(),Mock(),Mock(),Mock()
            m.observe.return_value={"device":i["identity"]["volume"],"mode":"ro"}
            with self.assertRaises(RuntimeError):
                g.serve(i,Path("/private/mock"),m,lambda:r,op,verify,frames_cls=Mock(),
                        serve_armed=driver,wait_stage=lambda *a:a[-1](s,b"fake"))
            verify.assert_not_called();driver.assert_not_called();op.assert_not_called();m.close.assert_called_once()
    def test_early_stdin_refused_until_independently_staged_marker(self):
        i,s,r=inputs();f=Mock()
        with patch.object(g,"private",side_effect=lambda x:x),patch("os.path.lexists",return_value=False),\
             patch("select.select",return_value=([0],[],[])):
            with self.assertRaises(RuntimeError):
                g.read_scoped_stage(Path("/private/mock"),i["run"],i["provider_plan_sha"],i["stop"],0,f)
        f.assert_not_called()
    def test_separate_external_authority_and_owner_hashes_are_mandatory(self):
        i,s,r=inputs();stage=Path("/private/mock")
        b=lambda x:json.dumps(x,sort_keys=True).encode()
        authority={"plan_sha":i["provider_plan_sha"],"run":i["run"],"not_before":i["stop"]-100,
                   "expires":i["stop"],"decision":pins(17),"approval":dict(g.ACTION)}
        sb=b(s); wb=b"synthetic-owner-proof"
        def files():
            ab=b(authority)
            m={"run":i["run"],"scope_sha":g.h(sb),"owner_proof_sha":g.h(wb),"authority_sha":g.h(ab)}
            return {"authority.json":ab,"scope.json":sb,"owner-h2.json":wb,"owner-scope-ready.json":b(m)}
        f=Mock(return_value=True);mapping=files()
        with patch.object(g,"private",side_effect=lambda x:x),patch("os.path.lexists",return_value=True),\
             patch.object(g,"regular",side_effect=lambda p,n:mapping[p.name]):
            self.assertIs(g.read_scoped_stage(stage,i["run"],i["provider_plan_sha"],i["stop"],0,f),True)
            f.assert_called_once_with(s,wb);f.reset_mock()
            mapping["owner-h2.json"]=b"wrong proof bytes"
            with self.assertRaises(RuntimeError):g.read_scoped_stage(stage,i["run"],i["provider_plan_sha"],i["stop"],0,f)
            authority["approval"]["admit"]=True;mapping=files()
            with self.assertRaises(RuntimeError):g.read_scoped_stage(stage,i["run"],i["provider_plan_sha"],i["stop"],0,f)
        f.assert_not_called()
    def test_outer_stop_must_match_authority_while_native_stop_can_be_earlier(self):
        i,s,_=inputs()
        now=int(time.time())
        expires=now+7200
        s["stop"]=now+900
        stage=Path("/private/mock")
        wire=lambda v:json.dumps(v,sort_keys=True).encode()
        sb,wb=wire(s),b"synthetic-owner-proof"
        ab=wire({"plan_sha":i["provider_plan_sha"],"run":i["run"],"not_before":now-1,
                 "expires":expires,"decision":pins(18),"approval":dict(g.ACTION)})
        marker=wire({"run":i["run"],"scope_sha":g.h(sb),"owner_proof_sha":g.h(wb),"authority_sha":g.h(ab)})
        files={"authority.json":ab,"scope.json":sb,"owner-h2.json":wb,"owner-scope-ready.json":marker}
        authorization=Mock(return_value=s)
        with patch.object(g,"private",side_effect=lambda x:x),patch("os.path.lexists",return_value=True),\
             patch.object(g,"regular",side_effect=lambda p,n:files[p.name]):
            for bad_outer in (expires-120,expires+120):
                with self.subTest(guest_outer=bad_outer):
                    with self.assertRaisesRegex(RuntimeError,"guest-external-recovery-decision-not-exact"):
                        g.read_scoped_stage(stage,i["run"],i["provider_plan_sha"],bad_outer,0,authorization,clock=lambda:now)
            authorization.assert_not_called()
            actual=g.read_scoped_stage(stage,i["run"],i["provider_plan_sha"],expires,0,authorization,clock=lambda:now)
            self.assertEqual(actual["stop"],now+900)
            authorization.assert_called_once_with(s,wb)
if __name__=="__main__":unittest.main()
