"""Validate or arm the exact private AWS backup controls. Never starts EC2."""
import argparse
from datetime import datetime, timezone
import hashlib, json, os, re, subprocess, time
from pathlib import Path
from route_guard import Trial, check

REGION="us-east-2"
PREFIX="arn:aws:scheduler:::aws-sdk:ec2:"
OPS={"stopInstances":"StopInstances","revokeSecurityGroupIngress":"RevokeSecurityGroupIngress",
     "revokeSecurityGroupEgress":"RevokeSecurityGroupEgress"}

def cli(*argv):
    p=subprocess.run(["aws","--no-cli-pager","--region",REGION,*argv,"--output","json"],
                     text=True,capture_output=True,timeout=24)
    if p.returncode: raise RuntimeError(f"AWS rejected {argv[0]}:{argv[1]}")
    return json.loads(p.stdout or "{}")

def compact(o):
    return json.dumps(o,sort_keys=True,separators=(",",":"))

def schedule_expression(epoch):
    return "at("+datetime.fromtimestamp(epoch,timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")+")"

def verify_inventory(t, listed, free):
    check(free.get("accountPlanStatus")== "ACTIVE" and free.get("accountPlanType")=="FREE"
          and free.get("accountPlanRemainingCredits",{}).get("unit")=="USD"
          and float(free["accountPlanRemainingCredits"]["amount"])>=3,"Free Plan or credits not confirmed")
    data={x["InstanceId"]:x for r in listed["Reservations"] for x in r["Instances"]}
    check(set(data)==set(t.seats)|{t.gateway},"unexpected instance set")
    for x in data.values():
        check(x["State"]["Name"]=="stopped" and not x.get("PublicIpAddress")
              and not x.get("IamInstanceProfile") and x["InstanceType"]=="t3.small"
              and x["MetadataOptions"]["HttpTokens"]=="required","unexpected target condition")
    g=data[t.gateway]
    check(g["PrivateIpAddress"]==t.gateway_private and len(g["SecurityGroups"])==1
          and g["SecurityGroups"][0]["GroupId"]==t.gateway_group,"gateway binding changed")

def target(role,op,args):
    check(op in OPS,"unexpected operation")
    return dict(Arn=PREFIX+op,RoleArn=role,Input=compact(args),
                RetryPolicy={"MaximumRetryAttempts":0,"MaximumEventAgeInSeconds":60})

def verify_schedule(item,name,group,at,wanted):
    check(item["Name"]==name and item["GroupName"]==group and
          item["ScheduleExpression"]==schedule_expression(at) and
          item["ScheduleExpressionTimezone"]=="UTC" and
          item["State"]=="ENABLED" and item["FlexibleTimeWindow"]=={"Mode":"OFF"} and
          item["ActionAfterCompletion"]=="NONE" and
          item["Target"]==wanted,"scheduled control does not match expected exact payload")

def expected_policy(account,t):
    prefix=f"arn:aws:ec2:{REGION}:{account}:"
    return {"Version":"2012-10-17","Statement":[
      {"Effect":"Allow","Action":["ec2:StopInstances"],
       "Resource":sorted(prefix+"instance/"+x for x in (*t.seats,t.gateway))},
      {"Effect":"Allow","Action":["ec2:RevokeSecurityGroupIngress"],
       "Resource":prefix+"security-group/"+t.gateway_group},
      {"Effect":"Allow","Action":["ec2:RevokeSecurityGroupEgress"],
       "Resource":prefix+"security-group/"+t.endpoint_group}]}

