"""Provider API/SSH construction simulation with no AWS or external processes."""
from contextlib import contextmanager
from datetime import datetime,timezone
import base64,copy,os,stat,types,unittest
from unittest.mock import Mock,patch
from pathlib import Path
import pending_aws_eice as a
import pending_eice_operator as o

NOW=1_800_000_000
h=lambda i:f"{i:064x}"
r=lambda k,i:f"{k}-{i:017x}"
OWNER="000000000000"
ARN=f"arn:aws:iam::{OWNER}:role/a"
def setup():
    group=r("sg",2);eice_group=r("sg",1);eice=r("eice",1);vpc=r("vpc",1)
    p=dict(account=OWNER,operator_identity=a.binding_hash("operator",ARN),profile="disposable",
           region="us-east-2",gateway=r("i",99),endpoint=eice,vpc=vpc,eice_group=eice_group,validator_group=group,
           known_hosts="/scratch/known_hosts",identity_file="/scratch/private-test-key",coverage_pin=h(1000),seats={})
    plan=dict(purpose=o.PURPOSE,run=h(1),runtime=h(2),parent=("a"*96+":"+"b"*96),pending=h(4),not_before=NOW-1,
              latest_stop=NOW+300,gateway=a.binding_hash("host",p["gateway"]),seats={})
    rows={}
    for i,n in enumerate(o.SEATS,1):
        public_key="ssh-ed25519 "+base64.b64encode(b"\0\0\0\x0bssh-ed25519\0\0\0\x20"+bytes([i])*32).decode()
        s=dict(instance=r("i",i),volume=r("vol",i),device_name="/dev/sdf",host_key=public_key)
        p["seats"][n]=s
        plan["seats"][n]=dict(host=a.binding_hash("host",s["instance"]),volume=a.binding_hash("volume",s["volume"]),
                       host_fingerprint=a.ssh_fingerprint(public_key),binding=h(10+i),journal=h(20+i))
    rule=dict(SecurityGroupRuleId=r("sgr",1),GroupId=eice_group,IsEgress=True,
              IpProtocol="tcp",FromPort=22,ToPort=22,GroupOwnerId=OWNER,Tags=[],ReferencedGroupInfo={"GroupId":group,"UserId":OWNER,"VpcId":vpc})
    rows[rule["SecurityGroupRuleId"]]=rule
    p["rules"]={eice_group:{k:o.digest(v) for k,v in rows.items()}}
    baseline=dict(SecurityGroupRuleId=r("sgr",99),GroupId=group,IsEgress=False,
                  IpProtocol="tcp",FromPort=22,ToPort=22,ReferencedGroupInfo={"GroupId":eice_group})
    ids=[s["instance"] for s in p["seats"].values()]
    schedules={}
    for kind,arn,val in (("stop",a.STOP_ARN,{"InstanceIds":ids}),
                        ("cleanup",a.CLEAN_ARN,{"GroupId":eice_group,"SecurityGroupRuleIds":list(rows)})):
        specs=dict(Name=kind,GroupName="temporary-test",
                   ScheduleExpression=datetime.fromtimestamp(NOW+120,timezone.utc).strftime("at(%Y-%m-%dT%H:%M:%S)"),
                   ScheduleExpressionTimezone="UTC",State="ENABLED",Target={"Arn":arn,"RoleArn":ARN,"Input":__import__("json").dumps(val)},
                   FlexibleTimeWindow={"Mode":"OFF"},ActionAfterCompletion="NONE")
        p[kind]=[{"name":kind,"group":"temporary-test","pin":o.digest(specs)}]
        plan[kind+"_control"]=o.digest(p[kind])
        schedules[kind]=specs
    class Fake:
        def __init__(self):
            self.calls=[]
            self.rules=rows
            self.baseline=baseline
            self.schedules=schedules
            self.state="stopped"
            self.wrong_volume=False
            self.broken_eice=False
        def aws(self,argv,timeout):
            j=argv.index("--cli-read-timeout")+2
            svc,cmd,*args=argv[j:]
            self.calls.append((svc,cmd,args))
            if cmd=="get-caller-identity":return {"Account":OWNER,"Arn":ARN}
            if cmd=="describe-instance-connect-endpoints":
                return {"InstanceConnectEndpoints":[{"InstanceConnectEndpointId":eice,"VpcId":vpc,
                    "State":"delete-in-progress" if self.broken_eice else "create-complete",
                    "SecurityGroupIds":[eice_group],"OwnerId":OWNER,"PreserveClientIp":False,
                    "SubnetId":r("subnet",1),"NetworkInterfaceIds":[r("eni",1)]}]}
            if cmd=="describe-instances":
                xs=[dict(InstanceId=s["instance"],VpcId=vpc,NetworkInterfaces=[{"Groups":[{"GroupId":group}]}],
                         BlockDeviceMappings=[dict(DeviceName=s["device_name"],Ebs={"VolumeId":s["volume"],"DeleteOnTermination":False})],
                         State={"Name":self.state}) for s in p["seats"].values()]
                return {"Reservations":[{"OwnerId":OWNER,"Instances":[*xs,{"InstanceId":p["gateway"],"State":{"Name":"stopped"}}]}]}
            if cmd=="describe-volumes":
                return {"Volumes":[dict(VolumeId=s["volume"],Encrypted=not self.wrong_volume,State="in-use",
                        Attachments=[dict(InstanceId=s["instance"],Device=s["device_name"],State="attached")])
                        for s in p["seats"].values()]}
            if cmd=="describe-security-group-rules":
                assert args[1] in {"Name=group-id,Values="+group,"Name=group-id,Values="+eice_group}
                return {"SecurityGroupRules":[self.baseline] if args[1].endswith(group) else list(self.rules.values())}
            if cmd=="get-schedule":return schedules[args[-1]]
            if cmd=="start-instances":
                assert args==["--instance-ids",*ids]
                self.state="running"
                return {}
            if cmd=="stop-instances":
                assert args==["--instance-ids",*ids]
                self.state="stopped"
                return {}
            if cmd=="revoke-security-group-egress":
                assert args==["--group-id",eice_group,"--security-group-rule-ids",*sorted(self.rules)]
                self.rules.clear()
                return {}
            raise AssertionError("unapproved command "+cmd)
    f=Fake()
    kw=dict(private_config_sha=o.digest(p),coverage_verified=lambda *a:True,authenticated_observer=lambda r:r,
            scoped_mutation_proof=b"fake-externally-verified",verify_mutation_proof=lambda x:o.digest(plan),
            argv_json=f.aws,clock=lambda:NOW)
    return plan,p,f,kw

