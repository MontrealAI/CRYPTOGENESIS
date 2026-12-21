"""Root/boot-only installer for the fixed pending guest. Stdlib; no AWS/network."""
from ctypes import CDLL,c_int,c_uint,c_char_p,get_errno
from hashlib import sha256
from pathlib import Path
import argparse,json,os,re,shutil,stat,tempfile

OPT=Path("/opt/sovereign")
RUN=Path("/run/sovereign-pending")
VAR=Path("/var/lib/sovereign-pending")
STOCK_MANIFEST="37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626"
STOCK_RUNTIME="b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984"
STRICT304="6372855b982b077719166638d775d659ba49c78c96267298c6fa43c773d83a05"
WAL="9fd6a38d0be50f5627131a060603cef272e99da3b2680526e679f738ac7ffc70"
FIELD={"pending_recovery_guest.py","pending_stage_guest.py","pending_courier_io.py",
       "pending_remote.py","pending_mount_bridge.py","pending_kernel_mount.py","pending_two_phase.py",
       "pending_eice_operator.py","pending_aws_eice.py","exact_id_evidence.py",
       "h2_restore_readback.py","pending_round_preflight.py","pinned_stock_bootstrap.py"}
CONTROLLER_PINS={
    "reconcile_guest.py":"064572d2005b31ae401b31b849bae9035f81dc8aa8dd9ea7ec3e532f354d1359",
    "commission.py":"3c14a687ecfffbef035b233d91aa77d9cc2dd1491445a3ee87361a3feea85d6e",
    "field_driver.py":"b322642f20e7187ca1e71dac6dfa82349eac631fb17daafac70ed71c769a9ebe",
}
CONTROLLER=set(CONTROLLER_PINS)
PREREQ={"plan.json","review.zip","h1-seal.json","h2-seal.json","retained.json"}
PROOFS={"guarded_h2_round.py","reconcile.py"}
LAUNCH={"pending-recovery-guest","pending-recovery-stage"}
GROUPS={"field":FIELD,"controller":CONTROLLER,"prerequisites":PREREQ,"proof":PROOFS,"launcher":LAUNCH}
SEATS=("seat-a","seat-b","seat-c","seat-d")
ACTIVE=re.compile(rb"candidate/service\.py|pending[-_]recovery[-_]guest|pending[_-]stage[_-]guest|"
                  rb"pending[_-]recovery[_-]stage|guest-resume\.sh|seat_resume(?:_h2)?\.py|"
                  rb"guarded_h2_round\.py|private_h2_h4_run\.py|pending-recove|pending-stage-g|sovereign[^ \x00/\n]{0,80}"
                  rb"(?:validator|signer|gateway)[^ \x00/\n]{0,16}\.(?:service|scope)")

class Hold(RuntimeError):pass
def need(v,msg):
    if not v:raise Hold(msg)
def h(b):return sha256(b).hexdigest()
def pin(p):return type(p) is str and re.fullmatch(r"[a-f0-9]{64}",p) is not None
def exact(v,fields):
    need(type(v) is dict and set(v)==set(fields),"incorrect-boot-install-fields")
    return v
def decode(b):
    def unique(items):
        result={}
        for k,v in items:
            need(k not in result,"duplicate-boot-install-field")
            result[k]=v
        return result
    return json.loads(b,object_pairs_hook=unique)
def canonical(d):return json.dumps(d,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def safe_dir(p,owner=os.geteuid(),mode=None):
    p=Path(p);s=p.lstat()
    need(p.is_absolute() and p.resolve()==p and stat.S_ISDIR(s.st_mode) and s.st_uid==owner
         and not s.st_mode&0o022 and (mode is None or stat.S_IMODE(s.st_mode)==mode),"unsafe-root-stage-directory")
    return p
def read(p,cap,pin_=None,allow_empty=False):
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        old=os.fstat(fd)
        need(stat.S_ISREG(old.st_mode) and old.st_uid==os.geteuid() and not old.st_mode&0o022
             and 0<=old.st_size<=cap and (allow_empty or old.st_size>0),"unsafe-boot-stage-input")
        with os.fdopen(os.dup(fd),"rb") as f:b=f.read(cap+1)
        z=os.fstat(fd);a=Path(p).lstat()
        stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns)
        need(len(b)==old.st_size and stamp(old)==stamp(z)==stamp(a)
             and (pin_ is None or (pin(pin_) and h(b)==pin_)),"root-stage-byte-or-inode-pin-mismatch")
        return b
    finally:os.close(fd)

