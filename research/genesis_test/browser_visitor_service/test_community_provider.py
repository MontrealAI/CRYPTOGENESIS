"""Isolated ordering and fail-closed checks for the public AWS orchestration."""
from unittest.mock import patch
from contextlib import ExitStack
import time
from community_provider import Provider,digest


class Sim:
    def __init__(self):
        self.jobs={}
        self.rules={}
        self.started=[]
        self.n=0
    def client(self,*a,**kw):return self
    def create_schedule(self,**job):
        name=job["Name"]
        assert name not in self.jobs
        self.jobs[name]=dict(job,Arn="arn:aws:scheduler:us-east-2:000000000000:schedule/demo/"+name)
    def get_schedule(self,Name,GroupName):return self.jobs[Name]
    def delete_schedule(self,Name,GroupName):del self.jobs[Name]
    def start_instances(self,InstanceIds):
        assert len(self.jobs)==(5 if len(InstanceIds)==1 else 7)
        self.started.extend(InstanceIds)
    def get_waiter(self,*a):return self
    def wait(self,**kw):pass
    def authorize_security_group_ingress(self,GroupId,IpPermissions):
        p=IpPermissions[0]
        if p["FromPort"]==443:
            assert not any(r["FromPort"]==80 for r in self.rules.values())
        self.n+=1
        rid="sgr-%08d"%self.n
        row=dict(GroupId=GroupId,IsEgress=GroupId=="sg-22222222",SecurityGroupRuleId=rid,
                 GroupOwnerId="000000000000",IpProtocol="tcp",FromPort=p["FromPort"],ToPort=p["ToPort"])
        if "IpRanges" in p:row["CidrIpv4"]=p["IpRanges"][0]["CidrIp"]
        else:row["ReferencedGroupInfo"]=p["UserIdGroupPairs"][0]
        self.rules[rid]=row
        return dict(SecurityGroupRules=[row])
    authorize_security_group_egress=authorize_security_group_ingress
    def revoke_security_group_ingress(self,GroupId,SecurityGroupRuleIds):
        assert self.rules.pop(SecurityGroupRuleIds[0])["FromPort"]==80
    def describe_security_group_rules(self,**kw):return dict(SecurityGroupRules=list(self.rules.values()))


def observe(aws,cfg,expected,challenge,clock=time.time):
    assert sorted(aws.jobs)==sorted(cfg["schedules"])
    hosts={k:dict(v,state="running" if k in aws.started else "stopped",public="fixture") for k,v in cfg["hosts"].items()}
    return dict(observed_at=int(clock()),challenge=challenge,configuration=expected,hosts=hosts,
                rules=list(aws.rules.values()),schedules=list(aws.jobs.values()),
                free_until=cfg["expires"]+100,operator=cfg["operator"])


def test_sequence():
    hosts={"i-%08d"%i:dict(groups=[],devices={}) for i in range(5)}
    start=int(time.time())
    stop=(start//60+60)*60
    cfg=dict(account="000000000000",hosts=hosts,gateway=next(iter(hosts)),operator="demo",
             gateway_group="sg-11111111",endpoint_group="sg-22222222",schedule_group="demo",
             schedules=[],expires=stop+300)
    plan=dict(cloud=cfg,run="a"*64,role="arn:aws:iam::000000000000:role/demo-stop",
              baseline=[],baseline_pin=digest([]),stop=stop,start=start)
    with ExitStack() as patches:
        for mod in ("community_provider","community_protections","community_public_guard"):
            patches.enter_context(patch(mod+".collect",observe))
        for fault in ("cert","schedule","probe",None):
            aws=Sim()
            records={}
            def issue(*args):
                if fault=="cert":raise ValueError("certificate")
                return "a"*64
            def probe(*args):
                if fault=="schedule":
                    list(aws.jobs.values())[-1]["State"]="DISABLED"
                return fault!="probe"
            try:
                p,e=Provider(aws,plan,digest(plan),records.__setitem__).start(issue,probe)
            except ValueError:
                assert fault and len(aws.started)==1
            else:
                assert not fault and len(aws.started)==5 and len(aws.jobs)==7
                assert e["stop"]["armed"] and e["cleanup"]["armed"]
            assert not any(r["FromPort"]==80 for r in aws.rules.values())

if __name__=="__main__":
    test_sequence()
