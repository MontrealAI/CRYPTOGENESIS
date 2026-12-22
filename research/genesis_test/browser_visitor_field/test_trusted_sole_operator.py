"""Two independently executed provider observations, all pseudodata."""
import copy,unittest,sys
from unittest.mock import Mock,patch
from pathlib import Path
import trusted_sole_operator as t
import pending_eice_operator as o
import pending_aws_eice as a
import pending_mac_native as m
from test_pending_aws_eice import setup,NOW,r

def make_fixture(bill_override=None,diverge=False,wrong_boot=False):
    plan,config,f,kw=setup()
    config["profile"]=None
    cost=dict(schema="existing-four-Free-Plan-recovery/1",plan_sha=t.digest(plan),account=config["account"],
              max_CAD_cents=0,minimum_USD_credit_cents=98,approved_through=plan["latest_stop"],
              existing_validators_only=True,gateway_off=True,no_plan_upgrade=True)
    config["coverage_pin"]=t.digest(cost)
    boot={n:dict(image=r("ami",1),root=r("vol",20+i)) for i,n in enumerate(o.SEATS)}
    policy=dict(schema="original-validator-boot-profile/1",plan_sha=t.digest(plan),
                baseline=copy.deepcopy(boot),selected=copy.deepcopy(boot))
    policy["selected"]["seat-c"]["image"]=r("ami",2)
    instances=0
    aws=[]
    def cli(args,timeout):
        nonlocal instances
        aws.append(args)
        if args[-2:]==["freetier","get-account-plan-state"]:
            assert args[args.index("--region")+1]=="us-east-1"
            return dict(accountId=config["account"],accountPlanType="FREE",accountPlanStatus="ACTIVE",
                accountPlanRemainingCredits=dict(amount=5.25,unit="USD"),accountPlanExpirationDate="2027-06-01T00:00:00+00:00")|(
                bill_override or {})
        response=f.aws(args,timeout)
        if "describe-instances" in args:
            instances+=1
            for x in response["Reservations"][0]["Instances"]:
                n=next((n for n,s in config["seats"].items() if s["instance"]==x["InstanceId"]),None)
                if n is None:continue
                z=policy["selected"][n]
                x.update(ImageId=r("ami",30) if wrong_boot and n=="seat-c" else z["image"],RootDeviceName="/dev/sda1",RootDeviceType="ebs")
                x["BlockDeviceMappings"].append(dict(DeviceName="/dev/sda1",Ebs={"VolumeId":z["root"]}))
                if diverge and instances==2 and n=="seat-a":x["State"]["Name"]="running"
        return response
    def auth(raw):return dict(plan_sha=o.digest(plan))
    bounded,verify,changed=t.make_aws(plan,config,cost,policy,"/pinned/aws",b"test",auth,
                         clock=lambda:NOW,argv_json=cli)
    return plan,policy,changed,bounded,verify,aws

