"""Fixed private diagnostic transport for a verified H45 boot scope.

Builds a read-only SSH command, never invokes it. The root program only
publishes the narrowed diagnostic inputs in a private mount namespace,
calls the pinned bootstrap in preflight mode and removes its own tmpfs
after verifying no mounted descendant remains. There is no active mode.
"""
import hashlib
import io
import json
import re
import shlex
import tarfile

from fresh_h45_delivery import BOOT as BOOTSTRAP, SOURCE
from fresh_h45_preflight_inputs import BOOT_SOURCE, KIT, ROOT
from seat_preflight_h3 import WAL_SOURCE
from fresh_h45_preflight_inputs import REVIEW

PARSER=r'''
CAP=16<<20
NAMES={"bootstrap.json","provider/stop-readback.json","data/public-profile.json",
       "data/seal-1.json","data/seal-2.json","data/seal-3.json","data/witnessed-3.json",
       "data/review.zip","data/wal.py","data/h3-readback.json"}
def need(ok):
    if not ok:raise ValueError("unverified private H3 preview wire")
def h(b):
    return hashlib.sha256(b).hexdigest()
def pin(v):
    return isinstance(v,str) and re.fullmatch(r"[a-f0-9]{64}",v) is not None
def parse(raw):
    def pairs(seq):
        doc={}
        for k,v in seq:
            need(k not in doc)
            doc[k]=v
        return doc
    doc=json.loads(raw,object_pairs_hook=pairs)
    need(raw==json.dumps(doc,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                         allow_nan=False).encode()+b"\n")
    return doc
def unpack(wire,wire_pin,boot_pin,run,seat,decision,source,walsrc,review):
    need(len(wire)%512==0 and 0<len(wire)<=CAP and h(wire)==wire_pin
         and all(pin(x) for x in (wire_pin,boot_pin,run,decision,source,walsrc,review))
         and seat in ("seat-a","seat-b","seat-c","seat-d"))
    files={}
    with tarfile.open(fileobj=io.BytesIO(wire),mode="r:") as archive:
        for item in archive:
            need(item.name in NAMES and item.name not in files and item.type==tarfile.REGTYPE
                 and not item.pax_headers and not item.issparse() and 0<item.size<=3<<20)
            payload=archive.extractfile(item).read(item.size+1)
            need(len(payload)==item.size)
            files[item.name]=payload
    need(set(files)==NAMES and h(files["bootstrap.json"])==boot_pin
         and h(files["data/wal.py"])==walsrc and h(files["data/review.zip"])==review)
    cfg=parse(files["bootstrap.json"])
    guest=cfg["guest_config"]
    need(cfg["renewed_sha256"] is None and cfg["source_pin"]==source
         and cfg["source_dir"]=="/opt/sovereign/h45-inactive/sources"
         and guest["scope"]["run"]==run and guest["seat"]==seat
         and guest["scope"]["decision"]==decision
         and guest["kit"]=="/opt/sovereign/pending-kit"
         and guest["control"]=="/run/sovereign-h4/data"
         and guest["mount"]=="/run/sovereign-h4/original-state"
         and guest["lock_root"]=="/run/sovereign-h4/device-locks"
         and guest["claim_root"]=="/run/sovereign-h4/unused-claims"
         and cfg["provider"]==h(files["provider/stop-readback.json"])
         and guest["readback_plan_pin"]==h(files["data/h3-readback.json"]))
    proofs=cfg["proofs"]
    need(proofs["profile"]==h(files["data/public-profile.json"])
         and proofs["owner_proof"]==h(files["data/witnessed-3.json"])
         and proofs["seals"]==[h(files[f"data/seal-{n}.json"]) for n in (1,2,3)])
    return files,cfg
'''
STOCK_ENTRY="import sys,runpy\nclass UniqueStock(list):\n def __setitem__(self,k,v):\n  base=\"/opt/sovereign/pending-kit/candidate/baseline\"\n  if k==slice(None,0,None) and v==[base,\"/opt/sovereign/h45-inactive/sources\"] and self.count(base)==1:\n   self.remove(base)\n  super().__setitem__(k,v)\nsys.path=UniqueStock(sys.path)\nsys.argv=sys.argv[1:]\nrunpy.run_path(sys.argv[0],run_name=\"__main__\")"
REMOTE=r'''
import hashlib,io,json,os,pathlib,re,shutil,stat,subprocess,sys,tarfile,time
''' + PARSER + r'''
wire_pin,boot_pin,run,seat,decision,source,walsrc,review,bootstrap_pin=sys.argv[1:]
root=pathlib.Path("/run/sovereign-h4")
bootstrap=pathlib.Path("/opt/sovereign/h45-inactive/payment_guest_bootstrap.py")
kit="/opt/sovereign/pending-kit/python/bin/python3.12"
def mounts():
    return [(l.split(" - ",1)[0].split()[4],l.split(" - ",1)[1].split()[0])
            for l in pathlib.Path("/proc/self/mountinfo").read_text().splitlines()]
need(os.geteuid()==0 and os.stat("/proc/self/ns/mnt").st_ino!=os.stat("/proc/1/ns/mnt").st_ino
     and mounts().count(("/run","tmpfs"))==1)
s=bootstrap.lstat()
need(bootstrap.resolve()==bootstrap and stat.S_ISREG(s.st_mode) and s.st_uid==0 and not s.st_mode&0o022
     and h(bootstrap.read_bytes())==bootstrap_pin)
files,cfg=unpack(sys.stdin.buffer.read(CAP+1),wire_pin,boot_pin,run,seat,decision,source,walsrc,review)
need(cfg["guest_config"]["not_before"]<=time.time()<cfg["guest_config"]["scope"]["stop"])
os.umask(0o077)
root.mkdir(mode=0o700)
born=root.stat()
try:
    for name in ("data","provider","operator","original-state","device-locks","unused-claims"):
        (root/name).mkdir(mode=0o700)
    for name in sorted(set(files)-{"bootstrap.json"})+["bootstrap.json"]:
        with (root/name).open("xb") as out:
            out.write(files[name]);out.flush();os.fsync(out.fileno())
    result=subprocess.run([kit,"-ISB","-c",STOCK_ENTRY,str(bootstrap),"--approved-read-only-preflight",boot_pin],
                   stdin=subprocess.DEVNULL,check=False)
    if result.returncode:raise SystemExit(result.returncode if 81<=result.returncode<=88 else 89)
finally:
    cur=root.lstat()
    need(stat.S_ISDIR(cur.st_mode) and (cur.st_dev,cur.st_ino)==(born.st_dev,born.st_ino)
         and not any(p==str(root) or p.startswith(str(root)+"/") for p,_ in mounts()))
    shutil.rmtree(root)
'''
# Only fixed exit statuses cross the guest boundary. Never forward exception text.
REPORT_ENTRY=STOCK_ENTRY.rsplit("runpy.run_path(",1)[0]+"""
try:
    runpy.run_path(sys.argv[0],run_name="__main__")
except SystemExit as error:
    reason=error.__context__
    codes={
        "not the previously enrolled seat at the exact retained floor":81,
        "active native journal requires reconciliation, not restore":82,
        "unexpected future native round":83,
        "unexpected native metadata":84,
        "certified history bytes or stored tip differ":85,
        "unexpected future vote or partial native store":86,
        "pending queue is not the clean exact chain":87,
    }
    raise SystemExit(codes.get(str(reason),88)) from None
"""
REMOTE='STOCK_ENTRY='+repr(REPORT_ENTRY)+'\n'+REMOTE
exec(compile(PARSER,'<h4-preview-parser>','exec'))


