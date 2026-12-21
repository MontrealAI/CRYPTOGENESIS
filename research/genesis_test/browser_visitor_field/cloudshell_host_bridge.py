"""Same-host CloudShell syscall boundary. Stdlib only; no stock import.

Host owns managed AWS credentials and SSH private key. An isolated Ubuntu
container transfers only pipe FDs and narrowly matched CLI request metadata.
"""
import argparse,array,hashlib,json,os,re,select,shlex,socket,stat,subprocess,sys,threading,time
from pathlib import Path

STAGE="/opt/sovereign/pending-recovery-stage"
GUEST="/opt/sovereign/pending-recovery-guest"
LINK="/run/sole-aws-broker/control.sock"
AWS_ENV={"AWS_IGNORE_CONFIGURED_ENDPOINT_URLS":"true","AWS_PAGER":"","AWS_CLI_AUTO_PROMPT":"off"}
MAX_HEADER=32768

class Hold(RuntimeError):pass
class BootRefused(Hold):pass
def need(ok):
    if not ok:raise Hold("request outside the exact CloudShell scope")
def h(raw):return hashlib.sha256(raw).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def pin(x):return type(x) is str and re.fullmatch("[0-9a-f]{64}",x) is not None
def exact(x,fields):
    need(type(x) is dict and set(x)==set(fields));return x
def aws_id(kind,s):
    need(type(s) is str and re.fullmatch(kind+r"-[a-f0-9]{8}(?:[a-f0-9]{9})?",s) is not None)
    return s
def name(s):
    need(type(s) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}",s))
    return s
def safe_path(p):
    need(type(p) is str and p.startswith("/") and re.fullmatch(r"/[A-Za-z0-9_./-]+",p)
         and ".." not in Path(p).parts)
    return p
def private_path(p,mode,kind):
    p=Path(safe_path(str(p)));s=p.lstat()
    need(p.resolve()==p and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==mode and kind(s.st_mode))
    return p
def pinned_json(p,sha):
    need(pin(sha))
    p=private_path(p,0o600,stat.S_ISREG)
    fd=os.open(p,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd);need(0<before.st_size<=1024*1024)
        with os.fdopen(os.dup(fd),"rb") as f:b=f.read(1024*1024+1)
        after=os.fstat(fd);end=p.lstat()
        key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
        need(key(before)==key(after)==key(end) and len(b)==before.st_size and h(b)==sha)
        return json.loads(b)
    finally:os.close(fd)