class Cases(unittest.TestCase):
    def test_new_route_under_another_id_cannot_prove_closeout(self):
        p,c,f,kw=setup()
        adapter=a.AwsEice(p,c,"/pinned/aws",**kw)
        adapter.read_only(p,h(9))
        adapter.start_existing_exact(p)
        replacement=copy.deepcopy(next(iter(f.rules.values())))
        adapter.stop_existing_exact_and_cleanup(p)
        replacement["SecurityGroupRuleId"]=r("sgr",55)
        f.rules[r("sgr",55)]=replacement
        with self.assertRaises(o.Hold):
            adapter.read_only(p,h(10))
        self.assertIn(r("sgr",55),f.rules)

    def test_exact_four_preflight_start_stop_and_rule_cleanup(self):
        p,c,f,kw=setup()
        adapter=a.AwsEice(p,c,"/pinned/aws",**kw)
        self.assertTrue(o.preflight(p,adapter,lambda x,*_:x,clock=lambda:NOW)["provider_checked"])
        assert all(x[1].startswith(("describe","get-")) for x in f.calls)
        adapter.start_existing_exact(p)
        self.assertEqual(f.state,"running")
        baseline=copy.deepcopy(f.baseline)
        adapter.stop_existing_exact_and_cleanup(p)
        self.assertEqual(f.baseline,baseline)
        self.assertEqual(f.state,"stopped")
        self.assertFalse(adapter.read_only(p,h(97))["temporary_rules_present"])
        self.assertEqual([v[1] for v in f.calls if v[1].startswith(("start","stop","revoke"))],
                         ["start-instances","stop-instances","revoke-security-group-egress"])
    def test_wrong_volume_scope_or_rule_never_starts(self):
        for reason in ("volume","scope","rule","direction","destination","baseline-ingress","wrong-schedule-action","wrong-schedule-rule"):
            p,c,f,kw=setup()
            if reason=="scope":kw["verify_mutation_proof"]=lambda x:h(90)
            if reason=="volume":f.wrong_volume=True
            row=next(iter(f.rules.values()))
            if reason=="rule":row["CidrIpv4"]="0.0.0.0/0"
            if reason=="direction":row["IsEgress"]=False
            if reason=="destination":row["ReferencedGroupInfo"]["GroupId"]=r("sg",3)
            if reason=="baseline-ingress":f.baseline["IsEgress"]=True
            if reason=="wrong-schedule-action":
                f.schedules["cleanup"]["Target"]["Arn"]=a.CLEAN_ARN.replace("Egress","Ingress")
            if reason=="wrong-schedule-rule":
                f.schedules["cleanup"]["Target"]["Input"]=__import__("json").dumps(
                   {"GroupId":c["validator_group"],"SecurityGroupRuleIds":[f.baseline["SecurityGroupRuleId"]]})
            # Re-pin shape to prove these are semantic refusals, not just stale file hashes.
            c["rules"]={c["eice_group"]:{k:o.digest(v) for k,v in f.rules.items()}}
            c["cleanup"][0]["pin"]=o.digest(f.schedules["cleanup"])
            p["cleanup_control"]=o.digest(c["cleanup"])
            kw["private_config_sha"]=o.digest(c)
            adapter=a.AwsEice(p,c,"/pinned/aws",**kw)
            with self.assertRaises(o.Hold):
                adapter.read_only(p,h(100))
                adapter.start_existing_exact(p)
            self.assertNotIn("start-instances",[v[1] for v in f.calls])
    def test_cleanup_never_revokes_moved_or_changed_rule(self):
        p,c,f,kw=setup()
        adapter=a.AwsEice(p,c,"/pinned/aws",**kw)
        adapter.read_only(p,h(9));adapter.start_existing_exact(p)
        next(iter(f.rules.values()))["ReferencedGroupInfo"]["GroupId"]=r("sg",42)
        baseline=copy.deepcopy(f.baseline)
        with self.assertRaises(o.Hold):adapter.stop_existing_exact_and_cleanup(p)
        self.assertEqual(f.state,"stopped")
        self.assertEqual(f.baseline,baseline)
        self.assertNotIn("revoke-security-group-egress",[cmd for _,cmd,_ in f.calls])
        self.assertNotIn("revoke-security-group-ingress",[cmd for _,cmd,_ in f.calls])

    def test_scope_and_unverified_PRIVATE_config_are_inert(self):
        p,c,f,kw=setup();c["profile"]="other"
        with self.assertRaises(o.Hold):a.AwsEice(p,c,"/pinned/aws",**kw)
        self.assertEqual(f.calls,[])
    def test_stop_does_not_depend_on_live_EICE_endpoint(self):
        p,c,f,kw=setup()
        adapter=a.AwsEice(p,c,"/pinned/aws",**kw)
        adapter.read_only(p,h(9));adapter.start_existing_exact(p)
        f.broken_eice=True
        adapter.stop_existing_exact_and_cleanup(p)
        self.assertEqual(f.state,"stopped")
        self.assertFalse(f.rules)
    def test_existing_console_chain_omits_profile_and_calls_pinned_STS(self):
        p,c,f,kw=setup()
        c["profile"]=None
        kw["private_config_sha"]=o.digest(c)
        a0=a.AwsEice(p,c,"/pinned/aws",**kw)
        with patch.object(a0,"json",wraps=f.aws) as execute:
            a0.read_only(p,h(9))
        self.assertTrue(any("get-caller-identity" in q.args[0] for q in execute.call_args_list))
        self.assertTrue(all("--profile" not in q.args[0] for q in execute.call_args_list))

    def test_exact_ssh_host_key_identity_and_proxy_argv(self):
        p,c,f,kw=setup()
        adapter=a.AwsEice(p,c,"/pinned/aws",**kw)
        expected="".join(f"community-00001-{n} {s['host_key']}\n" for n,s in sorted(c["seats"].items())).encode()
        ss=types.SimpleNamespace(st_mode=stat.S_IFREG|0o600,st_uid=os.geteuid(),st_dev=1,st_ino=3,st_size=len(expected))
        with patch.object(Path,"resolve",lambda p:p),patch.object(Path,"lstat",return_value=ss),\
             patch("os.open",return_value=4),patch("os.close"),patch("os.fstat",return_value=ss),patch("os.read",return_value=expected):
            argv=adapter.ssh_argv("seat-c",a.GUEST_ENTRY,NOW+60)
        self.assertIn("StrictHostKeyChecking=yes",argv)
        self.assertIn("HostKeyAlias=community-00001-seat-c",argv)
        self.assertIn(c["identity_file"],argv)
        self.assertEqual(argv[-1],a.GUEST_ENTRY)
        proxy=next(x for x in argv if x.startswith("ProxyCommand="))
        self.assertIn("--instance-id "+c["seats"]["seat-c"]["instance"],proxy)
        self.assertIn("--instance-connect-endpoint-id "+c["endpoint"],proxy)
        self.assertNotIn(c["seats"]["seat-b"]["instance"],proxy)
        with self.assertRaises(o.Hold):adapter.ssh_argv("seat-c","/bin/sh",NOW+60)
    def test_EICE_RO_frame_then_exact_scope_reuses_one_fake_SSH(self):
        p,c,f,kw=setup()
        fproc=Mock();fproc.wait.return_value=0
        kw["spawn"]=Mock(return_value=fproc)
        adapter=a.AwsEice(p,c,"/pinned/aws",**kw)
        adapter.read_only(p,h(9));adapter.start_existing_exact(p)
        n="seat-c"
        frame=Mock()
        frame.read.return_value={"event":"fenced-original-ro","seat":n,"run":p["run"],"identity":p["seats"][n]}
        with patch.object(adapter,"ssh_argv",return_value=["fake-ssh"]),patch.object(a,"Frames",return_value=frame),\
             patch.object(a,"RemoteSeat") as r:
            with adapter.bootstrap_pending(n,32000) as session:
                self.assertEqual(session.identity,p["seats"][n])
                scope=dict(run=p["run"],id=p["pending"],h2_tip=p["parent"],runtime=p["runtime"],
                           stop=NOW+60,devices={n:p["seats"][n]["volume"]},bindings={n:p["seats"][n]["binding"]})
                self.assertIs(session.bind(scope),r.return_value)
                with self.assertRaises(o.Hold):session.bind(scope)
        kw["spawn"].assert_called_once_with(["fake-ssh"])
        r.return_value.close.assert_called_once()
if __name__=="__main__":unittest.main()