def preview_wire(files, expected_boot, run, seat, decision):
    need(set(files)==NAMES and all(type(b) is bytes and 0<len(b)<=3<<20 for b in files.values())
         and sum(len(b)+1024 for b in files.values())+10240<=CAP)
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode='w',format=tarfile.USTAR_FORMAT) as arc:
        for name,raw in sorted(files.items()):
            item=tarfile.TarInfo(name);item.size=len(raw);item.mode=0o600
            arc.addfile(item,io.BytesIO(raw))
    b=out.getvalue()
    digest=h(b)
    unpack(b,digest,expected_boot,run,seat,decision,SOURCE,WAL_SOURCE,REVIEW)
    return b,digest


def fixed_preview_command(wire,expected_wire,expected_boot,run,seat,decision):
    unpack(wire,expected_wire,expected_boot,run,seat,decision,SOURCE,WAL_SOURCE,REVIEW)
    return shlex.join(['sudo','-n','--','/usr/bin/unshare','--mount','--propagation','private','--',
                       '/usr/bin/python3','-ISB','-c',REMOTE,expected_wire,expected_boot,
                       run,seat,decision,SOURCE,WAL_SOURCE,REVIEW,BOOTSTRAP])

def claim_preview(directory,*,gate,observed,clock):
    """Bind private H3 readback to the current checked provider and TLS observer."""
    from fresh_h45_preflight_inputs import preflight_files
    from fresh_h45_transport import _pinned_ssh,_claim,provider
    from cryptogenesis.codec import canonical
    from secrets import token_hex
    plan,seat=gate["plan"],gate["seat"]
    transport=gate["transport"]
    start=int(clock())
    challenge=token_hex(32)
    who,obs,route,gateway=observed(challenge)
    need(who["Account"]==transport["account"] and
         provider.digest({"operator":who["Arn"]})==transport["operator"])
    preview=preflight_files(**gate,observation_raw=canonical(obs),route_evidence=route,
                             gateway_instance=gateway,challenge=challenge,earliest=start,now=int(clock()))
    args=(preview["bootstrap_sha"],plan["run"],seat,gate["decision_sha"])
    raw,pin=preview_wire(preview["files"],*args)
    cmd=fixed_preview_command(raw,pin,*args)
    now=int(clock())
    need(start<=now<plan["stop"]["at"])
    argv=_pinned_ssh(transport,plan,seat,cmd,now)
    _claim(directory,gate,"fresh-preview",pin)
    return argv,raw,pin
