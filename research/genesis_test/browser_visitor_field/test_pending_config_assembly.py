import copy,importlib.util,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
import pending_config_assembly as m

def fixture(out):
    ids=["i-%08x"%j for j in range(5)]
    data=["vol-%08x"%j for j in range(4)]
    boot=["vol-%08x"%(j+4) for j in range(4)]
    fixed=dict(vpc="vpc-00000001",eice_group="sg-00000001",validator_group="sg-00000002",
               egress_rule="sgr-00000001",endpoint="eice-00000001",gateway=ids[4])
    ac="123456789012"
    raw=dict(identity=dict(Account=ac,Arn="arn:aws:sts::"+ac+":assumed-role/test/test"),
             instances={"Reservations":[dict(OwnerId=ac,Instances=[])]},
             endpoint={"InstanceConnectEndpoints":[dict(InstanceConnectEndpointId=fixed["endpoint"],VpcId=fixed["vpc"],
                       SecurityGroupIds=[fixed["eice_group"]],State="create-complete",OwnerId=ac)]},
             volumes={"Volumes":[]},
             free=dict(accountId=ac,accountPlanType="FREE",accountPlanStatus="ACTIVE",accountPlanExpirationDate=10000,
                       accountPlanRemainingCredits=dict(amount="1.00",unit="USD")))
    def rule(src,dst,egress,rid):
        return dict(GroupId=fixed[src],IsEgress=egress,IpProtocol="tcp",FromPort=22,ToPort=22,
                    ReferencedGroupInfo=dict(GroupId=fixed[dst]),SecurityGroupRuleId=rid)
    raw["egress"]={"SecurityGroupRules":[rule("eice_group","validator_group",True,fixed["egress_rule"])]}
    raw["ingress"]={"SecurityGroupRules":[rule("validator_group","eice_group",False,"sgr-00000002")]}
    for kind,op,args in (("stop","stopInstances",dict(InstanceIds=ids[:4])),
                        ("cleanup","revokeSecurityGroupEgress",dict(GroupId=fixed["eice_group"],SecurityGroupRuleIds=[fixed["egress_rule"]]))):
        raw[kind]=[dict(Name=kind,GroupName="private-test",State="ENABLED",ScheduleExpression="at(1970-01-01T00:33:20)",
                         ScheduleExpressionTimezone="UTC",FlexibleTimeWindow=dict(Mode="OFF"),ActionAfterCompletion="NONE",
                         Target=dict(Arn="arn:aws:scheduler:::aws-sdk:ec2:"+op,RoleArn="arn:aws:iam::"+ac+":role/fake",Input=json.dumps(args)))]
    ps={}
    for j,n in enumerate(m.SEATS):
        x=dict(instance=ids[j],volume=data[j],device_name="/dev/sdf",guest_node="/dev/nvme1n1",
               binding=m.sha(bytes([j])),journal=m.sha(bytes([j+4])),approval_sha=m.sha(bytes([j+8])),
               baseline=dict(image="ami-00000001",root=boot[j]))
        x["host_key"]="ssh-ed25519 "+m.base64.b64encode(b"\0\0\0\x0bssh-ed25519\0\0\0\x20"+bytes([j])*32).decode()
        x["host_fingerprint"]=m.fingerprint(x["host_key"])
        ps[n]=x
        raw["instances"]["Reservations"][0]["Instances"].append(
            dict(InstanceId=ids[j],State=dict(Name="stopped"),VpcId=fixed["vpc"],RootDeviceName="/dev/sda1",
                 RootDeviceType="ebs",ImageId="ami-00000001",Placement=dict(AvailabilityZone="us-east-2a"),
                 NetworkInterfaces=[dict(Groups=[dict(GroupId=fixed["validator_group"])])],
                 BlockDeviceMappings=[dict(DeviceName="/dev/sdf",Ebs=dict(VolumeId=data[j],DeleteOnTermination=False)),
                                      dict(DeviceName="/dev/sda1",Ebs=dict(VolumeId=boot[j]))]))
        raw["volumes"]["Volumes"].append(dict(VolumeId=data[j],Encrypted=True,State="in-use",
           Attachments=[dict(InstanceId=ids[j],Device="/dev/sdf",State="attached")]))
    raw["instances"]["Reservations"][0]["Instances"].append(dict(InstanceId=ids[4],State=dict(Name="stopped")))
    p="e"*64
    files=dict(output=str(out),package=dict(directory="/source",sources={n:p for n in m.MODULES},
                       aws_binary="/client/aws",aws_sha=p),
               native=dict(kit="/kit",stock_sources="/controller",prerequisites="/in",controller_dir="/private/result"),
               inventory={k:{n:p for n in v} for k,v in m.GROUPS.items()},
               installed_kit="/installed/kit",courier="/private/courier",claims="/private/claims")
    files["inventory"].update(controller=m.CONTROLLER,proof=m.PROOF)
    scope=dict(run="a"*64,parent="b"*96+":"+"c"*96,pending="d"*64,not_before=1900,stop=2060,guest_stop=1990,
               observed_at=1950,minimum_credit_cents=10,round_envelope_budget=262144)
    paths=dict(client_aws="/client/aws",client_hosts="/client/known_hosts",host_hosts="/host/known_hosts",
               client_identity_marker="/client/marker",host_identity="/host/key",host_public_key="/host/key.pub",host_aws="/host/aws")
    return dict(scope=scope,aws_raw=raw,seats=ps,network=fixed,files=files,broker_paths=paths,
                host=dict(host_aws_sha=p,host_public_key_sha=p,peer_uid=os.geteuid()))

