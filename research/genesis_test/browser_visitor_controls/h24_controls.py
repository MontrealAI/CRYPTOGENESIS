"""Source-only H2→H4 safety control renderer. Never makes AWS/SSH calls."""
import argparse, hashlib, ipaddress, json, os, re, stat, sys, time
from pathlib import Path
from types import SimpleNamespace
lib=Path(__file__).resolve().parent/"operational-code-r7"
for n,pin in {"arm_exact.py":"a3a066670687b01db76977b6de552420323200843fff83cd77e906246e9ae91d",
"route_guard.py":"8eaf65912316b33b6f7aaed1a244e04d41f6ffe0aaee5490594d5d226bfea904",
"stop_timing.py":"600417629b401aa793712b07acd921fd27c83e77f392e1337b8a0b01226dbe21"}.items():
    if hashlib.sha256((lib/n).read_bytes()).hexdigest()!=pin:raise SystemExit("R7 input changed")
sys.path.insert(0,str(lib))
from arm_exact import expected_policy,verify_schedule,schedule_expression,target
from route_guard import perm,check,ipv4
GROUP="omega-00001-safari-field01"
ROLE=GROUP+"-stop"
APPROVAL="7922752317"
AWS=["aws","--no-cli-pager","--region","us-east-2"]
MAX=7200
JITTER=59
OPS={"revokeSecurityGroupIngress":"ingress","revokeSecurityGroupEgress":"egress"}
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"))
def match(p,x):return type(x) is str and re.fullmatch(p,x)
def digest(x):return hashlib.sha256(x).hexdigest()
def pinned(f,pin):
    with os.fdopen(os.open(f,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as f:
        s=os.fstat(f.fileno());raw=f.read(262145)
        check(stat.S_ISREG(s.st_mode) and s.st_mode&0o077==0 and 0<len(raw)<=262144 and digest(raw)==pin,"invalid independent pin")
    return json.loads(raw)
def plan(d):
    check(set(d)=={"approval_comment","account","gateway","validators","gateway_group","endpoint_group",
       "endpoint","endpoint_private","gateway_private","start","hard_stop",
       "acme_close","validators_stop","gateway_stop","readback_reserve","credit_bound_usd",
       "cash_limit_cad","existing_inline_policy","baseline_rule_ids"},"unknown window fields")
    t=SimpleNamespace(seats=tuple(d["validators"]),**d)
    check(t.approval_comment==APPROVAL and match("[0-9]{12}",t.account) and t.cash_limit_cad==0
          and type(t.credit_bound_usd) in (int,float) and 0<t.credit_bound_usd<1e6,"wrong approval/cost scope")
    check(len(set(t.seats))==len(t.seats)==4 and t.gateway not in t.seats and
        all(match("i-[a-f0-9]{17}",x) for x in (*t.seats,t.gateway)),"wrong five hosts")
    check(t.gateway_group!=t.endpoint_group and all(match("sg-[a-f0-9]{17}",x) for x in (t.gateway_group,t.endpoint_group))
       and match("eice-[a-f0-9]{17}",t.endpoint) and match("[0-9A-Za-z+=,.@_-]{1,128}",t.existing_inline_policy),"invalid scoped bindings")
    check(all(type(x) is int for x in (t.start,t.hard_stop,t.acme_close,t.validators_stop,t.gateway_stop,t.readback_reserve))
       and t.start>1700000000 and t.start<t.acme_close<t.validators_stop<=t.gateway_stop
       and t.hard_stop<=t.start+MAX and t.readback_reserve>0
       and t.gateway_stop+JITTER+t.readback_reserve<=t.hard_stop
       and all(x%60==0 for x in (t.acme_close,t.validators_stop,t.gateway_stop)),"invalid independent cutoff")
    g=ipv4(t.gateway_private,False);e=ipv4(t.endpoint_private,False)
    check(g!=e and set(t.baseline_rule_ids)=={t.gateway_group,t.endpoint_group}
       and all(isinstance(x,list) and x==sorted(set(x)) and x and all(match("sgr-[a-f0-9]{17}",v) for v in x)
               for x in t.baseline_rule_ids.values()),"missing exact prior baseline")
    def rule(at,op,group,port,cidr):return (at,op,{"GroupId":group,"IpPermissions":perm(port,cidr)})
    a={"stop-validators":(t.validators_stop,"stopInstances",{"InstanceIds":sorted(t.seats)}),
       "stop-gateway":(t.gateway_stop,"stopInstances",{"InstanceIds":[t.gateway]}),
       "close-acme":rule(t.acme_close,"revokeSecurityGroupIngress",t.gateway_group,80,"0.0.0.0/0"),
       "close-gateway-ssh":rule(t.gateway_stop,"revokeSecurityGroupIngress",t.gateway_group,22,e),
       "close-endpoint-egress":rule(t.gateway_stop,"revokeSecurityGroupEgress",t.endpoint_group,22,g)}
    a["close-private-8443"]=rule(t.gateway_stop,"revokeSecurityGroupIngress",t.gateway_group,8443,"0.0.0.0/0")
    return t,a
def argv(*args):return AWS+list(args)+["--output","json"]
def query(t,a):
    return {"identity":argv("sts","get-caller-identity"),
    "freetier":argv("freetier","get-account-plan-state"),"instances":argv("ec2","describe-instances","--instance-ids",t.gateway,*t.seats),
    "endpoint":argv("ec2","describe-instance-connect-endpoints","--instance-connect-endpoint-ids",t.endpoint),
    "rules":argv("ec2","describe-security-group-rules","--filters","Name=group-id,Values="+t.gateway_group+","+t.endpoint_group),
    "group":argv("scheduler","get-schedule-group","--name",GROUP),"listed":argv("scheduler","list-schedules","--group-name",GROUP),
    "role":argv("iam","get-role","--role-name",ROLE),"inline":argv("iam","list-role-policies","--role-name",ROLE),
    "attached":argv("iam","list-attached-role-policies","--role-name",ROLE),
    "policy":argv("iam","get-role-policy","--role-name",ROLE,"--policy-name",t.existing_inline_policy)}
def schedules(t,a):
    role=f"arn:aws:iam::{t.account}:role/{ROLE}"
    return {n:argv("scheduler","create-schedule","--name",n,"--group-name",GROUP,
       "--schedule-expression",schedule_expression(at),"--schedule-expression-timezone","UTC",
       "--flexible-time-window","Mode=OFF","--state","ENABLED","--action-after-completion","NONE",
       "--target",canon(target(role,op,args))) for n,(at,op,args) in a.items()}
def read_schedules(a):
    return {n:argv("scheduler","get-schedule","--group-name",GROUP,"--name",n) for n in a}
def ruleset(t,a,raw):
    rows=raw["SecurityGroupRules"]; ids={g:sorted(r["SecurityGroupRuleId"] for r in rows if r["GroupId"]==g) for g in t.baseline_rule_ids}
    check(ids==t.baseline_rule_ids and sum(map(len,ids.values()))==len(rows),"baseline IDs drift or temporary routes remain")
    for _,op,args in a.values():
        if op not in OPS:continue
        q=args["IpPermissions"][0];cidr=q["IpRanges"][0]["CidrIp"];p=q["FromPort"];egress=OPS[op]=="egress"
        for r in rows:
            if r["GroupId"]!=args["GroupId"] or r["IsEgress"]!=egress:continue
            overlap_port=r["IpProtocol"]=="-1" or (r["IpProtocol"]=="tcp" and r["FromPort"]<=p<=r["ToPort"])
            overlap_addr="CidrIpv4" in r and ipaddress.ip_network(cidr).overlaps(ipaddress.ip_network(r["CidrIpv4"]))
            if not egress and p==8443:
                check(not overlap_port,"baseline already permits private link listener traffic")
            if not egress and p==80:
                check(not overlap_port,"baseline already permits challenge port")
            check(not (overlap_port and overlap_addr),"baseline overlaps temporary IPv4 scope")
def inspect(t,a,r,phase,now):
    check(r["identity"]["Account"]==t.account,"wrong account")
    inventory={i["InstanceId"]:i for reservation in r["instances"]["Reservations"] for i in reservation["Instances"]}
    check(set(inventory)=={*t.seats,t.gateway} and all(i["State"]["Name"]=="stopped" and not i.get("PublicIpAddress")
      and not i.get("IamInstanceProfile") and i["InstanceType"]=="t3.small" and i["MetadataOptions"]["HttpTokens"]=="required" for i in inventory.values()),"existing five are not all stopped or bindings changed")
    gw=inventory[t.gateway]
    check(gw["PrivateIpAddress"]==t.gateway_private and [g["GroupId"] for g in gw["SecurityGroups"]]==[t.gateway_group],"gateway binding changed")
    ruleset(t,a,r["rules"])
    if phase=="closed":
        check(t.start<=now<=t.hard_stop,"closeout outside authorized window")
        return "FIVE_STOPPED_EXACT_BASELINE_MATCH"
    free=r["freetier"];credit=free["accountPlanRemainingCredits"]
    check(free["accountPlanStatus"]=="ACTIVE" and free["accountPlanType"]=="FREE" and credit["unit"]=="USD"
       and float(credit["amount"])>=t.credit_bound_usd,"Free Plan / measured credit bound not covered")
    ep,=r["endpoint"]["InstanceConnectEndpoints"]
    check(ep["InstanceConnectEndpointId"]==t.endpoint and ep["State"]=="create-complete"
      and ep["PreserveClientIp"] is False and ep["SecurityGroupIds"]==[t.endpoint_group] and ep["VpcId"]==gw["VpcId"],"endpoint transport changed")
    role=f"arn:aws:iam::{t.account}:role/{ROLE}"
    trust={"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"scheduler.amazonaws.com"},
      "Action":"sts:AssumeRole","Condition":{"StringEquals":{"aws:SourceAccount":t.account},
      "ArnLike":{"aws:SourceArn":f"arn:aws:scheduler:us-east-2:{t.account}:schedule-group/{GROUP}"}}}]}
    check(r["role"]["Role"]["Arn"]==role and r["role"]["Role"]["AssumeRolePolicyDocument"]==trust
      and r["inline"]["PolicyNames"]==[t.existing_inline_policy] and r["attached"]["AttachedPolicies"]==[]
      and r["policy"]["PolicyDocument"]==expected_policy(t.account,t) and r["group"]["Name"]==GROUP and r["group"]["State"]=="ACTIVE","STOP authority differs")
    check(now<t.acme_close,"setup cutoff passed")
    listing={s["Name"] for s in r["listed"]["Schedules"]}
    if phase=="preflight":
        check(not listing,"staged schedules are not empty; reconcile rather than duplicate")
        return "NO_START_FIVE_STOPPED_EXACT_BASELINE_EXISTING_STOP_ROLE"
    verify_armed(t,a,r,now)
    return "NO_START_INDEPENDENT_STOP_AND_CLEANUP_SCHEDULES_VERIFIED"
