"""Concrete adapter for existing AWS EICE routes. No resource creation.

Import/call only from the #317 externally authorized operator on the verified
Mac Studio route. Test via injected AWS/SSH executors; no CLI executable in
this module can be selected by a plan, command line, or provider API response.
"""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime,timezone
from hashlib import sha256
from hmac import compare_digest
from pathlib import Path
import base64,json,os,re,shlex,stat,subprocess,time

from pending_eice_operator import SEATS,digest,exact,inspect_plan,need,pin
from pending_remote import Frames,RemoteSeat

STOP_ARN="arn:aws:scheduler:::aws-sdk:ec2:stopInstances"
CLEAN_ARN="arn:aws:scheduler:::aws-sdk:ec2:revokeSecurityGroupEgress"
SSHBIN="/usr/bin/ssh"
GUEST_ENTRY="/opt/sovereign/pending-recovery-guest"
SAFE_AWS_ENV={"AWS_IGNORE_CONFIGURED_ENDPOINT_URLS":"true","AWS_PAGER":"","AWS_CLI_AUTO_PROMPT":"off"}
# Existing Mac operator AWS CLI path is verified separately, not selected
# from any mode switch, provider evidence, plan or user-supplied argv.
REGION="us-east-2"
NAME=r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}"

def ident(pattern,s):
    need(type(s) is str and re.fullmatch(pattern,s) is not None,"invalid-provider-identifier")
    return s

def rid(kind,x):
    return ident(kind+r"-[0-9a-f]{8}(?:[0-9a-f]{9})?",x)

def binding_hash(k,v):
    return digest({k:v})

def ssh_fingerprint(public_key):
    kind,part=public_key.split(" ")
    need(kind=="ssh-ed25519","unqualified-host-key-type")
    decoded=base64.b64decode(part,validate=True)
    # Native OpenSSH wire must contain exactly the well-known Ed25519 public-key shape.
    need(len(decoded)==51 and decoded[:19]==b"\0\0\0\x0bssh-ed25519\0\0\0\x20","invalid-host-key-wire")
    return sha256(decoded).hexdigest()

def run_json(argv,timeout):
    env=os.environ|SAFE_AWS_ENV
    if "--profile" not in argv:
        # Console-provided current role. Do not inherit a named-profile switch.
        env.pop("AWS_PROFILE",None);env.pop("AWS_DEFAULT_PROFILE",None)
    p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=timeout,env=env)
    return json.loads(p.stdout)

def launch_ssh(argv):
    return subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)