def fs_readback(text):
    rows=[]
    for line in text.splitlines():
        left,sep,right=line.partition(" - ");a,z=left.split(),right.split()
        need(bool(sep) and len(a)>=6 and len(z)==3,"unknown-mount-table")
        def unescape(s):return re.sub(r"\\([0-7]{3})",lambda m:chr(int(m[1],8)),s)
        rows.append(dict(dev=a[2],target=unescape(a[4]),fs=z[0],vfs=set(a[5].split(",")),super=set(z[2].split(","))))
    return rows

def serial(device):
    raw=(device/"device/serial").read_text().strip()
    s=raw.replace("-","")
    need(re.fullmatch(r"vol(?:[0-9a-f]{8}|[0-9a-f]{17})",s) is not None,"wrong-AWS-NVMe-serial")
    return s

def inactive_namespace(mounts,parts,cmd,cgroup,ours=False):
    need(not any(r["dev"] in parts and ("ro" not in r["vfs"] or "rw" in r["vfs"]
                 or "rw" in r["super"] or "ro" not in r["super"]) for r in mounts),
         "original-state-mounted-RW-or-not-proven-RO")
    if not ours:
        need(not (ACTIVE.search(cmd) or ACTIVE.search(cgroup)),"conflicting-existing-validator-or-gateway-process")

def discover_devices(state_volume,root_volume,pinned_node,sysfs=Path("/sys"),devfs=Path("/dev"),node_stat=None):
    """Resolve exact state and boot EBS serials; no order, alias or default node."""
    state_id,root_id=(v.replace("-","") for v in (state_volume,root_volume))
    need(state_id!=root_id,"state-and-root-serial-collide")
    found={state_id:[],root_id:[]}
    for member in sorted((sysfs/"class/block").iterdir()):
        if re.fullmatch(r"nvme[0-9]+n[0-9]+",member.name) is None:continue
        phys=member.resolve(strict=True)
        need(phys.name==member.name and not (phys/"partition").exists(),"mapped-nvme-is-not-whole-device")
        seen=(phys/"device/serial").read_text().strip().replace("-","")
        if seen in found:found[seen].append(phys)
    need(all(len(v)==1 for v in found.values()),"missing-or-duplicate-original-ebs-serial")
    state,root=found[state_id][0],found[root_id][0]
    need(state!=root,"state-and-root-device-collide")
    for item in (state,root):
        local=devfs/item.name
        need(local.resolve(strict=node_stat is None)==local,"original-device-alias-not-allowed")
        f=local.lstat() if node_stat is None else node_stat(local)
        device=(item/"dev").read_text().strip()
        need(stat.S_ISBLK(f.st_mode) and device==f"{os.major(f.st_rdev)}:{os.minor(f.st_rdev)}"
             and (sysfs/"dev/block"/device).resolve(strict=True)==item,"original-device-number-mismatch")
    node=Path("/dev")/state.name
    need(pinned_node is None or str(node)==pinned_node,"original-node-pin-differs-from-device")
    return node,state,root