def verify_armed(t,a,r,now):
    check(t.start<=now<t.gateway_stop and len(r["listed"]["Schedules"])==len(a)
       and {s["Name"] for s in r["listed"]["Schedules"]}==set(a)
       and set(r["schedules"])==set(a),"independent armed inventory incomplete")
    role=f"arn:aws:iam::{t.account}:role/{ROLE}"
    for n,(at,op,args) in a.items():verify_schedule(r["schedules"][n],n,GROUP,at,target(role,op,args))
def browser(t,a,r,now):
    verify_armed(t,a,r,now)
    observed=r["gateway_ready"]
    public=str(ipaddress.IPv4Address(observed["observed_ipv4"]))
    check(set(observed)=={"gateway","observed_ipv4","origin","verified_at","tls_expires",
         "verified_tls","http80_rule_and_listener_gone","effective_owner_fragment_cookie_controls",
         "verified_h2_read_only","private_service_deadline"}
      and observed["gateway"]==t.gateway and ipaddress.IPv4Address(public).is_global
      and observed["origin"]==f"https://{public}:8443"
      and all(type(observed[k]) is int for k in ("verified_at","tls_expires","private_service_deadline"))
      and t.start<=observed["verified_at"]<=now<observed["private_service_deadline"]<t.gateway_stop
      and observed["tls_expires"]>=observed["private_service_deadline"]
      and all(observed[k] is True for k in ("verified_tls","http80_rule_and_listener_gone",
        "effective_owner_fragment_cookie_controls","verified_h2_read_only")),"private browser gate not observed")
    return routes(a,"browser")