class Scope:
    def __init__(self,c,proof=None,clock=time.time):
        retained="retained_route" in c
        exact(c,("run","plan_sha","profile","not_before","stop","instances","gateway","volumes","endpoint",
                 "eice_group","validator_group","egress_rule","schedules","client_aws","host_aws","client_hosts",
                 "host_hosts","host_hosts_sha","client_identity_marker","host_identity","host_public_key",
                 "host_public_key_sha","host_aws_sha","zones","peer_uid")+(("retained_route",) if retained else ()))
        need((retained and c["egress_rule"] is None and pin(c["retained_route"])) or
             (not retained and c["egress_rule"] is not None))
        need(all(pin(c[k]) for k in ("run","plan_sha")) and type(c["not_before"]) is type(c["stop"]) is int
             and c["not_before"]<c["stop"] and c["peer_uid"]==os.geteuid())
        self.c=c;self.clock=clock;self.live=proof is not None
        if proof is not None:
            exact(proof,("plan_sha","approval","not_before","expires","decision"))
            allow={"approve":"pending-only-h3","original_write":True,"existing_validators":4,
                   "fresh_h2_witness":True,"conditional_h3_witness":True,"admit":False,"new_payment":False,
                   "gateway":False,"new_genesis":False,"public":False,"additional_instances":False,
                   "incremental_cents":0}
            need(proof["plan_sha"]==c["plan_sha"] and proof["not_before"]==c["not_before"]
                 and proof["expires"]==c["stop"] and pin(proof["decision"])
                 and canonical(allow)==canonical(proof["approval"]))
        exact(c["instances"],("seat-a","seat-b","seat-c","seat-d"))
        exact(c["zones"],tuple(c["instances"]))
        need(all(type(az) is str and re.fullmatch(r"us-east-2[a-z]",az) is not None for az in c["zones"].values()))
        self.ids=[aws_id("i",v) for _,v in sorted(c["instances"].items())]
        need(len(set(self.ids))==4 and aws_id("i",c["gateway"]) not in self.ids and
             type(c["volumes"]) is list and len(set(c["volumes"]))==len(c["volumes"])==4)
        for v in c["volumes"]:aws_id("vol",v)
        for k,kind in (("endpoint","eice"),("eice_group","sg"),("validator_group","sg")):
            aws_id(kind,c[k])
        if c["egress_rule"] is not None:aws_id("sgr",c["egress_rule"])
        need(c["eice_group"]!=c["validator_group"])
        for k in ("client_aws","host_aws","client_hosts","host_hosts","client_identity_marker","host_identity","host_public_key"):
            safe_path(c[k])
        if c["profile"] is not None:name(c["profile"])
        need(pin(c["host_aws_sha"]) and pin(c["host_hosts_sha"]) and pin(c["host_public_key_sha"]))
        self.read=set()
        def add(s,a,*tail,region="us-east-2"):
            self.read.add(tuple(self.aws_request(region,s,a,*tail)))
        add("sts","get-caller-identity")
        add("freetier","get-account-plan-state",region="us-east-1")
        add("ec2","describe-instance-connect-endpoints","--instance-connect-endpoint-ids",c["endpoint"])
        add("ec2","describe-instances","--instance-ids",*self.ids,c["gateway"])
        add("ec2","describe-volumes","--volume-ids",*c["volumes"])
        for g in (c["eice_group"],c["validator_group"]):
            add("ec2","describe-security-group-rules","--filters","Name=group-id,Values="+g)
        need(type(c["schedules"]) is list and len(c["schedules"])>=(1 if c["egress_rule"] is None else 2))
        for p in c["schedules"]:
            exact(p,("group","name"))
            add("scheduler","get-schedule","--group-name",name(p["group"]),"--name",name(p["name"]))
        self.start=self.aws_request("us-east-2","ec2","start-instances","--instance-ids",*self.ids)
        self.stop=self.aws_request("us-east-2","ec2","stop-instances","--instance-ids",*self.ids)
        self.clean=None if c["egress_rule"] is None else self.aws_request("us-east-2","ec2","revoke-security-group-egress",
                    "--group-id",c["eice_group"],"--security-group-rule-ids",c["egress_rule"])
    def base(self,binary,region):
        profile=[] if self.c["profile"] is None else ["--profile",self.c["profile"]]
        return [binary,*profile,"--region",region,"--no-cli-pager","--no-cli-auto-prompt"]
    def aws_request(self,region,*cmd):
        return [*self.base(self.c["client_aws"],region)[1:],"--output","json",
                "--cli-connect-timeout","8","--cli-read-timeout","15",*cmd]
    def start_window(self):
        return self.live and self.c["not_before"]<=int(self.clock())<self.c["stop"]
    def ssh(self,n,cmd,duration,host):
        p=self.c
        aws=p["host_aws" if host else "client_aws"]
        drop=[] if p["profile"] is not None else ["-u","AWS_PROFILE","-u","AWS_DEFAULT_PROFILE"]
        proxy=shlex.join(["/usr/bin/env",*drop,*[f"{k}={v}" for k,v in AWS_ENV.items()],*self.base(aws,"us-east-2"),
                         "ec2-instance-connect","open-tunnel","--instance-id",p["instances"][n],
                         "--instance-connect-endpoint-id",p["endpoint"],"--remote-port","22",
                         "--max-tunnel-duration",str(duration)])
        kh=p["host_hosts" if host else "client_hosts"]
        ik=p["host_identity" if host else "client_identity_marker"]
        return ["-F","/dev/null","-T","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
                "-o","HostKeyAlgorithms=ssh-ed25519","-o","UpdateHostKeys=no","-o","GlobalKnownHostsFile=/dev/null",
                "-o",f"UserKnownHostsFile={kh}","-o","IdentitiesOnly=yes","-o","IdentityAgent=none",
                "-o","ClearAllForwardings=yes","-i",ik,"-o","ControlMaster=no","-o","ControlPath=none",
                "-o",f"HostKeyAlias=community-00001-{n}","-o",f"ProxyCommand={proxy}","ubuntu@dummy",cmd]
    def select(self,request):
        exact(request,("kind","run","args"))
        args=request["args"]
        need(request["run"]==self.c["run"] and type(args) is list and len(args)<100
             and all(type(a) is str and len(a)<=4096 and "\0" not in a for a in args))
        if request["kind"]=="aws":
            ok=tuple(args) in self.read
            kind="read"
            if args==self.start:ok=self.start_window();kind="start"
            if args==self.stop or self.clean is not None and args==self.clean:ok=self.live;kind="cleanup"
            need(ok)
            return kind,[self.c["host_aws"],*args]
        need(request["kind"]=="ssh" and self.start_window() and len(args)>2 and args[-1] in (STAGE,GUEST))
        proxy=[x for x in args if x.startswith("ProxyCommand=")]
        need(len(proxy)==1)
        tail=shlex.split(proxy[0][len("ProxyCommand="):])
        need(len(tail)>2 and tail[-2]=="--max-tunnel-duration" and re.fullmatch(r"[0-9]{1,4}",tail[-1]))
        duration=int(tail[-1])
        need(0<duration<=3600)
        effective=min(duration,self.c["stop"]-int(self.clock()))
        need(effective>0)
        for n in self.c["instances"]:
            if args==self.ssh(n,args[-1],duration,False):
                return "ssh",["/usr/bin/ssh",*self.ssh(n,args[-1],effective,True)]
        raise Hold("SSH not one exact pinned seat/command")

    def eic_argv(self,validated_ssh,public):
        need(self.start_window() and
             len(public)<=4096 and h(public)==self.c["host_public_key_sha"] and
             re.fullmatch(rb"ssh-ed25519 [A-Za-z0-9+/=]{60,200}(?: [ -~]{1,256})?\n?",public) is not None)
        matches=[n for n in self.c["instances"] if "HostKeyAlias=community-00001-"+n in validated_ssh]
        need(len(matches)==1 and validated_ssh[-1] in (GUEST,STAGE))
        n=matches[0]
        return [*self.base(self.c["host_aws"],"us-east-2"),"--output","json",
                "--cli-connect-timeout","8","--cli-read-timeout","15",
                "ec2-instance-connect","send-ssh-public-key","--instance-id",self.c["instances"][n],
                "--instance-os-user","ubuntu","--availability-zone",self.c["zones"][n],
                "--ssh-public-key",public.decode("ascii").strip()]

