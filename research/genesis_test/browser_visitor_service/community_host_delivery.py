"""Root-local delivery to tmpfs through the authenticated host transport.
No remote path selection. Preserve authorization claims until host STOP.
"""
import base64,hashlib,json,os,pwd,re,signal,socket,stat,sys,time,zlib,resource
from pathlib import Path
KIT=Path("/opt/sovereign/pending-kit")
PINS={"seat":"25dd210fdce9721ebed43c4c9d8119af0e15308411a1b012bb6f7ee597c6d66c",
      "edge":"89e5c7e46993ba88f52df19b97b040f6812175748b3c9ae8d88bd2096d9039e1"}
def check(v):
    if not v:raise ValueError("host delivery held")
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(d):return sha(json.dumps(d,sort_keys=True,separators=(",",":")).encode())
def root(run):
    check(re.fullmatch("[0-9a-f]{64}",run))
    return Path("/run")/("community-public-"+run[:12])/run
def read(size):
    result=bytearray()
    while len(result)<size:
        part=os.read(0,min(65536,size-len(result)))
        check(part)
        result.extend(part)
    return bytes(result)
def inventory(files):
    return pin({k:sha(v) for k,v in files.items()})
def unpack(payload,role):
    raw=zlib.decompress(payload)
    check(len(raw)<64<<20)
    files={k:base64.b64decode(v,validate=True) for k,v in json.loads(raw).items()}
    check(inventory(files)==PINS[role])
    for n in files:check(re.fullmatch(r"[a-zA-Z0-9_.\-/]+",n) and ".." not in n and not n.startswith("/"))
    return files
def pack(directory,role):
    files={str(f.relative_to(directory)):f.read_bytes() for f in directory.rglob("*") if f.is_file()}
    check(inventory(files)==PINS[role])
    return zlib.compress(json.dumps({k:base64.b64encode(v).decode() for k,v in files.items()}).encode(),3)
def confirm(directory,role):
    files={}
    for f in directory.rglob("*"):
        s=f.lstat()
        check(f.resolve()==f and s.st_uid==0 and not s.st_mode&0o022)
        if stat.S_ISDIR(s.st_mode):continue
        check(stat.S_ISREG(s.st_mode) and s.st_nlink==1)
        files[str(f.relative_to(directory))]=f.read_bytes()
    check(inventory(files)==PINS[role])
def main(mode,run,end,cfg_pin,wire_pin,length):
    end,length=int(end),int(length)
    check(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and os.geteuid()==0)
    check(0<end-time.time()<=3600 and 0<length<48<<20)
    signal.setitimer(signal.ITIMER_REAL,end-time.time())
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.umask(0o077)
    home=root(run)
    check(any(line.split()[4]=="/run" and " - tmpfs " in line for line in Path("/proc/self/mountinfo").read_text().splitlines()))
    wire=read(length)
    check(sha(wire)==wire_pin)
    size=int.from_bytes(wire[:4],"big")
    check(0<size<16384)
    cfg=json.loads(wire[4:4+size])
    data=wire[4+size:]
    check(pin(cfg)==cfg_pin and cfg["run"]==run and cfg["stop"]==end)
    if mode in ("edge","seat"):
        files=unpack(data,mode)
        home.parent.mkdir(mode=0o700)
        home.mkdir(mode=0o700)
        code=home/"code"
        code.mkdir(mode=0o700)
        if mode=="edge":
            group=pwd.getpwnam("sovereign-edge").pw_gid
            check(group>0)
        for n,raw in files.items():
            path=code/n
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as f:f.write(raw)
        if mode=="edge":
            for p in [home.parent,home,code,*code.rglob("*")]:
                os.chown(p,0,group)
                p.chmod(0o750 if p.is_dir() else 0o440)
        else:
            for n in ("review.zip","wal.py","Community-00001-H5-Proof.tgz"):
                with (home/n).open("xb") as f:f.write(files[n])
            for n in ("authorizations","state"):(home/n).mkdir(mode=0o700)
            locks=Path("/run/community-public-seat-locks")
            locks.mkdir(mode=0o700,exist_ok=True)
            check(cfg["mount"]==str(home/"state") and cfg["lock_root"]==str(locks))
    else:check(mode=="deposit")
    for p in (home.parent,home,home/"code"):
        check(p.resolve()==p and p.stat().st_uid==0 and not p.stat().st_mode&0o022)
    confirm(home/"code","edge" if mode=="edge" else "seat")
    if mode=="edge":
        edge(home,run,end,cfg,data)
        return
    check(Path(sys.executable).resolve()==KIT/"python/bin/python3.12")
    check(cfg["control"]==str(home) and cfg["kit"]==str(KIT))
    sys.path.insert(0,str(home/"code"))
    from pinned_stock_bootstrap import attach_stock_baseline
    attach_stock_baseline(KIT)
    from community_guest_entry import launch,deposit
    if mode=="deposit":
        print(deposit(cfg,cfg_pin,data,sha(data)),flush=True)
        return
    check(os.stat("/proc/self/ns/mnt").st_ino!=os.stat("/proc/1/ns/mnt").st_ino)
    launch(cfg,cfg_pin,lambda r,t:r==run and t==end and not os.path.lexists(home/"STOP"))

def edge(home,run,end,cfg,data):
    account=pwd.getpwnam("sovereign-edge")
    check(account.pw_uid>0 and account.pw_gid>0)
    listener=socket.socket()
    listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    listener.bind(("0.0.0.0",443))
    listener.listen(32)
    os.setgroups([])
    os.setgid(account.pw_gid)
    os.setuid(account.pw_uid)
    os.chdir(home)
    sys.path.insert(0,str(home/"code"))
    from community_edge_service import run as serve
    from community_multiplex import channels
    enabled=lambda:time.time()<end and not os.path.lexists(home/"STOP")
    watch,settlement,publication=channels(sys.stdin.buffer,sys.stdout.buffer,end,enabled)
    tls=Path("/run/omega-00001-visitor")/run/"tls"
    serve(listener=listener,source=cfg["source"],cert=tls/"fullchain.pem",key=tls/"key.pem",
          run=run,client=cfg["client"],server=cfg["server"],stop=end,watch=watch,
          settlement=settlement,publication=publication,enabled=enabled,root=home/"code/reader",
          modules=home/"code/public",module_pin=cfg["module_pin"],ip=cfg["ip"],room=cfg["room"])

if __name__=="__main__":main(*sys.argv[1:])
