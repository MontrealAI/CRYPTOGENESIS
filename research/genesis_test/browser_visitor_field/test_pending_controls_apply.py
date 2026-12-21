import copy,json,os,tempfile,unittest
from pathlib import Path
from test_pending_config_assembly import fixture
from pending_controls_apply import Controls,NotFound,Failed,ARNS,Work
import pending_config_assembly as m

class Fake:
    def __init__(self,q,raw):
        self.raw=raw
        self.schedule={}
        self.log=[]
        self.q=q
        self.rule=None
        self.fail=""
        self.initial_rule=None
        self.id_present=0
    def __call__(self,region,service,verb,*argv):
        self.log.append((service,verb,argv))
        if (service,verb)==("sts","get-caller-identity"):return self.raw["identity"]
        if verb=="get-schedule-group":
            name=argv[-1]
            return dict(Arn=f"arn:aws:scheduler:us-east-2:123456789012:schedule-group/{name}",Name=name,State="ACTIVE")
        if verb=="get-account-plan-state":
            assert region=="us-east-1"
            return self.raw["free"]
        if verb=="describe-instances":return self.raw["instances"]
        if verb=="describe-volumes":return self.raw["volumes"]
        if verb=="describe-instance-connect-endpoints":return self.raw["endpoint"]
        if verb=="describe-security-group-rules":
            if argv[-1].endswith(self.q["network"]["validator_group"]):return copy.deepcopy(self.raw["ingress"])
            x=copy.deepcopy(self.raw["egress"])
            if self.rule:x["SecurityGroupRules"].append(copy.deepcopy(self.rule))
            return x
        if verb=="get-schedule":
            if argv[-1] not in self.schedule:raise NotFound("absent")
            return copy.deepcopy(self.schedule[argv[-1]])
        if verb=="create-schedule":
            d=json.loads(argv[-1])
            del d["ClientToken"]
            name=d["Name"]
            if self.fail=="cleanup-before" and name.endswith("cleanup"):raise Failed("simulated")
            a=f"arn:aws:scheduler:us-east-2:123456789012:schedule/{d['GroupName']}/{name}"
            self.schedule[name]=dict(d,Arn=a)
            if self.fail=="cleanup-after" and name.endswith("cleanup"):raise Failed("ambiguous after write")
            return {"ScheduleArn":a}
        if verb=="delete-schedule":
            del self.schedule[argv[3]]
            return {}
        if verb=="authorize-security-group-egress":
            d=json.loads(argv[-1])
            ip=d["IpPermissions"][0]
            pair=ip.pop("UserIdGroupPairs")[0]
            assert len(d["IpPermissions"])==1
            self.rule=dict(ReferencedGroupInfo=dict(GroupId=pair["GroupId"]),Description=pair["Description"],
                      SecurityGroupRuleId="sgr-00000009",GroupId=d["GroupId"],IsEgress=True,**ip)
            if self.fail=="rule-after":raise Failed("ambiguous after write")
            return dict(SecurityGroupRules=[copy.deepcopy(self.rule)])
        if verb=="revoke-security-group-egress":
            assert self.rule and argv==("--group-id",self.rule["GroupId"],"--security-group-rule-ids",self.rule["SecurityGroupRuleId"])
            self.rule=None
            return {"Return":True}
        raise AssertionError((region,service,verb,argv))

def make(root):
    q=fixture(root/"out")
    r=q.pop("aws_raw")
    q["network"].pop("egress_rule")
    q["scope"].update(guest_stop=1970,stop=2050)
    r["egress"]["SecurityGroupRules"]=[]
    controls=dict(group="already-existing",stop_role="arn:aws:iam::123456789012:role/existing-stop",
                  cleanup_role="arn:aws:iam::123456789012:role/existing-cleanup",schedule_at=1980)
    p=dict(account="123456789012",operator_sha=m.digest({"operator":r["identity"]["Arn"]}),
           baseline_egress=m.digest(r["egress"]["SecurityGroupRules"]),baseline_ingress=m.digest(r["ingress"]["SecurityGroupRules"]))
    s=dict(assembler_input=q,aws_bin="/fixture/aws",aws_sha="0"*64,expected=p,controls=controls,work=str(root))
    pin=m.sha(m.doc(s))
    f=Fake(q,r)
    c=Controls(s,pin,f,clock=lambda:1950)
    return f,c,Work(pin,str(root))