def eic_ephemeral_only(scope,argv,env,claims,runner=subprocess.run):
    # Called only after Scope.select() validated a fixed exact SSH command.
    # No EIC operation is available as a direct container command.
    d=private_path(claims,0o700,stat.S_ISDIR)
    claim=private_path(d/("cloudshell-start-"+scope.c["run"]+".done"),0o600,stat.S_ISREG)
    need(claim.read_bytes()==(scope.c["plan_sha"]+"\n").encode())
    pub=private_path(scope.c["host_public_key"],0o600,stat.S_ISREG)
    res=runner(scope.eic_argv(argv,pub.read_bytes()),stdin=subprocess.DEVNULL,capture_output=True,
               close_fds=True,env=env,timeout=20,check=True)
    try:response=json.loads(res.stdout)
    except (ValueError,TypeError):raise BootRefused("eic-response-invalid") from None
    if type(response) is not dict:raise BootRefused("eic-response-invalid")
    if response.get("Success") is not True:raise BootRefused("eic-not-accepted")
    if not scope.start_window():raise BootRefused("eic-window-closed")

def start_claim(directory,scope):
    d=private_path(directory,0o700,stat.S_ISDIR)
    f=os.open(d/("cloudshell-start-"+scope.c["run"]+".done"),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(f,"wb") as w:
        w.write((scope.c["plan_sha"]+"\n").encode("ascii"));w.flush();os.fsync(w.fileno())
    fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)