class Sole(unittest.TestCase):
    def test_readback_executes_two_independent_AWS_sequences(self):
        p,boot,c,aws,verify,calls=make_fixture()
        read=o.preflight(p,aws,verify,clock=lambda:NOW)
        self.assertTrue(read["provider_checked"])
        self.assertEqual(c,{"seat-c"})
        for command in ("get-caller-identity","describe-instances","describe-volumes","get-account-plan-state"):
            self.assertGreaterEqual(sum(command in x for x in calls),2)
        self.assertFalse(any("start-instances" in x for x in calls))
        with self.assertRaises(t.Hold):verify({}, "unknown", "preflight")
    def test_false_paid_inactive_or_short_coverage_refuse(self):
        for k,v in [("accountPlanType","PAID"),("accountPlanStatus","EXPIRED"),
                    ("accountId","000000000001"),("accountPlanExpirationDate",NOW),
                    ("accountPlanRemainingCredits",{"amount":.1,"unit":"USD"})]:
            p,b,c,aws,verify,calls=make_fixture({k:v})
            with self.assertRaises((o.Hold,t.Hold)):o.preflight(p,aws,verify,clock=lambda:NOW)
            self.assertFalse(any("start-instances" in x for x in calls))
    def test_second_read_cannot_echo_changed_original_state(self):
        p,b,c,aws,verify,calls=make_fixture(diverge=True)
        with self.assertRaises((o.Hold,t.Hold)):o.preflight(p,aws,verify,clock=lambda:NOW)
        self.assertGreaterEqual(sum("describe-instances" in x for x in calls),2)
    def test_one_use_receipt_and_separate_challenges(self):
        p,b,c,aws,verify,calls=make_fixture()
        challenge="a"*64
        ticket=aws.read_only(p,challenge)
        self.assertNotEqual(ticket["secondary_challenge"],challenge)
        self.assertEqual(verify(ticket,challenge,"preflight")["challenge"],challenge)
        with self.assertRaises(t.Hold):verify(ticket,challenge,"preflight")
    def test_exact_start_and_independent_stopped_closeout_both_reads(self):
        p,b,c,aws,verify,calls=make_fixture()
        o.preflight(p,aws,verify,clock=lambda:NOW)
        aws.start_existing_exact(p)
        q="1"*64
        result=verify(aws.read_only(p,q),q,"started")
        self.assertEqual({r["state"] for r in result["targets"].values()},{"running"})
        aws.stop_existing_exact_and_cleanup(p)
        q="2"*64
        result=verify(aws.read_only(p,q),q,"closed")
        self.assertEqual({r["state"] for r in result["targets"].values()},{"stopped"})
        self.assertIs(result["temporary_rules_present"],False)
        self.assertTrue(all("--profile" not in a for a in calls))
        self.assertEqual(sum("get-account-plan-state" in x for x in calls),6)
        self.assertEqual(sum("revoke-security-group-egress" in x for x in calls),1)
        self.assertFalse(any("revoke-security-group-ingress" in x for x in calls))
    def test_unpinned_live_fallback_image_never_reaches_start(self):
        p,b,c,aws,verify,calls=make_fixture(wrong_boot=True)
        with self.assertRaises((o.Hold,t.Hold)):o.preflight(p,aws,verify,clock=lambda:NOW)
        self.assertFalse(any("start-instances" in x for x in calls))
    def test_fallback_image_must_replay_before_active(self):
        plan,boot,changed,aws,verify,calls=make_fixture()
        fake_bundle={"schema":"community-00001-sole-operator/1","package":{},
                     "inputs":{k:{"path":k,"raw_sha":"1"*64} for k in t.PINS_PATHS},
                     "native":{"kit":"mock","stock_sources":"mock","stock_source_pins":{},
                               "prerequisites":"mock","controller_dir":"mock",
                               "review_sha":"2"*64,"observation_sha":"3"*64,"guest_stop":NOW+40},
                     "courier":"mock","claims":"mock"}
        def read(path,sha):
            mapping={"fake-bundle":fake_bundle,"plan":plan,"boot":boot,
                     "aws_private":{},"cost":{},"authority":{}}
            return t.canonical(mapping[str(path)])
        native=Mock(side_effect=t.Hold("fallback native signer-free H2 didn't verify"))
        with patch.object(t,"private_pin",side_effect=read),patch.object(t,"measured_package",return_value="/pinned/aws"),\
             patch.object(t,"make_aws",return_value=(aws,verify,changed)),patch.object(t,"measured_native_kit"),\
             patch.object(m,"pinned_authority",return_value=lambda _:{}),\
             patch.object(m,"NativeContext",native),patch.object(o,"preflight",return_value={}),patch.object(o,"active") as active:
            with self.assertRaises(t.Hold):t.operate("run","1"*64,Path("fake-bundle"))
            native.assert_called_once();active.assert_not_called()
if __name__=="__main__":unittest.main()