def routes(a,mode):
    prefixes={"eice":("close-gateway-ssh","close-endpoint-egress"),"acme":("close-acme",),
      "browser":("close-private-8443",),"revoke":tuple(n for n in a if a[n][1] in OPS)}
    return {n:argv("ec2",("revoke" if mode=="revoke" else "authorize")+"-security-group-"+OPS[a[n][1]],
       "--cli-input-json",canon(a[n][2])) for n in prefixes[mode]}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=("queries","preflight","armed","closed","cleanup","browser"))
    p.add_argument("window");p.add_argument("window_sha");p.add_argument("evidence",nargs="?");p.add_argument("evidence_sha",nargs="?")
    x=p.parse_args();t,a=plan(pinned(x.window,x.window_sha)); now=int(time.time())
    out={"rendered_only":True,"observed_at":now}
    if x.phase=="queries":out["read_only_argv"]=query(t,a);out["read_each_schedule_argv"]=read_schedules(a)
    elif x.phase=="cleanup":out["exact_revoke_argv"]=routes(a,"revoke")
    else:
      e=pinned(x.evidence,x.evidence_sha)
      if x.phase=="browser":out["private_browser_argv"]=browser(t,a,e,now);print(canon(out));return
      out["result"]=inspect(t,a,e,x.phase,now)
      if x.phase=="preflight":out["arm_argv"]=schedules(t,a);out["read_each_schedule_argv"]=read_schedules(a)
      if x.phase=="armed":out["eice_only_argv"]=routes(a,"eice");out["acme_argv_after_pinned_ssh"]=routes(a,"acme")
    print(canon(out))
if __name__=="__main__":
    try:main()
    except (ValueError,TypeError,KeyError,OSError,AttributeError):
        raise SystemExit("HOLD: pinned inputs, scope, schedule, bindings or accounting failed")