BOOT_PATHS={
 "field":set("pending_recovery_guest.py pending_stage_guest.py pending_courier_io.py pending_remote.py pending_mount_bridge.py pending_kernel_mount.py pending_two_phase.py pending_eice_operator.py pending_aws_eice.py exact_id_evidence.py h2_restore_readback.py pending_round_preflight.py pinned_stock_bootstrap.py".split()),
 "controller":set("reconcile_guest.py commission.py field_driver.py".split()),
 "prerequisites":set("plan.json review.zip h1-seal.json h2-seal.json retained.json".split()),
 "proof":set("guarded_h2_round.py reconcile.py".split()),
 "launcher":set("pending-recovery-guest pending-recovery-stage".split())}
CAP_BOOT=32*1024*1024
REVIEWED_INSTALLER_SHA="4ae07bc59b7f6ac053e6439c2d7b7cbaa3a15ae2b6886f16e7a0ba80186c4bbd"

def boot_archive(raw,scope,seat,installer_sha):
    """The host, not the isolated client, verifies every byte before EIC."""
    import io,tarfile
    need(type(raw) is bytes and 0<len(raw)<=CAP_BOOT and pin(installer_sha))
    expected={"install.json","pending_boot_installer.py","deps.sha"}|{
        "bundle/"+g+"/"+f for g,names in BOOT_PATHS.items() for f in names}
    paths={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:") as tar:
        for member in tar:
            need(member.name in expected and member.name not in paths
                 and member.type==tarfile.REGTYPE and not member.pax_headers and not member.issparse()
                 and 0<member.size<=16*1024*1024)
            data=tar.extractfile(member).read(member.size+1)
            need(len(data)==member.size)
            paths[member.name]=data
    need(set(paths)==expected and h(paths["pending_boot_installer.py"])==installer_sha)
    listing="".join(h(paths[n])+"  "+n+"\n" for n in sorted(paths) if n!="deps.sha").encode()
    need(paths["deps.sha"]==listing)
    m=json.loads(paths["install.json"])
    exact(m,("schema","case","installed_kit","inventory"))
    need(m["schema"]=="community-00001-root-only-guest-stage/1")
    c=m["case"]
    need(c["seat"]==seat and c["run"]==scope.c["run"] and c["provider_plan_sha"]==scope.c["plan_sha"]
         and c["volume"]==scope.c["volumes"][sorted(scope.c["instances"]).index(seat)]
         and c["identity"]["host"]==h(canonical({"host":scope.c["instances"][seat]}))
         and type(c["stop"]) is int and scope.c["not_before"]<c["stop"]<=scope.c["stop"])
    exact(m["inventory"],tuple(BOOT_PATHS))
    for g,names in BOOT_PATHS.items():
        exact(m["inventory"][g],tuple(names))
        need(all(m["inventory"][g][n]==h(paths["bundle/"+g+"/"+n]) for n in names))
    return h(listing),h(paths["install.json"])

def load_boot_index(scope,path,want):
    index=pinned_json(path,want)
    exact(index,("run","plan_sha","installer_sha","seats"))
    need(index["run"]==scope.c["run"] and index["plan_sha"]==scope.c["plan_sha"]
         and index["installer_sha"]==REVIEWED_INSTALLER_SHA)
    exact(index["seats"],tuple(scope.c["instances"]))
    out={}
    for n,row in index["seats"].items():
        exact(row,("path","sha"))
        f=private_path(row["path"],0o600,stat.S_ISREG)
        fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            st=os.fstat(fd)
            need(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid()
                 and stat.S_IMODE(st.st_mode)==0o600 and 0<st.st_size<=CAP_BOOT)
            with os.fdopen(os.dup(fd),"rb") as src: raw=src.read(st.st_size+1)
            stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns)
            need(len(raw)==st.st_size and stamp(st)==stamp(os.fstat(fd))==stamp(f.lstat())
                 and h(raw)==pin_boot(row["sha"]))
        finally:os.close(fd)
        out[n]=(raw,*boot_archive(raw,scope,n,index["installer_sha"]))
    return out

def pin_boot(value):
    need(pin(value))
    return value