class BootFence:
    def __init__(self,c,installed_kit=None):
        self.c=c
        self.identity=None
        self.discovered=None
        self.stock_exec={str(OPT/"pending-kit/python/bin/python3.12")}
        if installed_kit is not None:
            self.stock_exec.add(str(installed_kit/"python/bin/python3.12"))
    def _devices(self):
        c=self.c
        roots=[r for r in fs_readback(Path("/proc/self/mountinfo").read_text()) if r["target"]=="/"]
        need(len(roots)==1 and roots[0]["fs"] in ("ext4","xfs"),"missing-real-root-boot-device")
        root=roots[0]
        root_path=(Path("/sys/dev/block")/root["dev"]).resolve(strict=True)
        root_physical=root_path.parent if (root_path/"partition").exists() else root_path
        node,state,physical=discover_devices(c["volume"],c["root_volume"],c["node"])
        need(physical==root_physical,"authenticated-root-volume-is-not-running-root")
        dev=(state/"dev").read_text().strip()
        state_ids={dev}
        children=[d for d in state.iterdir() if d.is_dir() and (d/"partition").is_file()]
        state_ids.update((d/"dev").read_text().strip() for d in children)
        need(root["dev"] not in state_ids,"root-is-an-original-state-partition")
        identity=(root["dev"],dev,tuple(sorted(state_ids)))
        if self.identity is None:self.identity,self.discovered=identity,str(node)
        else:need(identity==self.identity and str(node)==self.discovered,"original-root-or-data-device-changed")
        return identity
    def resolved_node(self):
        self._devices()
        return self.discovered
    def check(self):
        root,data,parts=self._devices()
        # No web/cloud registration and no command lines are exported.
        # Denial reading an extant process is a blocker, not evidence of
        # absence. Ignore only genuine process exits during enumeration.
        seen_self=False
        for p in Path("/proc").iterdir():
            if not p.name.isdecimal():continue
            try:
                mounts=fs_readback((p/"mountinfo").read_text())
                comm=(p/"comm").read_bytes()
                cgroup=(p/"cgroup").read_bytes()
            except (FileNotFoundError,ProcessLookupError):continue
            try:executable=os.readlink(p/"exe")
            except (FileNotFoundError,ProcessLookupError):executable=""
            ours=p.name==str(os.getpid())
            seen_self|=ours
            if not ours:
                need(executable not in self.stock_exec,"existing-stock-runtime-process")
            # No /proc/PID/cmdline or process environment is read. Command
            # name, known executable and unit path suffice for this stock lane.
            labels=os.fsencode(executable)+b"\0"+comm
            inactive_namespace(mounts,parts,labels,cgroup,ours)
            # Also refuse any direct writable open of the original whole
            # device or its partitions, even when it is not mounted.
            try: fds=list((p/"fd").iterdir())
            except (FileNotFoundError,ProcessLookupError):continue
            for fd in fds:
                try:
                    q=fd.stat()
                    if not stat.S_ISBLK(q.st_mode):continue
                    dev=f"{os.major(q.st_rdev)}:{os.minor(q.st_rdev)}"
                    if dev not in parts:continue
                    info=(p/"fdinfo"/fd.name).read_text().splitlines()
                    flags=[z.split()[1] for z in info if z.startswith("flags:")]
                    need(len(flags)==1 and int(flags[0],8)&os.O_ACCMODE==os.O_RDONLY,
                         "original-state-has-a-direct-writable-device-handle")
                except (FileNotFoundError,ProcessLookupError):continue
        need(seen_self,"process-or-mount-namespace-readback-incomplete")
        return root
    def locations(self):
        root,_,parts=self._devices()
        own=fs_readback(Path("/proc/self/mountinfo").read_text())
        staging=[r for r in own if r["target"]=="/run"]
        need(len(staging)==1 and staging[0]["fs"]=="tmpfs" and staging[0]["dev"] not in parts
             and "rw" in staging[0]["vfs"],"no-safe-root-local-run-tmpfs")
        hold_dev=lambda path:f"{os.major(path.stat().st_dev)}:{os.minor(path.stat().st_dev)}"
        for parent in (Path("/opt"),Path("/var/lib")):
            safe_dir(parent,0)
            need(hold_dev(parent)==root,"persistent-stage-outside-verified-root-volume")
        safe_dir(Path("/run"),0)
        return root,staging[0]["dev"]
    def owns(self,path,storage):
        expected=self.locations()[1 if storage=="run" else 0]
        s=path.stat()
        need(f"{os.major(s.st_dev)}:{os.minor(s.st_dev)}"==expected,"stage-path-is-not-on-approved-boot-storage")