def verify_role(t,role_name,policy_name,group):
    account=cli("sts","get-caller-identity")["Account"]
    check(bool(re.fullmatch("[0-9]{12}",account)),"invalid account")
    arn=f"arn:aws:iam::{account}:role/{role_name}"
    scope=f"arn:aws:scheduler:{REGION}:{account}:schedule-group/{group}"
    want={"Version":"2012-10-17","Statement":[{
        "Effect":"Allow","Principal":{"Service":"scheduler.amazonaws.com"},"Action":"sts:AssumeRole",
        "Condition":{"StringEquals":{"aws:SourceAccount":account},"ArnLike":{"aws:SourceArn":scope}}}]}
    r=cli("iam","get-role","--role-name",role_name)["Role"]
    check(r["Arn"]==arn and r["AssumeRolePolicyDocument"]==want,"unexpected scheduler trust")
    inline=cli("iam","list-role-policies","--role-name",role_name)["PolicyNames"]
    attached=cli("iam","list-attached-role-policies","--role-name",role_name)["AttachedPolicies"]
    check(inline==[policy_name] and attached==[],"unexpected attached or inline permissions")
    po=cli("iam","get-role-policy","--role-name",role_name,"--policy-name",policy_name)["PolicyDocument"]
    check(po==expected_policy(account,t),"role exceeds exact backup operations")
    return arn

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["describe","arm-existing-scoped-role"])
    p.add_argument("record",type=Path);p.add_argument("pin");p.add_argument("receipt",type=Path,nargs="?")
    x=p.parse_args()
    check(x.record.is_file() and not x.record.is_symlink() and x.record.stat().st_size<8192,
          "invalid exact window record")
    raw=x.record.read_bytes()
    check(hashlib.sha256(raw).hexdigest()==x.pin,"window pin mismatch")
    doc=json.loads(raw)
    check(set(doc)=={"trial","group","role","policy","active_coordinator_sha256","baseline_sha256"},"unknown window fields")
    check(all(re.fullmatch("[a-f0-9]{64}",doc[k]) for k in ("active_coordinator_sha256","baseline_sha256")),"coordinator or baseline pin missing")
    for key in ("group","role","policy"):
        check(isinstance(doc[key],str) and re.fullmatch(r"omega-00001-safari-[a-z0-9-]{5,34}",doc[key]),"nontrial resource")
    conf=dict(doc["trial"]);conf["seats"]=tuple(conf["seats"]);t=Trial(**conf);plan=t.plan()
    check(t.start<=int(time.time())<t.acme_stop-35,"outside arm window")
    verify_inventory(t,cli("ec2","describe-instances","--instance-ids",t.gateway,*t.seats),
                          cli("freetier","get-account-plan-state"))
    if x.mode=="describe":
        print("EXACT_STOP_PLAN_VALIDATED",len(plan),"NO_MUTATION");return
    check(x.receipt is not None and x.receipt.parent.is_dir() and
          not x.receipt.parent.is_symlink() and x.receipt.parent.stat().st_mode&0o077==0,"private receipt dir")
    role=verify_role(t,doc["role"],doc["policy"],doc["group"])
    group=cli("scheduler","get-schedule-group","--name",doc["group"])
    check(group["State"]=="ACTIVE" and group["Name"]==doc["group"],"unexpected scheduler group")
    check(not cli("scheduler","list-schedules","--group-name",doc["group"])["Schedules"],"group not empty")
    marker=x.receipt.with_name(x.receipt.name+".reserved")
    with marker.open("x") as f:
        f.write(x.pin+"\n");f.flush();os.fsync(f.fileno())
    # Failure leaves an explicit incomplete reservation, never authority to start.
    read={}
    order=sorted(plan,key=lambda name:(0 if name.startswith("stop-") else 1,name))
    for name in order:
        check(int(time.time())<t.acme_stop-20,"insufficient setup reserve")
        at,op,args=plan[name]
        wanted=target(role,op,args)
        cli("scheduler","create-schedule","--name",name,"--group-name",doc["group"],
            "--schedule-expression",schedule_expression(at),"--schedule-expression-timezone","UTC",
            "--flexible-time-window","Mode=OFF","--state","ENABLED","--action-after-completion","NONE",
            "--target",compact(wanted))
        receipt=cli("scheduler","get-schedule","--name",name,"--group-name",doc["group"])
        verify_schedule(receipt,name,doc["group"],at,wanted)
        read[name]=receipt
    check(int(time.time())<t.acme_stop-15,"no complete gateway setup reserve")
    with x.receipt.open("x") as f:
        f.write(compact({"window_sha256":x.pin,"checked_at":int(time.time()),"schedules":read})+"\n")
        f.flush();os.fsync(f.fileno())
    print("EXACT_SCHEDULE_PAYLOADS_READ_BACK",len(read),"NO_START")
if __name__=="__main__":
    os.umask(0o077)
    main()