def boot_command(scope,seat,dep,manifest,raw_hash):
    need(seat in scope.c["instances"] and pin(dep) and pin(manifest) and pin(raw_hash))
    # SSH gets a fixed root-only Python program, never client commands. Open
    # exclusive fresh tmpfs path, validate stdout and only remove that own tree.
    # Use only the existing noninteractive privilege path; no sudo policy edits.
    names=sorted({"install.json","pending_boot_installer.py","deps.sha"}|{
        "bundle/"+g+"/"+f for g,group in BOOT_PATHS.items() for f in group})
    code=r'''
import hashlib,io,os,pathlib,shutil,stat,subprocess,sys,tarfile
base=pathlib.Path(sys.argv[1])
dep,manifest,wire=sys.argv[2:5]
names=set(sys.argv[5:])
def check(x):
 if not x: raise SystemExit(78)
def h(x):return hashlib.sha256(x).hexdigest()
def note(name): print("omega-boot-stage:"+name,file=sys.stderr,flush=True)
check(os.geteuid()==0 and base.parent==pathlib.Path("/run"))
note("root-wrapper-enter")
os.umask(0o077)
raw=sys.stdin.buffer.read(32*1024*1024+1)
check(0<len(raw)<=32*1024*1024 and h(raw)==wire)
data={}
with tarfile.open(fileobj=io.BytesIO(raw),mode="r:") as t:
 for member in t:
  check(member.name in names and member.name not in data and member.type==tarfile.REGTYPE
        and not member.pax_headers and not member.issparse() and 0<member.size<=16*1024*1024)
  b=t.extractfile(member).read(member.size+1)
  check(len(b)==member.size)
  data[member.name]=b
check(set(data)==names and h(data["deps.sha"])==dep and h(data["install.json"])==manifest)
check(data["deps.sha"]=="".join(h(data[n])+"  "+n+"\n" for n in sorted(names-{"deps.sha"})).encode())
note("archive-pins-pass")
base.mkdir(mode=0o700)
inode=base.stat()
note("root-scratch-acquired")
try:
 for n,b in sorted(data.items()):
  p=base/n;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
  f=os.open(p,os.O_WRONLY|os.O_EXCL|os.O_NOFOLLOW|os.O_CREAT,0o600)
  with os.fdopen(f,"wb") as dst:dst.write(b);dst.flush();os.fsync(dst.fileno())
 for mode in ("preflight","stage"):
  note("installer-"+mode+"-enter")
  subprocess.run(["/usr/bin/python3","-ISB",str(base/"pending_boot_installer.py"),mode,
     "--manifest",str(base/"install.json"),"--expected-manifest-sha",manifest,
     "--code-only-bundle",str(base/"bundle")],stdin=subprocess.DEVNULL,check=True)
  note("installer-"+mode+"-pass")
finally:
 current=base.lstat()
 check(stat.S_ISDIR(current.st_mode) and (current.st_dev,current.st_ino)==(inode.st_dev,inode.st_ino))
 shutil.rmtree(base)
 note("root-scratch-released")
'''
    base="/run/omega-pending-boot-"+scope.c["run"]+"-"+seat
    return shlex.join(["sudo","-n","--","/usr/bin/python3","-ISB","-c",code,base,dep,manifest,raw_hash,*names])

BOOT_TRACE_STAGES=frozenset(("claim-persisted","eic-enter","eic-timeout","eic-exit-nonzero","eic-launch-failed",
    "eic-refused","eic-response-invalid","eic-not-accepted","eic-window-closed","eic-pass","window-after-eic-closed",
    "fixed-command-built","ssh-enter","ssh-timeout","ssh-exit-nonzero","ssh-launch-failed","ssh-pass",
    "ssh-receipt-refused","ssh-receipt-pass","root-wrapper-enter","archive-pins-pass","root-scratch-acquired",
    "installer-preflight-enter","installer-preflight-pass","installer-stage-enter","installer-stage-pass",
    "root-scratch-released"))
REMOTE_PHASES=frozenset(("root-wrapper-enter","archive-pins-pass","root-scratch-acquired","installer-preflight-enter",
    "installer-preflight-pass","installer-stage-enter","installer-stage-pass","root-scratch-released"))
SSH_CATEGORIES=frozenset(("host-key-refused","ssh-auth-refused","ssh-option-refused","ssh-connection-refused",
    "ssh-proxy-refused","sudo-required","bootstrap-refused","installer-preflight-refused","installer-stage-refused",
    "remote-cleanup-unconfirmed","unclassified"))