class Test(unittest.TestCase):
    def test_preview_arm_consumer_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            f,c,w=make(Path(d))
            try:
                c.collect()
                self.assertFalse(f.schedule or f.rule)
                self.assertTrue(all(verb.startswith(("get","describe")) for _,verb,_ in f.log))
                f.log.clear()
                result=c.arm(w)
                q=m.decode((Path(d)/"assembler-input.json").read_bytes())
                self.assertEqual(m.assemble(q)["plan_sha"],result)
                self.assertEqual([(x[0],x[1]) for x in f.log if x[1].startswith(("create","authorize"))],
                    [("scheduler","create-schedule"),("ec2","authorize-security-group-egress"),("scheduler","create-schedule")])
                self.assertEqual(f.rule["Description"],c.tag)
                self.assertEqual(f.schedule[c.names["stop"]]["Target"]["Arn"],ARNS["stop"])
                self.assertEqual(json.loads(f.schedule[c.names["cleanup"]]["Target"]["Input"]),
                    dict(GroupId=c.eg,SecurityGroupRuleIds=["sgr-00000009"]))
                c.close(w.current(),w.rule)
                self.assertFalse(f.rule or f.schedule)
                w.check()
                self.assertFalse(any("start-instances" in t[1] for t in f.log))
            finally:os.close(w.fd)
    def test_ambiguous_prestart_rollback(self):
        for k in ("cleanup-before","cleanup-after","rule-after"):
            with self.subTest(k=k), tempfile.TemporaryDirectory() as d:
                f,c,w=make(Path(d))
                try:
                    f.fail=k
                    with self.assertRaises(Failed):c.arm(w)
                    self.assertFalse(f.schedule or f.rule)
                    self.assertFalse((Path(d)/"assembler-input.json").exists())
                    w.check()
                    with self.assertRaises(FileExistsError):c.arm(w)
                finally:os.close(w.fd)
    def test_dirty_wrong_and_running_baselines_hold(self):
        for k in ("schedule","arn","wrong-ingress","running"):
            with self.subTest(k=k),tempfile.TemporaryDirectory() as d:
                f,c,w=make(Path(d))
                try:
                    if k=="schedule":f.schedule[c.names["stop"]]={}
                    if k=="arn":f.raw["identity"]["Arn"]+="x"
                    if k=="wrong-ingress":f.raw["ingress"]["SecurityGroupRules"]=[]
                    if k=="running":f.raw["instances"]["Reservations"][0]["Instances"][0]["State"]["Name"]="running"
                    with self.assertRaises((ValueError,Failed)):c.arm(w)
                    self.assertIsNone(w.get("controls.claim"))
                    self.assertFalse(any(t[1].startswith(("authorize","delete","create","revoke")) for t in f.log))
                finally:os.close(w.fd)
    def test_refuse_cleanup_with_running_original(self):
        with tempfile.TemporaryDirectory() as d:
            f,c,w=make(Path(d))
            try:
                c.arm(w)
                f.raw["instances"]["Reservations"][0]["Instances"][0]["State"]["Name"]="running"
                with self.assertRaises(ValueError):c.close(w.current(),w.rule)
                self.assertEqual(len(f.schedule),2);self.assertIsNotNone(f.rule)
            finally:os.close(w.fd)
    def test_external_authority_is_not_activation(self):
        with tempfile.TemporaryDirectory() as d:
            f,c,w=make(Path(d))
            try:
                a=dict(schema="community-00001-controls-only/1",spec_raw_sha=c.raw,decision="1"*64,
                    not_before=1940,expires=2050,arm_exact_controls=True,may_start=False)
                raw=m.doc(a);c.auth(raw,m.sha(raw))
                for changed in (dict(may_start=True),dict(spec_raw_sha="0"*64),dict(expires=2051)):
                    raw=m.doc(dict(a,**changed))
                    with self.assertRaises(ValueError):c.auth(raw,m.sha(raw))
            finally:os.close(w.fd)

if __name__=="__main__":unittest.main(verbosity=2)
