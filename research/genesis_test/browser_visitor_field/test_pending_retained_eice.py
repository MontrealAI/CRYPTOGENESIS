import copy,json,os,sys,tempfile,types,unittest
from pathlib import Path
if "pending_remote" not in sys.modules:
    # This test deliberately exercises only provider argv and readback; no
    # wire frames or original/native state are consulted.
    x=types.ModuleType("pending_remote")
    x.Frames=object;x.RemoteSeat=object
    sys.modules["pending_remote"]=x
from test_pending_aws_eice import setup,NOW
from test_pending_controls_apply import make
import pending_eice_operator as o
import pending_aws_eice as a
import pending_config_assembly as m
import cloudshell_host_bridge as h

class Cases(unittest.TestCase):
    def config(self):
        plan,p,f,kw=setup()
        egress=next(iter(f.rules.values()))
        p["cleanup"]=[]
        p["rules"]={}
        desc=dict(endpoint=p["endpoint"],eice_group=p["eice_group"],validator_group=p["validator_group"],
                  egress_id=egress["SecurityGroupRuleId"],ingress_id=f.baseline["SecurityGroupRuleId"],
                  egress_sha=o.digest(egress),ingress_sha=o.digest(f.baseline),
                  egress_group_sha=o.digest([egress]),ingress_group_sha=o.digest([f.baseline]))
        plan.update(cleanup_control=None,retained_route=o.digest(desc))
        p["retained_route"]=desc
        kw["private_config_sha"]=o.digest(p)
        return plan,p,f,kw

    def test_dual_independent_lifecycle_no_rule_mutation(self):
        plan,p,f,kw=self.config()
        first=a.AwsEice(plan,p,Path("/fake/aws"),**kw)
        second=a.AwsEice(plan,p,Path("/fake/aws"),**kw)
        def observed(phase):
            for k,provider in enumerate((first,second),1):
                challenge=str(k)*64
                r=o.verify_readback(plan,provider.read_only(plan,challenge),challenge,phase,NOW,NOW)
                self.assertEqual(r["retained_route"],plan["retained_route"])
                self.assertIs(r["cleanup_armed"],False)
                self.assertIsNone(r["cleanup_complete_by"])
                self.assertIs(r["temporary_rules_present"],False)
        observed("preflight")
        first.start_existing_exact(plan);second._mutations_started=True
        observed("started")
        first.stop_existing_exact_and_cleanup(plan)
        observed("closed")
        self.assertEqual(len(f.rules),1)
        self.assertEqual(sum(cmd=="start-instances" for _,cmd,_ in f.calls),1)
        self.assertEqual(sum(cmd=="stop-instances" for _,cmd,_ in f.calls),1)
        self.assertFalse(any(cmd.startswith(("authorize","revoke","create")) for _,cmd,_ in f.calls))
        self.assertFalse(any(cmd=="get-schedule" and argv[-1]=="cleanup" for _,cmd,argv in f.calls))

    def test_mismatch_and_wrong_modes_hold(self):
        for what in ("missing-egress","missing-ingress","altered-ingress","duplicate","add-new","schedule","classic"):
            with self.subTest(what=what):
                plan,p,f,kw=self.config()
                if what=="schedule":p["cleanup"]=[{"name":"invented"}]
                if what=="classic":p["rules"]={p["eice_group"]:{next(iter(f.rules)):"0"*64}}
                kw["private_config_sha"]=o.digest(p)
                with self.assertRaises(Exception):
                    v=a.AwsEice(plan,p,Path("/fake/aws"),**kw)
                    if what=="missing-egress":f.rules.clear()
                    if what=="missing-ingress":f.baseline={}
                    if what=="altered-ingress":f.baseline["ToPort"]=2222
                    if what=="duplicate":f.rules["fake-duplicate"]=next(iter(f.rules.values()))
                    if what=="add-new":f.rules["fake-extra"]=dict(next(iter(f.rules.values())),SecurityGroupRuleId="sgr-00000011")
                    v.read_only(plan,"9"*64)
                self.assertFalse(any(cmd=="start-instances" for _,cmd,_ in f.calls))

    def test_controls_assembly_and_broker_retained_only(self):
        with tempfile.TemporaryDirectory() as d:
            f,old,w=make(Path(d))
            try:
                q=f.q
                b=f.raw["ingress"]["SecurityGroupRules"][0]
                e=dict(b,GroupId=q["network"]["eice_group"],IsEgress=True,
                       SecurityGroupRuleId="sgr-00000009",ReferencedGroupInfo=dict(GroupId=q["network"]["validator_group"]))
                f.raw["egress"]["SecurityGroupRules"]=[e]
                q["network"].update(egress_rule=e["SecurityGroupRuleId"],retained_ingress_rule=b["SecurityGroupRuleId"])
                old.s["expected"]["baseline_egress"]=m.digest([e])
                del old.s["controls"]["cleanup_role"]
                c=type(old)(old.s,old.raw,f,clock=lambda:1950)
                c.collect()
                result=c.arm(w)
                private=m.decode((Path(d)/"assembler-input.json").read_bytes())
                plan=m.assemble(private)["plan"]
                self.assertEqual(m.digest(plan),result)
                self.assertIn("retained_route",plan)
                self.assertIsNone(plan["cleanup_control"])
                proof=m.doc(dict(plan_sha=result,approval=m.ACTION,not_before=plan["not_before"],
                                 expires=plan["latest_stop"],decision="9"*64))
                outputs=m.assemble(private,proof,m.sha(proof))
                provider=m.decode(outputs["aws_private.json"])
                host=m.decode(outputs["host_broker.json"])
                self.assertEqual(provider["cleanup"],[])
                self.assertEqual(provider["retained_route"]["egress_sha"],m.digest(e))
                self.assertIsNone(host["egress_rule"])
                self.assertEqual(len(host["schedules"]),1)
                ctx=h.Scope(host,m.decode(proof),clock=lambda:1950)
                self.assertIsNone(ctx.clean)
                self.assertEqual(ctx.select(dict(kind="aws",run=host["run"],args=ctx.stop))[0],"cleanup")
                revoke=ctx.aws_request("us-east-2","ec2","revoke-security-group-egress","--group-id",c.eg,
                                       "--security-group-rule-ids",e["SecurityGroupRuleId"])
                with self.assertRaises(h.Hold):ctx.select(dict(kind="aws",run=host["run"],args=revoke))
                c.close(w.current(),w.rule)
                self.assertFalse(f.schedule)
                self.assertEqual(f.raw["egress"]["SecurityGroupRules"],[e])
                self.assertIsNone(w.current())
                self.assertFalse(any(x[1].startswith(("authorize","revoke")) for x in f.log))
                self.assertEqual(sum(x[1]=="create-schedule" for x in f.log),1)
            finally:os.close(w.fd)

if __name__=="__main__":unittest.main(verbosity=2)