def private_boot_trace(claims,scope,seat):
    sequence=0
    def emit(phase,code=None,reason=None):
        nonlocal sequence
        try:
            need(phase in BOOT_TRACE_STAGES and seat in scope.c["instances"] and pin(scope.c["run"])
                 and pin(scope.c["plan_sha"]) and sequence<32 and (reason is None or reason in SSH_CATEGORIES)
                 and (code is None or type(code) is int and -255<=code<=255))
            sequence+=1
            d=private_path(claims,0o700,stat.S_ISDIR)
            parent=os.open(d,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:
                st=os.fstat(parent)
                need(st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o700)
                name=f"cloudshell-bootdiag-{scope.c['run']}-{seat}-{sequence:02d}.json"
                child=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
                row=dict(run=scope.c["run"],plan_sha=scope.c["plan_sha"],seat=seat,
                         sequence=sequence,phase=phase,exit_code=code,reason=reason)
                with os.fdopen(child,"wb") as out:out.write(canonical(row)+b"\n");out.flush();os.fsync(out.fileno())
                os.fsync(parent)
            finally:os.close(parent)
        except Exception:pass # diagnostics can neither authorize nor hinder STOP
    return emit

def ssh_trace(stderr,emit):
    """Inspect at most 4096 bytes in memory; retain only a fixed category."""
    b=stderr[:4096] if isinstance(stderr,bytes) else b""
    stages=[]
    for line in b.splitlines():
        if not line.startswith(b"omega-boot-stage:"):continue
        raw=line[len(b"omega-boot-stage:"):]
        phase=next((p for p in REMOTE_PHASES if raw==p.encode("ascii")),None)
        if phase is not None and phase not in stages:stages.append(phase);emit(phase)
    msg=b.lower()
    if any(x in msg for x in (b"host key verification failed",b"remote host identification has changed")):
        return "host-key-refused"
    if any(x in msg for x in (b"permission denied (publickey",b"no supported authentication methods")):
        return "ssh-auth-refused"
    if any(x in msg for x in (b"bad configuration option",b"unsupported option",b"unknown option",
                               b"percent_expand",b"bad key types",b"bad protocol")):
        return "ssh-option-refused"
    if any(x in msg for x in (b"accessdeniedexception",b"invalidparameterexception",b"error occurred (",
                               b"proxycommand",b"failed to start the tunnel")):
        return "ssh-proxy-refused"
    if any(x in msg for x in (b"a password is required",b"a terminal is required",b"not allowed to execute",
                               b"is not in the sudoers file",b"sudo: command not found")):
        return "sudo-required"
    if any(x in msg for x in (b"connection refused",b"connection timed out",b"connection closed",
                               b"kex_exchange_identification",b"connection reset")):
        return "ssh-connection-refused"
    if "installer-preflight-enter" in stages and "installer-preflight-pass" not in stages:return "installer-preflight-refused"
    if "installer-stage-enter" in stages and "installer-stage-pass" not in stages:return "installer-stage-refused"
    if "installer-stage-pass" in stages and "root-scratch-released" not in stages:return "remote-cleanup-unconfirmed"
    if "root-wrapper-enter" in stages and "installer-preflight-enter" not in stages:return "bootstrap-refused"
    return "unclassified"

def boot_on_fixed_seat(scope,seat,claims,env,*,run=subprocess.run,authorize=eic_ephemeral_only):
    need(scope.start_window() and seat in scope.boot)
    raw,dep,ms=scope.boot[seat]
    # O_EXCL before transport: ambiguous staging never retries in this run.
    d=private_path(claims,0o700,stat.S_ISDIR)
    mark=d/("cloudshell-boot-"+scope.c["run"]+"-"+seat+".done")
    fd=os.open(mark,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write((ms+"\n").encode());f.flush();os.fsync(f.fileno())
    fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
    trace=private_boot_trace(claims,scope,seat)
    trace("claim-persisted")
    seconds=min(3600,scope.c["stop"]-int(scope.clock()))
    need(seconds>0)
    # Reuse fixed guest SSH for the exact seat, then replace the remote command
    # only here. EIC receives the validated unmodified fixed-seat argv.
    pinned=["/usr/bin/ssh",*scope.ssh(seat,GUEST,seconds,True)]
    trace("eic-enter")
    try:authorize(scope,pinned,env,claims)
    except subprocess.TimeoutExpired:
        trace("eic-timeout");raise
    except subprocess.CalledProcessError as exc:
        trace("eic-exit-nonzero",exc.returncode);raise
    except BootRefused as exc:
        phase=str(exc)
        trace(phase if phase in ("eic-response-invalid","eic-not-accepted","eic-window-closed") else "eic-refused")
        raise
    except OSError:
        trace("eic-launch-failed");raise
    except Hold:
        trace("eic-refused");raise
    trace("eic-pass")
    if not scope.start_window():
        trace("window-after-eic-closed");raise Hold("boot window closed after EIC")
    # EC2 default SSH shell supports the already field-qualified fixed POSIX sequence.
    pinned[-1]=boot_command(scope,seat,dep,ms,h(raw))
    trace("fixed-command-built")
    trace("ssh-enter")
    try:res=run(pinned,input=raw,capture_output=True,close_fds=True,env=env,timeout=seconds,check=True)
    except subprocess.TimeoutExpired as exc:
        trace("ssh-timeout",reason=ssh_trace(exc.stderr,trace));raise
    except subprocess.CalledProcessError as exc:
        trace("ssh-exit-nonzero",exc.returncode,ssh_trace(exc.stderr,trace));raise
    except OSError:
        trace("ssh-launch-failed");raise
    ssh_trace(getattr(res,"stderr",None),trace)
    trace("ssh-pass")
    try:
        need(len(res.stdout)<=4096 and scope.start_window())
        replies=res.stdout.splitlines()
        need(len(replies)==2)
        for mode,line in zip(("read-only-preview","root-only-staged"),replies):
            need(canonical(json.loads(line))==canonical(dict(mode=mode,seat=seat,stock_inventory=1448,
                             original_mutation=False,AWS=False,activation=False)))
    except (Hold,ValueError,TypeError,AttributeError):
        trace("ssh-receipt-refused");raise
    trace("ssh-receipt-pass")
    return canonical(json.loads(replies[-1]))+b"\n"

def recv(conn,uid):
    import struct
    _,peer,_=struct.unpack("=3i",conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
    need(peer==uid)
    data,anc,flags,_=conn.recvmsg(MAX_HEADER,socket.CMSG_SPACE(3*array.array("i").itemsize),
                                 socket.MSG_CMSG_CLOEXEC)
    fds=[]
    for level,typ,message in anc:
        if level==socket.SOL_SOCKET and typ==socket.SCM_RIGHTS:
            ints=array.array("i");ints.frombytes(message[:len(message)-len(message)%ints.itemsize]);fds.extend(ints)
    try:
        need(not flags&(socket.MSG_TRUNC|socket.MSG_CTRUNC) and len(fds)==3)
        null=os.stat("/dev/null")
        for i,fd in enumerate(fds):
            s=os.fstat(fd)
            need(stat.S_ISFIFO(s.st_mode) or (i!=1 and stat.S_ISCHR(s.st_mode) and s.st_rdev==null.st_rdev))
        return json.loads(data),fds
    except BaseException:
        for fd in fds:os.close(fd)
        raise

def serve_connection(conn,scope,claims,spawn=subprocess.Popen,authorize_eic=eic_ephemeral_only):
    fds=[]
    p=None
    with conn:
        try:
            conn.settimeout(5)
            payload,fds=recv(conn,scope.c["peer_uid"])
            if payload.get("kind")=="boot":
                exact(payload,("kind","run","args"))
                need(payload["run"]==scope.c["run"] and type(payload["args"]) is list
                     and len(payload["args"])==1 and payload["args"][0] in scope.c["instances"])
                env=os.environ|AWS_ENV
                env.pop("AWS_PROFILE",None);env.pop("AWS_DEFAULT_PROFILE",None)
                proof=boot_on_fixed_seat(scope,payload["args"][0],claims,env)
                finished=Path(claims)/("cloudshell-staged-"+scope.c["run"]+"-"+payload["args"][0])
                fd=os.open(finished,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
                with os.fdopen(fd,"wb") as f:f.write(proof);f.flush();os.fsync(f.fileno())
                need(os.write(fds[1],proof)==len(proof));conn.sendall(b"0");return
            mode,argv=scope.select(payload)
            if mode=="start":start_claim(claims,scope)
            # Native CloudShell environment remains only on the host process.
            env=os.environ|AWS_ENV
            if scope.c["profile"] is None:
                env.pop("AWS_PROFILE",None);env.pop("AWS_DEFAULT_PROFILE",None)
            if mode=="ssh":
                need(all(private_path(Path(claims)/("cloudshell-staged-"+scope.c["run"]+"-"+n),
                         0o600,stat.S_ISREG).is_file() for n in scope.c["instances"]))
                authorize_eic(scope,argv,env,claims)
            p=spawn(argv,stdin=fds[0],stdout=fds[1],stderr=fds[2],close_fds=True,env=env)
            for fd in fds:os.close(fd)
            fds=[]
            while p.poll() is None:
                readable,_,_=select.select([conn],[],[],.1)
                if readable:
                    # Disconnected controller cannot keep a private SSH session
                    # around. Any provider mutation remains ambiguous; the
                    # independently armed STOP path is not tied to this broker.
                    if mode=="ssh":p.terminate()
                    try:p.wait(timeout=5 if mode=="ssh" else 22)
                    except subprocess.TimeoutExpired:p.kill();p.wait()
                    return
            q=p.returncode if p.returncode>=0 else 128-p.returncode
            conn.sendall(str(min(255,q)).encode("ascii"))
        except (ValueError,KeyError,TypeError,OSError,Hold,subprocess.SubprocessError):
            try:conn.sendall(b"78")
            except OSError:pass
        finally:
            for fd in fds:os.close(fd)

def cli():
    p=argparse.ArgumentParser()
    q=p.add_subparsers(dest="mode",required=True)
    cl=q.add_parser("client",add_help=False)
    cl.add_argument("kind",choices=("ssh","aws","boot"));cl.add_argument("run")
    cl.add_argument("args",nargs=argparse.REMAINDER)
    b=q.add_parser("broker")
    for k in ("scope","scope-sha","socket","claims"):b.add_argument("--"+k,required=True)
    b.add_argument("--approval");b.add_argument("--approval-sha")
    b.add_argument("--boot-index");b.add_argument("--boot-index-sha")
    a=p.parse_args()
    if a.mode=="client":
        need(pin(a.run))
        meta=canonical(dict(kind=a.kind,run=a.run,args=a.args))
        need(len(meta)<MAX_HEADER)
        with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as s:
            s.connect(LINK)
            s.sendmsg([meta],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,array.array("i",[0,1,2]))])
            ack=s.recv(8)
        need(re.fullmatch(b"[0-9]{1,3}",ack) is not None and int(ack)<=255)
        raise SystemExit(int(ack))
    need((a.approval is None)==(a.approval_sha is None))
    p=Path(a.socket)
    private_path(p.parent,0o700,stat.S_ISDIR)
    need(p.name=="control.sock" and not os.path.lexists(p))
    cfg=pinned_json(a.scope,a.scope_sha)
    for k in ("host_identity","host_hosts","host_public_key"):private_path(cfg[k],0o600,stat.S_ISREG)
    need(h(Path(cfg["host_hosts"]).read_bytes())==cfg["host_hosts_sha"]
         and h(Path(cfg["host_public_key"]).read_bytes())==cfg["host_public_key_sha"])
    aws=Path(cfg["host_aws"])
    need(aws.is_absolute() and aws.name=="aws" and aws.is_file() and os.access(aws,os.X_OK)
         and h(aws.read_bytes())==cfg["host_aws_sha"])
    scope=Scope(cfg,None if a.approval is None else pinned_json(a.approval,a.approval_sha))
    need((a.boot_index is None)==(a.boot_index_sha is None) and
         (scope.live is (a.boot_index is not None)))
    scope.boot={} if not scope.live else load_boot_index(scope,a.boot_index,a.boot_index_sha)
    os.umask(0o077)
    with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as s:
        s.bind(os.fspath(p));s.listen(12)
        inode=p.lstat().st_ino
        try:
            while True:
                c,_=s.accept()
                threading.Thread(target=serve_connection,args=(c,scope,a.claims),daemon=True).start()
        finally:
            if p.lstat().st_ino==inode:p.unlink()
if __name__=="__main__":cli()