def regular_noreplace(dst,raw,mode):
    d=safe_dir(dst.parent)
    fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    temp=".boot-stage-"+__import__("secrets").token_hex(12)
    try:
        f=os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,mode,dir_fd=fd)
        try:
            with os.fdopen(f,"wb") as w:
                w.write(raw);w.flush();os.fchmod(w.fileno(),mode);os.fsync(w.fileno())
            os.link(temp,dst.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
            os.fsync(fd)
        finally:os.unlink(temp,dir_fd=fd)
    finally:os.close(fd)

def rename_noreplace(old,new):
    need(old.parent==new.parent,"cross-boot-stage-rename")
    d=safe_dir(old.parent)
    fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fn=CDLL(None,use_errno=True).renameat2
        fn.argtypes=(c_int,c_char_p,c_int,c_char_p,c_uint);fn.restype=c_int
        r=fn(fd,os.fsencode(old.name),fd,os.fsencode(new.name),1)
        if r:raise OSError(get_errno(),os.strerror(get_errno()))
        os.fsync(fd)
    finally:os.close(fd)

def ensure_dir(p,mode,fence,where):
    safe_dir(p.parent);fence.owns(p.parent,where)
    if not os.path.lexists(p):
        p.mkdir(mode)
        fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fchmod(fd,mode);os.fsync(fd)
        finally:os.close(fd)
    safe_dir(p,mode=mode)
    fence.owns(p,where)

def verify_stock(root):
    root=safe_dir(root)
    manifest=read(root/"MANIFEST.json",4*1024*1024,STOCK_MANIFEST)
    m=decode(manifest)
    need(m["activation"] is False and m["authority"] is None and m["genesis"] is None
         and m["runtime"]==STOCK_RUNTIME,"inactive-stock-metadata-disagrees")
    seen={}
    for p in root.rglob("*"):
        s=p.lstat()
        need(s.st_uid==os.geteuid() and not s.st_mode&0o022 and not p.is_symlink()
             and (p.is_file() or p.is_dir()),"unsafe-installed-stock-entry")
        if p.is_file() and p!=root/"MANIFEST.json":seen[str(p.relative_to(root))]=h(p.read_bytes())
    need(seen==m["files"] and len(seen)==1448,"installed-stock-1448-inventory-disagrees")
    return root,seen

LAUNCH_BYTES={
    "pending-recovery-guest":b"#!/bin/sh\nset -eu\n[ \"$#\" -eq 0 ] || exit 64\n# This uses the existing privileged staging route; it creates no permission.\nexec /usr/bin/sudo -n -- /usr/bin/unshare --mount --propagation private -- /opt/sovereign/pending-kit/python/bin/python3.12 -ISB /opt/sovereign/pending-field/pending_recovery_guest.py\n",
    "pending-recovery-stage":b"#!/bin/sh\nset -eu\n[ \"$#\" -eq 0 ] || exit 64\nexec /usr/bin/sudo -n -- /opt/sovereign/pending-kit/python/bin/python3.12 -ISB /opt/sovereign/pending-field/pending_stage_guest.py\n",
}

class Layout:
    def __init__(self,opt=OPT,run=RUN,var=VAR):
        self.opt,self.run,self.var=opt,run,var
        self.kit=opt/"pending-kit"
        self.field=opt/"pending-field";self.ctrl=opt/"pending-controller"
        self.proof=opt/"pending-proof";self.public=run/"prerequisites"
        self.stage=run/"operator";self.mount=run/"original-state"
        self.lock=run/"device-locks";self.claim=var/"claims"
        self.boot=run/"bootstrap.json"

def verify_manifest(raw,bundle,layout,now):
    m=exact(decode(raw),("schema","case","installed_kit","inventory"))
    need(m["schema"]=="community-00001-root-only-guest-stage/1","unknown-installer-schema")
    cfg=exact(m["case"],("seat","run","identity","runtime","stop","frame_bytes","observation_sha","review_sha",
                        "approval_sha","provider_plan_sha","node","volume","root_volume"))
    i=exact(cfg["identity"],("host","volume","host_fingerprint","binding","journal"))
    need(all(pin(v) for v in i.values()) and all(pin(cfg[k]) for k in ("run","observation_sha","review_sha",
         "approval_sha","provider_plan_sha")) and cfg["seat"] in SEATS and cfg["runtime"]==STOCK_RUNTIME,
         "unknown-root-stage-scope-or-runtime")
    need(type(cfg["stop"]) is type(cfg["frame_bytes"]) is int and now<cfg["stop"]
         and 0<cfg["frame_bytes"]<=0xffffffff,"outside-exact-provider-window")
    need(all(type(cfg[k]) is str and re.fullmatch(r"vol-(?:[0-9a-f]{8}|[0-9a-f]{17})",cfg[k])
             for k in ("volume","root_volume")) and cfg["volume"]!=cfg["root_volume"] and
         i["volume"]==h(canonical({"volume":cfg["volume"]})),"root-cannot-be-original-state")
    need(cfg["node"] is None or (type(cfg["node"]) is str and
         re.fullmatch(r"/dev/nvme[0-9]+n[0-9]+",cfg["node"]) is not None),"invalid-original-state-node-pin")
    inv=exact(m["inventory"],GROUPS)
    safe_dir(bundle)
    need({p.name for p in bundle.iterdir()}==set(GROUPS),"unexpected-code-only-package-root")
    bytes_={}
    for g,want in GROUPS.items():
        entries=exact(inv[g],want)
        src=safe_dir(bundle/g)
        need({p.name for p in src.iterdir()}==want,"unreviewed-installer-source-entry")
        bytes_[g]={n:read(src/n,16*1024*1024,sha) for n,sha in entries.items()}
    need(bytes_["launcher"]==LAUNCH_BYTES and inv["controller"]==CONTROLLER_PINS and inv["proof"]["guarded_h2_round.py"]==STRICT304 and
         inv["proof"]["reconcile.py"]==WAL and inv["prerequisites"]["plan.json"]==cfg["observation_sha"]
         and inv["prerequisites"]["review.zip"]==cfg["review_sha"],"wrong-stock-dependency-or-launcher")
    original=decode(bytes_["prerequisites"]["plan.json"])
    need(original["h3"] is None and original["renewed_sha256"] is None and
         all(original["h2_pins"][key]==inv["prerequisites"][file] for key,file in
             (("h1_raw_sha256","h1-seal.json"),("h2_raw_sha256","h2-seal.json"),
              ("h2_retained_sha256","retained.json"))),"root-stage-is-not-exact-persisted-H2-plan")
    guest=dict(cfg,claim_root=str(layout.claim),prerequisites=str(layout.public),kit=str(layout.kit),
               controller_source=str(layout.ctrl),source_pins=inv["controller"],
               wal=str(layout.proof/"reconcile.py"),strict304=str(layout.proof/"guarded_h2_round.py"),
               mount=str(layout.mount),lock_root=str(layout.lock))
    source=Path(m["installed_kit"])
    return guest,source,bytes_

def checked_existing(target,entries,dir_mode,file_mode):
    safe_dir(target,mode=dir_mode)
    need({p.name for p in target.iterdir()}==set(entries),"qualified-existing-stage-file-set-differs")
    for n,raw in entries.items():
        p=target/n
        need(stat.S_IMODE(p.lstat().st_mode)==file_mode and read(p,16*1024*1024)==raw,
             "existing-stage-differs; never-replace-it")

def publish_group(target,entries,dir_mode,file_mode,fence,where):
    safe_dir(target.parent);fence.owns(target.parent,where)
    if os.path.lexists(target):
        checked_existing(target,entries,dir_mode,file_mode)
        fence.owns(target,where)
        return
    tmp=Path(tempfile.mkdtemp(prefix=".pending-boot-stage-",dir=target.parent))
    try:
        for n,raw in entries.items():regular_noreplace(tmp/n,raw,file_mode)
        os.chmod(tmp,dir_mode)
        fence.check();fence.owns(tmp,where)
        rename_noreplace(tmp,target)
    finally:
        if tmp.is_dir():
            os.chmod(tmp,0o700)
            shutil.rmtree(tmp)
    checked_existing(target,entries,dir_mode,file_mode)

def provision_kit(source,want,target,fence):
    fence.owns(source,"boot");fence.owns(target.parent,"boot")
    if os.path.lexists(target):
        actual,w=verify_stock(target)
        need(w==want,"existing-fixed-kit-bytes-differ")
        fence.owns(actual,"boot")
        return
    tmp=Path(tempfile.mkdtemp(prefix=".pending-stock-copy-",dir=target.parent))
    try:
        # Copy only the exact independently authenticated manifest inventory
        # from the existing root-installed kit, not the directory as a blob.
        all_={**want,"MANIFEST.json":STOCK_MANIFEST}
        for rel,x in all_.items():
            a=source/rel
            stat_=a.lstat()
            need(not a.is_symlink() and a.is_file(),"installed-kit-file-type-changed")
            b=read(a,max(stat_.st_size,1),x,allow_empty=True)
            dest=tmp/rel
            dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            regular_noreplace(dest,b,0o555 if stat_.st_mode&0o111 else 0o444)
        verify_stock(tmp)
        for d in sorted((p for p in tmp.rglob("*") if p.is_dir()),key=lambda p:len(p.parts),reverse=True):
            os.chmod(d,0o555)
        os.chmod(tmp,0o555)
        fence.check()
        rename_noreplace(tmp,target)
    finally:
        if tmp.is_dir():
            for d in [tmp,*(p for p in tmp.rglob("*") if p.is_dir())]:os.chmod(d,0o700)
            shutil.rmtree(tmp)
    verify_stock(target)

def install(case,source,files,layout,fence,preview=True,stock_check=verify_stock,kit_install=provision_kit):
    fence.check()
    fence.locations()
    kit,stock=stock_check(source)
    fence.owns(kit,"boot")
    if preview:return {"mode":"read-only-preview","seat":case["seat"],"stock_inventory":len(stock),
                       "original_mutation":False,"AWS":False,"activation":False}
    ensure_dir(layout.opt,0o755,fence,"boot")
    ensure_dir(layout.var,0o700,fence,"boot")
    ensure_dir(layout.claim,0o700,fence,"boot")
    ensure_dir(layout.run,0o700,fence,"run")
    for p in (layout.lock,layout.stage,layout.mount):ensure_dir(p,0o700,fence,"run")
    need(not any(layout.stage.iterdir()) and not any(layout.mount.iterdir()),
         "existing-operation-stage-or-original-mount-not-empty")
    kit_install(kit,stock,layout.kit,fence)
    for g,target,mode,file in (("field",layout.field,0o500,0o400),
                               ("controller",layout.ctrl,0o700,0o400),("proof",layout.proof,0o500,0o400),
                               ("prerequisites",layout.public,0o700,0o600)):
        publish_group(target,files[g],mode,file,fence,"run" if g=="prerequisites" else "boot")
    for n,raw in files["launcher"].items():
        fence.check()
        dst=layout.opt/n
        if os.path.lexists(dst):
            need(stat.S_IMODE(dst.lstat().st_mode)==0o555 and read(dst,4096)==raw,
                 "existing-fixed-launcher-differs")
        else:regular_noreplace(dst,raw,0o555)
    fence.check()
    fence.owns(layout.run,"run")
    data=canonical(dict(case,node=fence.resolved_node()))+b"\n"
    if os.path.lexists(layout.boot):
        need(stat.S_IMODE(layout.boot.lstat().st_mode)==0o600 and read(layout.boot,65536)==data,
             "existing-bootstrap-marker-differs")
    else:regular_noreplace(layout.boot,data,0o600)
    return {"mode":"root-only-staged","seat":case["seat"],"stock_inventory":len(stock),
            "original_mutation":False,"AWS":False,"activation":False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("preflight","stage"))
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--expected-manifest-sha",required=True)
    p.add_argument("--code-only-bundle",type=Path,required=True)
    a=p.parse_args()
    try:
        need(os.geteuid()==0,"existing-privileged-boot-bootstrap-needed")
        need(a.manifest.is_absolute() and a.manifest.resolve()==a.manifest and pin(a.expected_manifest_sha)
             and stat.S_IMODE(a.manifest.lstat().st_mode)==0o600,
             "independent-host-install-pin-needed")
        safe_dir(a.code_only_bundle,mode=0o700)
        layout=Layout()
        case,src,files=verify_manifest(read(a.manifest,65536,a.expected_manifest_sha),
                                       a.code_only_bundle,layout,int(__import__("time").time()))
        print(json.dumps(install(case,src,files,layout,BootFence(case,src),preview=a.mode=="preflight"),sort_keys=True))
    except Exception:
        raise SystemExit("HOLD: original/root identity, no-writer proof or immutable stage failed; no activation.") from None

if __name__=="__main__":main()