def read_verified_config(private_config,plan):
    inspect_plan(plan)
    p=deepcopy(private_config)
    retained="retained_route" in plan
    exact(p,("account","operator_identity","region","profile","gateway","seats","endpoint",
             "vpc","eice_group","validator_group","stop","cleanup","rules","coverage_pin","known_hosts","identity_file")
          +(("retained_route",) if retained else ()),"bad-EICE-config")
    ident(r"[0-9]{12}",p["account"]); rid("i",p["gateway"])
    if p["profile"] is not None:ident(NAME,p["profile"])
    rid("eice",p["endpoint"]);rid("vpc",p["vpc"]);rid("sg",p["eice_group"]);rid("sg",p["validator_group"]);
    need(p["eice_group"]!=p["validator_group"],"EICE-source-and-validator-destination-must-differ")
    need(p["region"]==REGION and pin(p["coverage_pin"]) and pin(p["operator_identity"])
         and binding_hash("host",p["gateway"])==plan["gateway"],"EICE-account-region-or-gateway")
    exact(p["seats"],SEATS,"bad-four-EICE-config")
    for n,row in p["seats"].items():
        exact(row,("instance","volume","device_name","host_key"),"bad-EICE-seat-config")
        rid("i",row["instance"]);rid("vol",row["volume"])
        ident(r"/dev/[A-Za-z0-9]{2,24}",row["device_name"])
        expected=plan["seats"][n]
        need(binding_hash("host",row["instance"])==expected["host"] and
             binding_hash("volume",row["volume"])==expected["volume"] and
             ssh_fingerprint(row["host_key"])==expected["host_fingerprint"],"EICE-seat-mapping-not-authorized")
    for names,kind in ([(p["stop"],"stop")] if retained else [(p["stop"],"stop"),(p["cleanup"],"cleanup")]):
        need(type(names) is list and bool(names),"empty-Scheduler-scope")
        used=set()
        for row in names:
            exact(row,("group","name","pin"),"bad-Scheduler-input")
            ident(NAME,row["group"]);ident(NAME,row["name"])
            key=(row["group"],row["name"])
            need(pin(row["pin"]) and key not in used,"unqualified-schedule")
            used.add(key)
        need(digest(names)==plan[kind+"_control"],"schedule-set-not-authorized")
    if retained:
        need(p["rules"]=={} and p["cleanup"]==[],"retained-route-is-immutable")
        q=exact(p["retained_route"],("endpoint","eice_group","validator_group","egress_id","ingress_id",
               "egress_sha","ingress_sha","egress_group_sha","ingress_group_sha"),"retained-route-shape")
        need(all(q[k]==p[k] for k in ("endpoint","eice_group","validator_group"))
             and q["egress_id"]!=q["ingress_id"] and digest(q)==plan["retained_route"],
             "retained-route-approval-disagrees")
        for k in ("egress_id","ingress_id"):rid("sgr",q[k])
        need(all(pin(q[k]) for k in ("egress_sha","ingress_sha","egress_group_sha","ingress_group_sha")),
             "retained-route-rule-pin")
        return p
    need(type(p["rules"]) is dict and set(p["rules"])=={p["eice_group"]},
         "temporary-rule-must-be-in-exact-EICE-endpoint-group")
    rules=p["rules"][p["eice_group"]]
    need(type(rules) is dict and len(rules)==1,"require-one-temporary-EICE-egress-rule")
    for rule,d in rules.items():
        rid("sgr",rule);need(pin(d),"bad-rule-readback-pin")
    need(len(p["cleanup"])==1,"require-one-scheduled-EICE-rule-removal")
    stop_keys={(x["group"],x["name"]) for x in p["stop"]}
    need((p["cleanup"][0]["group"],p["cleanup"][0]["name"]) not in stop_keys,
         "STOP-and-EICE-egress-cleanup-must-be-separate-schedules")
    return p