def authority(q,**changes):
    return m.doc(dict(plan_sha=m.assemble(q)["plan_sha"],approval=m.ACTION,not_before=q["scope"]["not_before"],
                      expires=q["scope"]["stop"],decision="f"*64)|changes)

class Test(unittest.TestCase):
    def test_linkage(self):
        q=fixture("/private/out");a=authority(q)
        r=m.assemble(q,a,m.sha(a))
        self.assertEqual(r,m.assemble(q,a,m.sha(a)))
        val=lambda n:m.decode(r[n+".json"])
        p,op,h,c=(val(n) for n in ("plan","operator","host_broker","aws_private"))
        self.assertEqual(h["plan_sha"],m.digest(p))
        self.assertEqual(h["host_hosts_sha"],m.sha(r["known_hosts"]))
        self.assertEqual(m.digest(val("cost")),c["coverage_pin"])
        for n in m.SEATS:
            k=val(n+"-install")["case"]
            self.assertEqual(k["identity"],p["seats"][n])
            self.assertEqual(k["provider_plan_sha"],h["plan_sha"])
            self.assertEqual(k["observation_sha"],op["native"]["observation_sha"])
        for k,v in op["inputs"].items():self.assertEqual(v["raw_sha"],m.sha(r[k+".json"]))
    def test_null_guest_device_kept_only_for_installer(self):
        q=fixture("/private/out")
        q["seats"]["seat-a"]["guest_node"]=None
        a=authority(q)
        out=m.assemble(q,a,m.sha(a))
        self.assertIsNone(m.decode(out["seat-a-install.json"])["case"]["node"])
        self.assertNotIn("node",m.decode(out["plan.json"])["seats"]["seat-a"])
        self.assertEqual(m.decode(out["aws_private.json"])["seats"]["seat-a"]["device_name"],"/dev/sdf")
        q["seats"]["seat-a"]["guest_node"]="/dev/sda"
        with self.assertRaises(ValueError):m.assemble(q,a,m.sha(a))

    def test_untampered_authority_only(self):
        q=fixture("/private/out")
        for edit in (dict(plan_sha="1"*64),dict(expires=2061),dict(approval=dict(m.ACTION,admit=True))):
            a=authority(q,**edit)
            with self.assertRaises(ValueError):m.assemble(q,a,m.sha(a))
        a=authority(q)
        with self.assertRaises(ValueError):m.assemble(q,a+b"\n",m.sha(a))
    def test_fail_closed(self):
        for k in ("egress","stop","paid","boot","host","late","inventory"):
            q=fixture("/private/out")
            a=authority(q)
            if k=="egress":q["aws_raw"]["egress"]["SecurityGroupRules"][0]["IsEgress"]=False
            if k=="stop":q["aws_raw"]["stop"][0]["Target"]["Input"]='{"InstanceIds":["i-00000000"]}'
            if k=="paid":q["aws_raw"]["free"]["accountPlanType"]="PAID"
            if k=="boot":q["aws_raw"]["instances"]["Reservations"][0]["Instances"][0]["BlockDeviceMappings"][1]["Ebs"]["VolumeId"]=q["seats"]["seat-a"]["volume"]
            if k=="host":q["seats"]["seat-a"]["host_fingerprint"]="0"*64
            if k=="late":q["scope"]["guest_stop"]=2001
            if k=="inventory":q["files"]["inventory"]["proof"]={}
            with self.subTest(k=k),self.assertRaises(ValueError):m.assemble(q,a,m.sha(a))
    def test_real_cli_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);q=fixture(p/"out");a=authority(q)
            z=p/"input.json";z.write_bytes(m.doc(q));z.chmod(0o600)
            y=p/"authority.json";y.write_bytes(a);y.chmod(0o600)
            argv=lambda mode:[sys.executable,"-ISB",m.__file__,mode,"--input",str(z),"--input-sha",m.sha(z.read_bytes())]
            run=lambda v:subprocess.run(v,capture_output=True,check=False)
            self.assertEqual(run(argv("preview")).stdout.decode().strip(),m.assemble(q)["plan_sha"])
            self.assertFalse((p/"out").exists())
            r=argv("assemble")+["--authority",str(y),"--authority-sha",m.sha(a)]
            w=run(r);self.assertEqual(w.returncode,0,w.stderr)
            self.assertEqual(w.stdout.decode().strip(),m.sha((p/"out/operator.json").read_bytes()))
            self.assertEqual((p/"out/authority.json").read_bytes(),a)
            self.assertTrue(all(x.stat().st_mode&0o777==0o600 for x in (p/"out").iterdir()))
            self.assertNotEqual(run(r).returncode,0)

if __name__=="__main__":unittest.main(verbosity=2)
