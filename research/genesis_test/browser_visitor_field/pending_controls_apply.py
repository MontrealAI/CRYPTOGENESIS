"""Pre-Start controls for exactly one original four-seat private pending recovery."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import argparse,fcntl,json,os,re,stat,subprocess,sys,time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import pending_config_assembly as m

ARNS={"stop":"arn:aws:scheduler:::aws-sdk:ec2:stopInstances",
       "cleanup":"arn:aws:scheduler:::aws-sdk:ec2:revokeSecurityGroupEgress"}
FIELDS=m.SCHEDULE_FIELDS
class Failed(RuntimeError):pass
class NotFound(Failed):pass

def aws_executor(binary,want):
    p=Path(m.path(binary))
    m.require(p.resolve()==p and p.name=="aws" and p.is_file() and os.access(p,os.X_OK)
              and m.sha(p.read_bytes())==m.pin(want),"unmeasured-host-aws-cli")
    env=os.environ|{"AWS_IGNORE_CONFIGURED_ENDPOINT_URLS":"true","AWS_PAGER":"","AWS_CLI_AUTO_PROMPT":"off"}
    for name in ("AWS_PROFILE","AWS_DEFAULT_PROFILE"):env.pop(name,None)
    def run(region,service,verb,*argv):
        r=subprocess.run([str(p),"--region",region,"--no-cli-pager","--no-cli-auto-prompt",
                          "--output","json","--cli-connect-timeout","8","--cli-read-timeout","15",
                          service,verb,*argv],stdin=subprocess.DEVNULL,capture_output=True,timeout=25,env=env)
        if r.returncode:
            if service=="scheduler" and verb=="get-schedule" and re.search(
               rb"An error occurred \(ResourceNotFoundException\) when calling the GetSchedule operation:",r.stderr):
                raise NotFound("exact schedule absent")
            raise Failed("AWS command failed or returned ambiguous result")
        return m.decode(r.stdout) if r.stdout.strip() else {}
    return run

def file_token(v):
    return m.doc(v).decode().strip()
def ts(value):
    return datetime.fromtimestamp(value,timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
def refs(row):
    return row.get("ReferencedGroupInfo",{}).get("GroupId")

class Controls:
    def __init__(self,spec,spec_sha,run,clock=time.time):
        self.s=m.shape(spec,"assembler_input aws_bin aws_sha expected controls work")
        self.raw=m.pin(spec_sha)
        self.a=deepcopy(self.s["assembler_input"])
        m.shape(self.a,"scope seats network files host broker_paths")
        self.scope=self.a["scope"]
        self.retained="retained_ingress_rule" in self.a["network"]
        self.net=m.shape(self.a["network"],"gateway endpoint vpc eice_group validator_group"+
                         (" egress_rule retained_ingress_rule" if self.retained else ""))
        self.i=[m.aws(self.a["seats"][n]["instance"],"i") for n in m.SEATS]
        self.vol=[m.aws(self.a["seats"][n]["volume"],"vol") for n in m.SEATS]
        self.gateway=m.aws(self.net["gateway"],"i")
        self.ep=m.aws(self.net["endpoint"],"eice")
        self.eg=m.aws(self.net["eice_group"],"sg")
        self.vg=m.aws(self.net["validator_group"],"sg")
        m.aws(self.net["vpc"],"vpc")
        m.require(len(set(self.i+[self.gateway]))==5 and len(set(self.vol))==4 and self.eg!=self.vg
                  and set(self.a["seats"])==set(m.SEATS),"not-original-cohort")
        self.run,self.clock=run,clock
        self.p=m.shape(self.s["expected"],"account operator_sha baseline_egress baseline_ingress")
        self.ac=m.match(self.p["account"],r"[0-9]{12}")
        for k in ("operator_sha","baseline_egress","baseline_ingress"):m.pin(self.p[k])
        self.c=m.shape(self.s["controls"],"group stop_role schedule_at"+(" " if self.retained else " cleanup_role"))
        self.group=m.match(self.c["group"],r"[A-Za-z0-9_.-]{1,64}")
        for k in (("stop_role",) if self.retained else ("stop_role","cleanup_role")):
            m.match(self.c[k],"arn:aws:iam::"+self.ac+r":role/[A-Za-z0-9+=,.@_/-]+")
        self.runid=m.pin(self.scope["run"])
        self.tag="omega-pending-"+self.runid
        self.names={k:"omega-"+self.runid[:48]+"-"+k for k in ARNS}
        cutoff=self.c["schedule_at"]
        m.require(type(cutoff) is int and cutoff%60==0 and self.scope["guest_stop"]<=cutoff
                  and self.scope["not_before"]<cutoff and cutoff+59<=self.scope["stop"],"bad-control-time")
    def now(self):return int(self.clock())
    def aws(self,service,verb,*argv):return self.run("us-east-2",service,verb,*argv)
    def auth(self,raw,wanted,cleanup=False):
        m.require(m.sha(raw)==m.pin(wanted),"bad-external-controls-authority-pin")
        d=m.shape(m.decode(raw),"schema spec_raw_sha decision not_before expires arm_exact_controls may_start")
        m.require(d["schema"]=="community-00001-controls-only/1" and d["spec_raw_sha"]==self.raw
                  and d["arm_exact_controls"] is True and d["may_start"] is False
                  and type(d["not_before"]) is type(d["expires"]) is int and
                  0<d["not_before"]<self.c["schedule_at"]<d["expires"] and d["expires"]==self.scope["stop"]
                  and (cleanup or d["not_before"]<=self.now()<self.c["schedule_at"]),"controls-not-authorized")
        m.pin(d["decision"])
    def identity(self):
        x=self.aws("sts","get-caller-identity")
        m.require(x["Account"]==self.ac and m.digest({"operator":x["Arn"]})==self.p["operator_sha"],
                  "wrong-Mac-console-identity")
        return x
    def grouprow(self):
        x=self.aws("scheduler","get-schedule-group","--name",self.group)
        arn="arn:aws:scheduler:us-east-2:"+self.ac+":schedule-group/"+self.group
        m.require(x["Name"]==self.group and x["Arn"]==arn and x["State"]=="ACTIVE","wrong-existing-group")
    def schedule_expected(self,kind,rule):
        inp={"InstanceIds":self.i} if kind=="stop" else {"GroupId":self.eg,"SecurityGroupRuleIds":[m.aws(rule,"sgr")]}
        return dict(Name=self.names[kind],GroupName=self.group,ScheduleExpression="at("+ts(self.c["schedule_at"])+")",
                    ScheduleExpressionTimezone="UTC",State="ENABLED",ActionAfterCompletion="NONE",
                    FlexibleTimeWindow={"Mode":"OFF"},Target=dict(Arn=ARNS[kind],RoleArn=self.c[kind+"_role"],
                    RetryPolicy={"MaximumEventAgeInSeconds":60,"MaximumRetryAttempts":0},Input=file_token(inp)),
                    Description=self.tag+"-"+kind)
    def read_schedule(self,k,rule=None):
        try:x=self.aws("scheduler","get-schedule","--group-name",self.group,"--name",self.names[k])
        except NotFound:return None
        m.require(rule is not None or k=="stop","cleanup-target-id-not-proven")
        expected=self.schedule_expected(k,rule)
        arn="arn:aws:scheduler:us-east-2:"+self.ac+":schedule/"+self.group+"/"+self.names[k]
        m.require(x["Arn"]==arn and all(x[field]==v for field,v in expected.items()),"schedule-not-exactly-owned")
        return x
    def rule_shape(self,r):
        return (r["GroupId"]==self.eg and r["IsEgress"] is True and r["IpProtocol"]=="tcp"
                and r["FromPort"]==r["ToPort"]==22 and refs(r)==self.vg
                and not (set(r)&{"CidrIpv4","CidrIpv6","PrefixListId"}))
    def rule_rows(self,allow):
        eg=self.aws("ec2","describe-security-group-rules","--filters","Name=group-id,Values="+self.eg)
        ig=self.aws("ec2","describe-security-group-rules","--filters","Name=group-id,Values="+self.vg)
        if self.retained:
            for rows,k in ((eg["SecurityGroupRules"],"baseline_egress"),(ig["SecurityGroupRules"],"baseline_ingress")):
                m.require(len(rows)==len({r["SecurityGroupRuleId"] for r in rows}) and
                          m.digest(sorted(rows,key=lambda r:r["SecurityGroupRuleId"]))==self.p[k],
                          "retained-private-baseline-changed")
            rule=m.aws(self.net["egress_rule"],"sgr")
            found=[r for r in eg["SecurityGroupRules"] if r["SecurityGroupRuleId"]==rule]
            m.require(len(found)==1 and self.rule_shape(found[0]),"retained-egress-differs")
            return eg,ig,rule
        cur=[r for r in eg["SecurityGroupRules"] if r.get("Description")==self.tag]
        b=[r for r in eg["SecurityGroupRules"] if r.get("Description")!=self.tag]
        for rows,pin in ((b,self.p["baseline_egress"]),(ig["SecurityGroupRules"],self.p["baseline_ingress"])):
            m.require(type(rows) is list and len({r["SecurityGroupRuleId"] for r in rows})==len(rows)
                      and m.digest(sorted(rows,key=lambda r:r["SecurityGroupRuleId"]))==pin,"baseline-rules-changed")
        m.require(not any(self.rule_shape(r) for r in b) and
                  (not cur or allow and len(cur)==1 and self.rule_shape(cur[0])),"cross-run-or-ambiguous-egress")
        return eg,ig,(m.aws(cur[0]["SecurityGroupRuleId"],"sgr") if cur else None)
    def collect(self,arm=False):
        x=dict(identity=self.identity())
        self.grouprow()
        x["free"]=self.run("us-east-1","freetier","get-account-plan-state")
        x["instances"]=self.aws("ec2","describe-instances","--instance-ids",*self.i,self.gateway)
        x["volumes"]=self.aws("ec2","describe-volumes","--volume-ids",*self.vol)
        x["endpoint"]=self.aws("ec2","describe-instance-connect-endpoints","--instance-connect-endpoint-ids",self.ep)
        x["egress"],x["ingress"],rule=self.rule_rows(arm)
        q=deepcopy(self.a)
        q["scope"]["observed_at"]=self.now()
        if self.retained:
            # Check both exact names are absent before arming; no cleanup
            # schedule may coexist with this route mode.
            for kind in ("cleanup",) if arm else ("cleanup","stop"):
                try:self.aws("scheduler","get-schedule","--group-name",self.group,"--name",self.names[kind])
                except NotFound:pass
                else:raise Failed("existing-schedule-name-may-not-be-reused")
            current=self.read_schedule("stop") if arm else self.schedule_expected("stop",None)
            m.require(current is not None,"missing-independent-four-STOP")
            x["stop"],x["cleanup"]=[current],[]
        elif not arm:
            # Shape-only throwaway readback used to validate the original
            # AWS/account/H2 mapping. No fake ID leaves preview.
            m.require(rule is None,"existing-trial-egress")
            for kind in ARNS:
                try:self.aws("scheduler","get-schedule","--group-name",self.group,"--name",self.names[kind])
                except NotFound:pass
                else:raise Failed("existing-schedule-name-may-not-be-reused")
            rule="sgr-00000000"
            m.require(rule not in {r["SecurityGroupRuleId"] for r in x["egress"]["SecurityGroupRules"]},"placeholder-conflict")
            x["egress"]["SecurityGroupRules"].append(dict(SecurityGroupRuleId=rule,GroupId=self.eg,IsEgress=True,
                IpProtocol="tcp",FromPort=22,ToPort=22,ReferencedGroupInfo={"GroupId":self.vg},Description=self.tag))
            for kind in ARNS:x[kind]=[self.schedule_expected(kind,rule)]
        else:
            m.require(rule is not None,"exact-trial-egress-missing")
            for kind in ARNS:
                current=self.read_schedule(kind,rule)
                m.require(current is not None,"missing-control")
                x[kind]=[current]
        q["network"]["egress_rule"]=rule
        q["aws_raw"]=x
        pinned=m.assemble(q) # genuine armed plan is available only after exact live readback
        return q,pinned
    def create_schedule(self,k,rule=None):
        m.require(not self.retained or k=="stop","retained-route-cannot-schedule-revoke")
        fields=self.schedule_expected(k,rule)
        fields["ClientToken"]=m.digest({"spec":self.raw,"operation":"create","control":k})
        got=self.aws("scheduler","create-schedule","--cli-input-json",file_token(fields))
        want="arn:aws:scheduler:us-east-2:"+self.ac+":schedule/"+self.group+"/"+self.names[k]
        m.require(got["ScheduleArn"]==want and self.read_schedule(k,rule) is not None,"schedule-create-unverified")
    def create_rule(self,record):
        m.require(not self.retained,"retained-route-cannot-create-egress")
        request=dict(GroupId=self.eg,IpPermissions=[dict(IpProtocol="tcp",FromPort=22,ToPort=22,
            UserIdGroupPairs=[dict(GroupId=self.vg,Description=self.tag)])])
        got=self.aws("ec2","authorize-security-group-egress","--cli-input-json",file_token(request))
        rows=got["SecurityGroupRules"]
        m.require(type(rows) is list and len(rows)==1 and self.rule_shape(rows[0]),"rule-create-unverified")
        rule=m.aws(rows[0]["SecurityGroupRuleId"],"sgr")
        record(rule)  # Retain exact AWS-returned ID before eventual-consistency readback.
        m.require(self.rule_rows(True)[2]==rule,"rule-readback-disagrees")
        return rule
    def stopped(self):
        x=self.aws("ec2","describe-instances","--instance-ids",*self.i,self.gateway)
        m.require(all(x_["OwnerId"]==self.ac for x_ in x["Reservations"]),"wrong-original-account")
        y=[i for a in x["Reservations"] for i in a["Instances"]]
        m.require(len(y)==5 and {i["InstanceId"] for i in y}==set(self.i+[self.gateway])
                  and all(i["State"]["Name"]=="stopped" for i in y),"leave-STOP-armed-originals-not-stopped")
    def close(self,claimed_rule=None,record=None):
        self.identity()
        self.stopped()
        _,_,observed=self.rule_rows(True)
        if self.retained:
            # If an unexpected cleanup schedule exists, do not accept
            # ownership or send any network mutations.
            try:self.aws("scheduler","get-schedule","--group-name",self.group,"--name",self.names["cleanup"])
            except NotFound:pass
            else:raise Failed("unowned-cleanup-schedule")
            m.require(claimed_rule is None,"baseline-rule-can-never-be-claimed")
            q=self.read_schedule("stop")
            if q is not None:
                self.stopped()
                self.aws("scheduler","delete-schedule","--group-name",self.group,"--name",self.names["stop"],
                         "--client-token",m.digest({"spec":self.raw,"operation":"close","control":"stop"}))
            self.stopped()
            m.require(self.read_schedule("stop") is None and self.rule_rows(False)[2]==observed,"retained-closeout-mismatch")
            return
        m.require(not (claimed_rule and observed and claimed_rule!=observed),"cleanup-rule-id-conflict")
        # Verify current scheduler scope before touching the exact live rule.
        # Durable rule ID lets a second cleanup verify a still-present schedule
        # if process stopped after successful revocation.
        rule=claimed_rule or observed
        if observed and record is not None:record(observed)
        all_s={k:self.read_schedule(k,rule) for k in ARNS}
        if observed:
            value=self.aws("ec2","revoke-security-group-egress","--group-id",self.eg,
                           "--security-group-rule-ids",observed)
            m.require(value.get("Return") is True and self.rule_rows(True)[2] is None,"egress-revocation-unverified")
        for k in ("cleanup","stop"):
            self.stopped()
            if all_s[k] is None:continue
            m.require(self.read_schedule(k,rule)==all_s[k],"schedule-changed-before-delete")
            self.aws("scheduler","delete-schedule","--group-name",self.group,"--name",self.names[k],
                     "--client-token",m.digest({"spec":self.raw,"operation":"close","control":k}))
            m.require(self.read_schedule(k,rule) is None,"schedule-deletion-unverified")
        self.stopped()
        m.require(self.rule_rows(False)[2] is None,"closeout-not-exact")
    def arm(self,writer):
        self.collect()
        writer.claim()
        try:
            self.create_schedule("stop")
            if not self.retained:
                rule=self.create_rule(writer.rule)
                self.create_schedule("cleanup",rule)
            spec,plan=self.collect(True)
            writer.output(spec)
            return plan["plan_sha"]
        except BaseException:
            self.close(writer.current(),writer.rule)
            raise

class Work:
    def __init__(self,pin,path):
        self.d=Path(m.path(path))
        s=self.d.lstat()
        m.require(not self.d.is_relative_to("/run") and self.d.resolve()==self.d and stat.S_ISDIR(s.st_mode)
                  and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700,"unsafe-private-work")
        self.pin=pin
        self.fd=os.open(self.d,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        m.require((s.st_dev,s.st_ino)==(os.fstat(self.fd).st_dev,os.fstat(self.fd).st_ino),"work-dir-changed")
        fcntl.flock(self.fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def put(self,name,raw):
        f=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=self.fd)
        with os.fdopen(f,"wb") as w:w.write(raw);w.flush();os.fsync(w.fileno())
        os.fsync(self.fd)
    def get(self,name):
        try:f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=self.fd)
        except FileNotFoundError:return None
        with os.fdopen(f,"rb") as r:
            s=os.fstat(r.fileno())
            m.require(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid()
                      and stat.S_IMODE(s.st_mode)==0o600 and s.st_size<=1024,"unsafe-controls-journal")
            return r.read(1025)
    def claim(self):self.put("controls.claim",m.doc({"spec_raw_sha":self.pin}))
    def check(self):
        m.require(self.get("controls.claim")==m.doc({"spec_raw_sha":self.pin}),"no-owned-controls-claim")
    def rule(self,rule):
        record=m.doc({"rule":m.aws(rule,"sgr")})
        old=self.get("owned-egress.json")
        if old is None:self.put("owned-egress.json",record)
        else:m.require(old==record,"recorded-egress-changed")
    def current(self):
        x=self.get("owned-egress.json")
        return None if x is None else m.aws(m.shape(m.decode(x),"rule")["rule"],"sgr")
    def output(self,spec):self.put("assembler-input.json",m.doc(spec))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("preview","arm","cleanup"))
    p.add_argument("--input",required=True,type=Path);p.add_argument("--input-sha",required=True)
    p.add_argument("--authority",type=Path);p.add_argument("--authority-sha")
    a=p.parse_args()
    try:
        s=m.decode(m.read_private(a.input,a.input_sha))
        c=Controls(s,a.input_sha,aws_executor(s["aws_bin"],s["aws_sha"]))
        if a.mode=="preview":
            m.require(a.authority is None and a.authority_sha is None,"preview-needs-no-authority")
            c.collect()
            print("PASS: stopped original cohort; prior controls absent; nothing armed")
            return
        c.auth(m.read_private(a.authority,a.authority_sha),a.authority_sha,cleanup=a.mode=="cleanup")
        w=Work(a.input_sha,s["work"])
        try:
            if a.mode=="arm":
                print(c.arm(w))
                print(m.sha((Path(s["work"])/"assembler-input.json").read_bytes()))
            else:
                w.check()
                c.close(w.current(),w.rule)
                print("PASS: exact trial STOP cleared; baseline route unchanged; original cohort remains stopped"
                      if c.retained else "PASS: exact trial controls gone; original cohort remains stopped")
        finally:os.close(w.fd)
    except BaseException as exc:
        if isinstance(exc,SystemExit):raise
        raise SystemExit("HOLD: exact control assembly or closeout failed; inspect existing STOP before any action") from None
if __name__=="__main__":main()