class AwsEice:
    def __init__(self,plan,private_config,aws_bin,*,private_config_sha,coverage_verified,
                 authenticated_observer,scoped_mutation_proof,verify_mutation_proof,
                 argv_json=run_json,spawn=launch_ssh,clock=time.time,sleep=time.sleep):
        self.plan=deepcopy(plan)
        need(pin(private_config_sha) and digest(private_config)==private_config_sha,
             "private-provider-config-not-independently-pinned")
        self.p=read_verified_config(private_config,self.plan)
        self.aws=Path(aws_bin)
        need(self.aws.is_absolute() and self.aws.name=="aws","unsafe-AWS-executable")
        self.json,self.spawn,self.clock,self.sleep=argv_json,spawn,clock,sleep
        self.coverage,self.observer=coverage_verified,authenticated_observer
        self.scope_proof,self.verify_mutation=scoped_mutation_proof,verify_mutation_proof
        self._mutations_started=False
        self._controls=None
        self.progress=lambda phase,seat=None:None
    def _note(self,phase):
        try:self.progress(phase)
        except Exception:pass
    def _base(self):
        profile=[] if self.p["profile"] is None else ["--profile",self.p["profile"]]
        return [str(self.aws),*profile,"--region",REGION,"--no-cli-pager","--no-cli-auto-prompt"]
    def _aws(self,verb,*args):
        # Bounded CLI read/connect even if independent automatic STOP handles
        # a wedged supervisor. These are transport timeouts, not a trial limit.
        return self.json([*self._base(),"--output","json","--cli-connect-timeout","8",
                          "--cli-read-timeout","15",*verb,*args],20)
    def _exact(self,plan):
        need(digest(plan)==digest(self.plan),"cloud-operation-outside-exact-plan")
    def _mutating(self):
        need(type(self.scope_proof) is bytes and bool(self.scope_proof)
             and self.verify_mutation(self.scope_proof)==digest(self.plan),"provider-scope-not-authorized")
    def _identity(self):
        a=self._aws(("sts","get-caller-identity"))
        need(a["Account"]==self.p["account"] and
             binding_hash("operator",a["Arn"])==self.p["operator_identity"],"wrong-Mac-AWS-identity")
    def _context(self):
        self._identity()
        eps=self._aws(("ec2","describe-instance-connect-endpoints"),"--instance-connect-endpoint-ids",self.p["endpoint"])
        q=eps["InstanceConnectEndpoints"]
        need(len(q)==1 and q[0]["InstanceConnectEndpointId"]==self.p["endpoint"]
             and q[0]["VpcId"]==self.p["vpc"] and q[0]["State"]=="create-complete"
             and q[0]["OwnerId"]==self.p["account"] and q[0].get("PreserveClientIp") is False
             and q[0]["SecurityGroupIds"]==[self.p["eice_group"]],
             "unqualified-EICE-endpoint")
    def _instance_ids(self):
        return [self.p["seats"][n]["instance"] for n in SEATS]
    def _instance_rows(self):
        """Exact owner/cohort/private routing and advertised original device map only."""
        self._note("instance-map-read-enter")
        ids=[*self._instance_ids(),self.p["gateway"]]
        r=self._aws(("ec2","describe-instances"),"--instance-ids",*ids)
        xs=[v for res in r["Reservations"] for v in res["Instances"]]
        need(len(xs)==5 and {x["InstanceId"] for x in xs}==set(ids)
             and all(res["OwnerId"]==self.p["account"] for res in r["Reservations"]),"instance-readback-set-mismatch")
        by_id={x["InstanceId"]:x for x in xs}
        for s in self.p["seats"].values():
            x=by_id[s["instance"]]
            own_groups={q["GroupId"] for i in x["NetworkInterfaces"] for q in i["Groups"]}
            need(self.p["validator_group"] in own_groups and self.p["eice_group"] not in own_groups,
                 "validator-destination-group-or-EICE-source-separation-disagrees")
            need(x["VpcId"]==self.p["vpc"] and not x.get("PublicIpAddress")
                 and all(not a.get("Association",{}).get("PublicIp") for a in x["NetworkInterfaces"])
                 and sum(m["DeviceName"]==s["device_name"] and m["Ebs"]["VolumeId"]==s["volume"]
                         and m["Ebs"]["DeleteOnTermination"] is False
                         for m in x["BlockDeviceMappings"])==1,"original-instance-device-readback-disagrees")
        self._note("instance-map-read-pass")
        return by_id
    def _instances(self):
        by_id=self._instance_rows()
        self._note("original-volumes-read-enter")
        z=self._aws(("ec2","describe-volumes"),"--volume-ids",*[self.p["seats"][n]["volume"] for n in SEATS])["Volumes"]
        self._note("original-volumes-api-return")
        vols={x["VolumeId"]:x for x in z}
        need(len(vols)==len(z)==4 and set(vols)=={s["volume"] for s in self.p["seats"].values()},
             "original-volume-set-mismatch")
        self._note("original-volumes-set-pass")
        for s in self.p["seats"].values():
            v=vols[s["volume"]]
            need(v["Encrypted"] is True and v.get("MultiAttachEnabled",False) is False
                 and v["State"]=="in-use" and len(v["Attachments"])==1
                 and v["Attachments"][0]["InstanceId"]==s["instance"]
                 and v["Attachments"][0]["Device"]==s["device_name"]
                 and v["Attachments"][0]["State"]=="attached","original-exclusive-EBS-identity-disagrees")
        self._note("original-volumes-bindings-pass")
        return by_id
    def _baseline_ingress(self):
        if "retained_route" in self.p:return self._retained_routes()
        # Read-only: the reciprocal validator SG ingress is baseline. This
        # group is never included in the cleanup policy or revoke commands.
        group=self.p["validator_group"]
        xs=self._aws(("ec2","describe-security-group-rules"),"--filters",
                     "Name=group-id,Values="+group)["SecurityGroupRules"]
        matching=[q for q in xs if q.get("GroupId")==group and q.get("IsEgress") is False
                  and q.get("IpProtocol")=="tcp" and q.get("FromPort")==q.get("ToPort")==22
                  and q.get("ReferencedGroupInfo",{}).get("GroupId")==self.p["eice_group"]
                  and not ({"CidrIpv4","CidrIpv6","PrefixListId"} & set(q))]
        need(bool(matching),"preexisting-validator-ingress-not-observed")
    def _retained_routes(self):
        r=self.p["retained_route"]
        for k,group,ref,out in (("egress",r["eice_group"],r["validator_group"],True),
                                 ("ingress",r["validator_group"],r["eice_group"],False)):
            xs=self._aws(("ec2","describe-security-group-rules"),"--filters",
                         "Name=group-id,Values="+group)["SecurityGroupRules"]
            matches=[q for q in xs if q["SecurityGroupRuleId"]==r[k+"_id"]]
            need(len(matches)==1 and len(xs)==len({q["SecurityGroupRuleId"] for q in xs}) and
                 digest(sorted(xs,key=lambda q:q["SecurityGroupRuleId"]))==r[k+"_group_sha"],
                 "retained-private-group-changed")
            q=matches[0]
            need(digest(q)==r[k+"_sha"] and q["GroupId"]==group and q["IsEgress"] is out
                 and q["IpProtocol"]=="tcp" and q["FromPort"]==q["ToPort"]==22
                 and q.get("ReferencedGroupInfo",{}).get("GroupId")==ref and
                 not (set(q)&{"CidrIpv4","CidrIpv6","PrefixListId"}),"retained-private-rule-changed")
        return digest(r)
    def _rules(self):
        found={}
        for group,expected in self.p["rules"].items():
            xs=self._aws(("ec2","describe-security-group-rules"),"--filters",
                         "Name=group-id,Values="+group)["SecurityGroupRules"]
            filtered={}
            for q in xs:
                i=q["SecurityGroupRuleId"]
                if i not in expected:
                    # A replacement SSH egress rule cannot count as cleanup.
                    # Never revoke anything outside the authorized rule set.
                    if q["IsEgress"] is True:
                        proto=q["IpProtocol"]
                        need(proto!="-1" and not (proto in ("tcp","6") and
                             q["FromPort"]<=22<=q["ToPort"]),"unexpected-EICE-SSH-egress")
                    continue
                need(q["GroupId"]==group==self.p["eice_group"] and q["IsEgress"] is True
                     and q["IpProtocol"]=="tcp" and q["FromPort"]==q["ToPort"]==22
                     and q.get("ReferencedGroupInfo",{}).get("GroupId")==self.p["validator_group"] and not ({"CidrIpv4","CidrIpv6","PrefixListId"} & set(q))
                     and digest(q)==expected[i] and i not in filtered,"temporary-EICE-egress-SSH-rule-not-exactly-pinned")
                filtered[i]=q
            if filtered:found[group]=filtered
        return found
    def _scheduler(self):
        now=int(self.clock())
        stop=set()
        clean={}
        deadlines={}
        kinds=[("stop",STOP_ARN,stop)]
        if "retained_route" not in self.p:kinds.append(("cleanup",CLEAN_ARN,clean))
        else:deadlines["cleanup"]=None
        for kind,arn,target in kinds:
            latest=0
            for s in self.p[kind]:
                x=self._aws(("scheduler","get-schedule"),"--group-name",s["group"],"--name",s["name"])
                stable={k:x[k] for k in ("Name","GroupName","ScheduleExpression","ScheduleExpressionTimezone",
                                         "State","Target","FlexibleTimeWindow","ActionAfterCompletion")}
                need(x["Name"]==s["name"] and x["GroupName"]==s["group"] and
                     digest(stable)==s["pin"] and x["State"]=="ENABLED" and
                     x["ScheduleExpressionTimezone"]=="UTC" and x["FlexibleTimeWindow"]=={"Mode":"OFF"}
                     and x["Target"]["Arn"]==arn,"independent-stop-or-cleanup-schedule-mismatch")
                need(x["Target"]["RoleArn"].startswith(f"arn:aws:iam::{self.p['account']}:role/"),
                     "cross-account-schedule-role")
                m=re.fullmatch(r"at\(([0-9-]{10}T[0-9:]{8})\)",x["ScheduleExpression"])
                need(m is not None,"schedule-is-not-one-time")
                start=int(datetime.fromisoformat(m[1]).replace(tzinfo=timezone.utc).timestamp())
                need(now<start and start+59<=self.plan["latest_stop"],"schedule-does-not-cover-current-window")
                latest=max(latest,start+59)
                val=json.loads(x["Target"]["Input"])
                if kind=="stop":
                    exact(val,("InstanceIds",),"STOP-schedule-has-extra-input")
                    ii=val["InstanceIds"]
                    need(type(ii) is list and bool(ii) and len(ii)==len(set(ii)) and not stop.intersection(ii),
                         "duplicate-or-empty-STOP-scope")
                    stop.update(ii)
                else:
                    exact(val,("GroupId","SecurityGroupRuleIds"),"cleanup-schedule-has-extra-input")
                    ii=val["SecurityGroupRuleIds"];group=val["GroupId"];prev=clean.setdefault(group,set())
                    need(type(ii) is list and bool(ii) and len(ii)==len(set(ii)) and not prev.intersection(ii),
                         "duplicate-or-empty-cleanup-scope")
                    prev.update(ii)
            deadlines[kind]=latest
        need(stop==set(self._instance_ids()) and clean=={g:set(x) for g,x in self.p["rules"].items()},
             "wrong-independent-STOP-or-cleanup-targets")
        return deadlines
    def read_only(self,plan,challenge):
        self._exact(plan)
        self._identity()
        xs=self._instances()
        by_seat={n:self.p["seats"][n]["instance"] for n in SEATS}
        rule_rows=self._rules()
        retained=self._baseline_ingress()
        closing=self._mutations_started and not rule_rows and all(xs[i]["State"]["Name"]=="stopped" for i in by_seat.values())
        if not closing:
            self._context()
            self._controls=self._scheduler()
            need({g:set(v) for g,v in rule_rows.items()}=={g:set(v) for g,v in self.p["rules"].items()},
                 "existing-temporary-EICE-access-not-exact")
        need(self._controls is not None and self.coverage(self.p["coverage_pin"],digest(plan),challenge) is True,
             "independent-CAD-zero-coverage-not-current")
        observed=int(self.clock())
        result={"challenge":challenge,"plan_sha":digest(plan),"observed_at":observed,"budget_cents":0,
                "targets":{n:dict({k:plan["seats"][n][k] for k in ("host","volume","host_fingerprint","binding")},
                                  state=xs[i]["State"]["Name"]) for n,i in by_seat.items()},
                "gateway":{"host":plan["gateway"],"state":xs[self.p["gateway"]]["State"]["Name"]},
                "stop_control":plan["stop_control"],"cleanup_control":plan["cleanup_control"],
                "temporary_rules_present":bool(rule_rows),"stop_armed":not closing,"cleanup_armed":not closing and retained is None,
                "stop_complete_by":self._controls["stop"],"cleanup_complete_by":self._controls["cleanup"]}
        if retained is not None:result["retained_route"]=retained
        return self.observer(result) # independently authenticated Mac receipt, not CLI SHA alone
    def _wait(self,state):
        while self.clock()<self.plan["latest_stop"]:
            # Do not treat transient EBS telemetry as readiness or drift.
            # During each power transition check exact instance
            # identity, routing, and advertised device mapping; require
            # strong original storage before any provider/boot barrier.
            by=self._instance_rows()
            if all(by[i]["State"]["Name"]==state for i in self._instance_ids()):
                self._note(state+"-storage-acceptance-enter")
                accepted=self._instances()
                need(all(accepted[i]["State"]["Name"]==state for i in self._instance_ids()),
                     "power-state-changed-during-original-storage-acceptance")
                self._note(state+"-storage-acceptance-pass")
                return
            self.sleep(1)
        need(False,"exact-EC2-state-not-observed-within-owner-window")
    def start_existing_exact(self,plan):
        self._exact(plan);self._mutating()
        need(not self._mutations_started and self._controls is not None and
             self.plan["not_before"]<=int(self.clock())<self.plan["latest_stop"],"missing-STOP-readback-or-used-scope")
        self._context();self._scheduler();self._baseline_ingress()
        need({g:set(v) for g,v in self._rules().items()}=={g:set(v) for g,v in self.p["rules"].items()},
             "temporary-private-route-changed-before-Start")
        by=self._instances()
        need(all(by[i]["State"]["Name"]=="stopped" for i in [*self._instance_ids(),self.p["gateway"]]),
             "unexpected-pre-start-instances")
        self._mutations_started=True
        self._note("start-api-enter")
        self._aws(("ec2","start-instances"),"--instance-ids",*self._instance_ids())
        self._note("start-api-return")
        self._note("running-readback-enter")
        self._wait("running")
        self._note("running-readback-pass")
    def stop_existing_exact_and_cleanup(self,plan):
        self._exact(plan);self._mutating()
        if not self._mutations_started:return
        # Endpoint failure does not block a scoped STOP request.
        self._identity()
        first=None
        try:
            self._aws(("ec2","stop-instances"),"--instance-ids",*self._instance_ids())
        except Exception as e:first=e
        for group,rows in self._rules().items():
            try:
                self._aws(("ec2","revoke-security-group-egress"),"--group-id",group,
                          "--security-group-rule-ids",*sorted(rows))
            except Exception as e:
                if first is None:first=e
        self._wait("stopped")
        need(not self._rules(),"temporary-rule-removal-not-confirmed")
        if "retained_route" in self.p:self._retained_routes()
        if first is not None:raise first # #317 independent closeout decides
    def ssh_argv(self,seat,guest_command,stop):
        need(seat in SEATS and type(stop) is int and stop<=self.plan["latest_stop"],
             "unqualified-SSH-seat-or-window")
        need(guest_command==GUEST_ENTRY,"guest-entrypoint-not-exact")
        def private_regular(path):
            p=Path(path);meta=p.lstat()
            need(p.is_absolute() and p.resolve()==p and not re.search(r"\s|[\"\\]",str(p)) and stat.S_ISREG(meta.st_mode)
                 and meta.st_uid==os.geteuid() and stat.S_IMODE(meta.st_mode)==0o600,
                 "unsafe-private-SSH-input")
            return p,meta
        kh,meta=private_regular(self.p["known_hosts"])
        ik,_=private_regular(self.p["identity_file"])
        aliases={f"community-00001-{n}":s["host_key"] for n,s in self.p["seats"].items()}
        pinned="".join(f"{n} {k}\n" for n,k in sorted(aliases.items())).encode("ascii")
        fd=os.open(kh,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            fs=os.fstat(fd)
            want=len(pinned)
            need((meta.st_dev,meta.st_ino)==(fs.st_dev,fs.st_ino) and fs.st_size==want
                 and compare_digest(os.read(fd,want+1),pinned),"known-host-keys-not-exact")
        finally:os.close(fd)
        seconds=min(3600,stop-int(self.clock()))
        need(seconds>0,"SSH-cutoff-elapsed")
        target=self.p["seats"][seat]
        env_prefix=[] if self.p["profile"] is not None else ["-u","AWS_PROFILE","-u","AWS_DEFAULT_PROFILE"]
        proxy=shlex.join(["/usr/bin/env",*env_prefix,*[f"{k}={v}" for k,v in SAFE_AWS_ENV.items()],*self._base(),"ec2-instance-connect","open-tunnel",
                          "--instance-id",target["instance"],"--instance-connect-endpoint-id",self.p["endpoint"],
                          "--remote-port","22","--max-tunnel-duration",str(seconds)])
        return [SSHBIN,"-F","/dev/null","-T","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
                "-o","HostKeyAlgorithms=ssh-ed25519","-o","UpdateHostKeys=no","-o","GlobalKnownHostsFile=/dev/null",
                "-o",f"UserKnownHostsFile={kh}","-o","IdentitiesOnly=yes","-o","IdentityAgent=none",
                "-o","ClearAllForwardings=yes","-i",str(ik),"-o","ControlMaster=no","-o","ControlPath=none",
                "-o",f"HostKeyAlias=community-00001-{seat}","-o",f"ProxyCommand={proxy}",
                "ubuntu@dummy",guest_command]
    @contextmanager
    def bootstrap_pending(self,seat,frame_bytes):
        """Open one fixed EICE guest RO before asking Ubuntu for a fresh H2.

        The supervisor must stage the approved signed scope by the existing
        authenticated private path, not by arbitrary stdin or SSH shell.
        """
        self._mutating()
        need(self._mutations_started,"SSH-before-approved-EC2-start")
        p=self.spawn(self.ssh_argv(seat,GUEST_ENTRY,self.plan["latest_stop"]))
        stock=None
        closed=False
        def close():
            nonlocal closed
            if closed:return
            closed=True
            p.stdin.close()
            try: status=p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.terminate()
                try:p.wait(timeout=3)
                except subprocess.TimeoutExpired:p.kill();p.wait()
                need(False,"SSH-normal-close-unconfirmed")
            finally:
                p.stdout.close()
            need(status==0,"SSH-normal-close-unconfirmed")
        try:
            fr=Frames(p.stdout.fileno(),p.stdin.fileno(),max_frame=frame_bytes,stop=self.plan["latest_stop"])
            ready=fr.read()
            expected=self.plan["seats"][seat]
            need(ready=={"event":"fenced-original-ro","seat":seat,"run":self.plan["run"],
                          "identity":expected},"guest-RO-bootstrap-not-exact")
            adapter=self
            class Handle:
                identity=deepcopy(expected)
                def bind(self,sealed_scope):
                    nonlocal stock
                    need(stock is None and sealed_scope["run"]==adapter.plan["run"]
                         and sealed_scope["id"]==adapter.plan["pending"]
                         and sealed_scope["h2_tip"]==adapter.plan["parent"]
                         and sealed_scope["runtime"]==adapter.plan["runtime"]
                         and type(sealed_scope["stop"]) is int
                         and adapter.clock()<sealed_scope["stop"]<=adapter.plan["latest_stop"]
                         and sealed_scope["devices"][seat]==expected["volume"]
                         and sealed_scope["bindings"][seat]==expected["binding"],"SSH-scope-disagrees")
                    stock=RemoteSeat(seat,sealed_scope,digest(sealed_scope),
                                Frames(p.stdout.fileno(),p.stdin.fileno(),max_frame=frame_bytes,
                                       stop=sealed_scope["stop"]),close)
                    return stock
            yield Handle()
        finally:
            if stock is not None:stock.close()
            else:close()

def make_pending_hooks(adapter,frame_bytes,validated_context,stage_scope_on_open_guests,
                       independently_pin_four,read_witness_parts):
    """Bind #317 RO/finish hooks to #314 and the exact stock Cohort.

    validated_context(plan, owner_proof_bytes) -> the measured, authenticated
    native prerequisites; its scope stop is the existing native/outer minimum.
    The two stage functions use the existing authenticated private channel,
    not the guest SSH frame parser. No file/pin is synthesized for them.
    """
    def open_ro(plan,seat,window):
        adapter._exact(plan);window()
        return adapter.bootstrap_pending(seat,frame_bytes)
    def finish(plan,sessions,owner_proof_bytes,window):
        from pending_two_phase import Cohort,H
        from pending_remote import execute
        from cryptogenesis import wallet
        window()
        c=validated_context(plan,owner_proof_bytes)
        exact(c,("scope","scope_pin","controller_dir","head","previous_seal","history_policy",
                 "witness_pin","retained","renewed","backend","roster"),"wrong-measured-stock-context")
        scope=c["scope"]
        need(H(scope)==c["scope_pin"] and scope["run"]==plan["run"] and scope["id"]==plan["pending"]
             and scope["h2_tip"]==plan["parent"] and scope["runtime"]==plan["runtime"]
             and scope["stop"]<=plan["latest_stop"] and set(sessions)==set(SEATS)
             and scope["devices"]=={n:plan["seats"][n]["volume"] for n in SEATS}
             and scope["bindings"]=={n:plan["seats"][n]["binding"] for n in SEATS},
             "measured-stock-scope-not-the-exact-provider-plan")
        # Build Cohort with no I/O yet to authenticate the H2 witness before
        # delivering anything to the leased guests. Remote peers are bound
        # from the same four persistent channels created above.
        peers={n:sessions[n].bind(scope) for n in SEATS}
        cohort=Cohort(c["controller_dir"],scope,c["scope_pin"],c["head"],c["previous_seal"],
                      c["history_policy"],c["witness_pin"],c["retained"],c["renewed"],c["backend"],peers)
        try:
            window()
            stage_scope_on_open_guests(plan,scope,owner_proof_bytes,sessions,window)
            head,checkpoint=execute(cohort,c["roster"],
                   lambda reports:independently_pin_four(plan,scope,reports,sessions,window),
                   lambda seal,next_:read_witness_parts(plan,scope,seal,next_,window))
            result=wallet.read_json(Path(c["controller_dir"])/"h3-four-receipt-manifest.json")
            observed=wallet.read_json(Path(c["controller_dir"])/"verified-witnessed-candidate.json",
                                      max_bytes=c["head"].round_envelope_budget+1048576)
            need(head.height==result["height"]==3 and head.tip==result["tip"] and result["id"]==plan["pending"]
                 and H(checkpoint)==result["checkpoint"]==H(observed["checkpoint"]),"stock-H3-manifest-mismatch")
            return {"height":3,"parent":plan["parent"],"pending":result["id"],
                    "receipt_pins":result["verified_seats"],"checkpoint_pin":H(checkpoint),"seal_pin":H(observed["seal"])}
        finally:
            cohort.close()
    return open_ro,finish
