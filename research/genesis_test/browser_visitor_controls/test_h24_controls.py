import copy,json,sys,tempfile,subprocess,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from h24_controls import *
now=int(time.time()); start=now-10; minute=now-now%60
ids=lambda prefix,c:prefix+"-"+c*17
gw,*seats=(ids("i",x) for x in "abcde")
gg,eg=ids("sg","1"),ids("sg","2")
ba,bb=ids("sgr","1"),ids("sgr","2")
w=dict(approval_comment=APPROVAL,account="123456789012",gateway=gw,validators=seats,gateway_group=gg,endpoint_group=eg,
 endpoint=ids("eice","1"),endpoint_private="10.0.0.2",gateway_private="10.0.0.3",
 start=start,hard_stop=start+7200,acme_close=minute+600,validators_stop=minute+6500//60*60,
 gateway_stop=minute+6900,readback_reserve=90,credit_bound_usd=2.0,cash_limit_cad=0,
 existing_inline_policy="scope",baseline_rule_ids={gg:[ba],eg:[bb]})
t,a=plan(w); role=f"arn:aws:iam::{t.account}:role/{ROLE}"
ep={"InstanceConnectEndpointId":t.endpoint,"State":"create-complete","PreserveClientIp":False,"SecurityGroupIds":[eg],"VpcId":"vpc-test"}
rules=[{"SecurityGroupRuleId":ba,"GroupId":gg,"IsEgress":False,"IpProtocol":"tcp","FromPort":22,"ToPort":22,"CidrIpv4":"9.9.9.9/32"},
 {"SecurityGroupRuleId":bb,"GroupId":eg,"IsEgress":True,"IpProtocol":"tcp","FromPort":22,"ToPort":22,"ReferencedGroupInfo":{"GroupId":"sg-test"}}]
r=dict(identity={"Account":t.account},freetier={"accountPlanStatus":"ACTIVE","accountPlanType":"FREE","accountPlanRemainingCredits":{"unit":"USD","amount":"100"}},
 instances={"Reservations":[{"Instances":[dict(InstanceId=x,State={"Name":"stopped"},InstanceType="t3.small",MetadataOptions={"HttpTokens":"required"},
    PrivateIpAddress=t.gateway_private,SecurityGroups=[{"GroupId":gg}],VpcId="vpc-test") for x in (gw,*seats)]}]},
 endpoint={"InstanceConnectEndpoints":[ep]},rules={"SecurityGroupRules":rules},group={"Name":GROUP,"State":"ACTIVE"},
 listed={"Schedules":[]},role={"Role":{"Arn":role,"AssumeRolePolicyDocument":{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"scheduler.amazonaws.com"},
 "Action":"sts:AssumeRole","Condition":{"StringEquals":{"aws:SourceAccount":t.account},"ArnLike":{"aws:SourceArn":f"arn:aws:scheduler:us-east-2:{t.account}:schedule-group/{GROUP}"}}}]}}},
 inline={"PolicyNames":[t.existing_inline_policy]},attached={"AttachedPolicies":[]},policy={"PolicyDocument":expected_policy(t.account,t)})
pre=copy.deepcopy(r)
assert inspect(t,a,pre,"preflight",now).startswith("NO_START")
r["listed"]["Schedules"]=[{"Name":n} for n in a]
r["schedules"]={n:dict(Name=n,GroupName=GROUP,ScheduleExpression=schedule_expression(at),ScheduleExpressionTimezone="UTC",
    State="ENABLED",FlexibleTimeWindow={"Mode":"OFF"},ActionAfterCompletion="NONE",Target=target(role,op,args)) for n,(at,op,args) in a.items()}
assert inspect(t,a,r,"armed",now).startswith("NO_START")
assert inspect(t,a,r,"closed",now).startswith("FIVE_STOPPED")
for case in ("wrong_hours","wrong_targets","late","wrong_plan","unexpected_route","wrong_payload","wrong_role","unarmed"):
    ww,rr=copy.deepcopy(w),copy.deepcopy(r);clock=now
    if case=="wrong_hours":ww["hard_stop"]+=1
    elif case=="wrong_targets":ww["validators"]=[gw,*seats[1:]]
    elif case=="late":clock=w["acme_close"]
    elif case=="wrong_plan":rr["freetier"]["accountPlanType"]="PAID"
    elif case=="unexpected_route":rr["rules"]["SecurityGroupRules"][0]["FromPort"]=1;rr["rules"]["SecurityGroupRules"][0]["ToPort"]=65535
    elif case=="wrong_payload":rr["schedules"]["stop-gateway"]["Target"]["Input"]="{}"
    elif case=="wrong_role":rr["attached"]["AttachedPolicies"]=[{"arn":"mismatched"}]
    elif case=="unarmed":rr["listed"]["Schedules"].pop()
    try:
        tt,aa=plan(ww); inspect(tt,aa,rr,"armed",clock)
    except (ValueError,KeyError):pass
    else:raise AssertionError(case)
assert len(schedules(t,a))==6 and len(routes(a,"revoke"))==4
assert {json.loads(q[q.index("--cli-input-json")+1])["IpPermissions"][0]["FromPort"] for q in routes(a,"revoke").values()}=={22,80,8443}
with tempfile.TemporaryDirectory() as directory:
    def call(phase,doc=None):
        cmd=[sys.executable,"-ISB",str(Path(__file__).with_name("h24_controls.py")),phase]
        for i,b in enumerate([w] if doc is None else [w,doc]):
            raw=canon(b).encode();p=Path(directory)/str(i);p.write_bytes(raw);p.chmod(0o600);cmd += [str(p),digest(raw)]
        return json.loads(subprocess.run(cmd,capture_output=True,check=True).stdout)
    q=call("queries"); p=call("preflight",pre);armed=call("armed",r);closed=call("closed",r);cleanup=call("cleanup")
    for data in (q,p,armed,closed,cleanup):
        assert data["rendered_only"] and "start-instances" not in canon(data)
    assert len(p["arm_argv"])==6 and len(armed["eice_only_argv"])==2
    r["gateway_ready"]={"gateway":gw,"observed_ipv4":"9.9.9.9","origin":"https://9.9.9.9:8443","verified_at":now,
       "tls_expires":now+7000,"verified_tls":True,"http80_rule_and_listener_gone":True,
       "effective_owner_fragment_cookie_controls":True,"verified_h2_read_only":True,"private_service_deadline":now+3600}
    b=call("browser",r)
    a=json.loads(b["private_browser_argv"]["close-private-8443"][-3])["IpPermissions"][0]
    assert a["FromPort"]==a["ToPort"]==8443 and a["IpRanges"]==[{"CidrIp":"0.0.0.0/0"}]
    r["gateway_ready"]["effective_owner_fragment_cookie_controls"]=False
    try:call("browser",r)
    except subprocess.CalledProcessError:pass
    else:raise AssertionError("private route rendered without owner authentication")
print("PASS: six CLI modes, nine negative cases, exact expiry/scopes, no-start command inventory; no network execution")
