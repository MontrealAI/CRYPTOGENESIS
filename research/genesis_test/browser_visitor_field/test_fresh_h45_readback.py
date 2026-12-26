"""Provider fixture. No AWS requests."""
from datetime import datetime,timezone
from unittest import TestCase
from unittest.mock import Mock
from test_payment_provider_stop_readback import fixture
from fresh_h45_readback import precondition
from fresh_h45_provider import SEATS, GENESIS, H3, ACTION, RUNTIME, digest
from payment_provider_stop_readback import controls


class Readback(TestCase):
    def setUp(self):
        spec, schedules=fixture()
        account=spec["account"]
        now=1799999990
        ctrl=controls(spec,digest(spec),schedules,now)
        for v in ctrl.values():
            del v["armed"]
        inst=[]
        volumes=[]
        seats={}
        transport={"account":account,"seats":{}}
        for i,host in enumerate(spec["hosts"]):
            row=dict(InstanceId=host,State={"Name":"stopped"},BlockDeviceMappings=[])
            inst.append(row)
            if i==4:
                break
            seat=SEATS[i]
            binding=dict(instance=host)
            for k,dev in enumerate(("/dev/sda1","/dev/sdf")):
                vol="vol-"+format(2*i+k,"017x")
                binding[("root_volume","volume")[k]]=vol
                row["BlockDeviceMappings"].append(dict(DeviceName=dev,Ebs=dict(VolumeId=vol,Status="attached")))
                volumes.append(dict(VolumeId=vol,State="in-use",Encrypted=True,
                    Attachments=[dict(InstanceId=host,Device=dev,State="attached")]))
            transport["seats"][seat]=binding
            seats[seat]=dict(host=digest({"host":host}),volume=digest({"volume":binding["volume"]}),
                fingerprint=digest({"f":i}),approval=digest({"a":i}),binding=digest({"b":i}))
        gateway=dict(host=digest({"host":inst[-1]["InstanceId"]}),fingerprint="9"*64)
        self.plan=dict(schema="community-00001-private-fresh-h45-provider-plan/1",run="a"*64,
            runtime=RUNTIME,genesis=GENESIS,floor=H3,bundle="b"*64,bootstrap="c"*64,
            gateway_build="d"*64,owner_source="1"*64,seats=seats,gateway=gateway,baseline=digest([]),
            approved_from=now-10,expires=now+200,action=ACTION,sponsor_scope="6"*64,
            owner_channel="7"*64,phone_route="8"*64,**ctrl)
        aws=Mock()
        aws.meta.region_name="us-east-2"
        aws.get_caller_identity.return_value={"Account":account}
        aws.get_account_plan_state.return_value=dict(accountId=account,accountPlanType="FREE",
            accountPlanStatus="ACTIVE",accountPlanRemainingCredits=dict(amount=10,unit="USD"),
            accountPlanExpirationDate=datetime.fromtimestamp(now+1000,timezone.utc))
        aws.get_schedule.side_effect=lambda GroupName,Name:next(r for r in schedules if r["Name"]==Name)
        aws.describe_instances.return_value=dict(Reservations=[dict(OwnerId=account,Instances=inst)])
        aws.describe_volumes.return_value=dict(Volumes=volumes)
        aws.get_paginator.return_value.paginate.return_value=[dict(SecurityGroupRules=[])]
        self.aws,self.volumes,self.schedules,self.inst=aws,volumes,schedules,inst
        self.kw=dict(spec=spec,spec_pin=digest(spec),transport=transport,transport_pin=digest(transport),
                     ec2=aws,scheduler=aws,freetier=aws,sts=aws,clock=lambda:now)

    def test_shutdown_and_cleanup(self):
        self.assertEqual(len(precondition(self.plan,phase="stopped",**self.kw)),5)
        self.schedules[-1]["State"]="DISABLED"
        with self.assertRaises(ValueError):
            precondition(self.plan,phase="stopped",**self.kw)
        self.kw["clock"]=lambda:1800000100
        self.assertEqual(len(precondition(self.plan,phase="closed",**self.kw)),5)
        self.inst[0]["State"]["Name"]="running"
        with self.assertRaises(ValueError):
            precondition(self.plan,phase="closed",**self.kw)

    def test_drift(self):
        for obj,key,value in [(self.volumes[1],"Encrypted",False),
              (self.volumes[3]["Attachments"][0],"Device","/dev/sda1"),
              (self.aws.get_account_plan_state.return_value,"accountPlanType","PAID"),
              (self.aws.get_account_plan_state.return_value["accountPlanRemainingCredits"],"amount",0),
              (self.inst[2]["State"],"Name","running")]:
            original=obj[key]
            obj[key]=value
            with self.assertRaises(ValueError):
                precondition(self.plan,phase="stopped",**self.kw)
            obj[key]=original
