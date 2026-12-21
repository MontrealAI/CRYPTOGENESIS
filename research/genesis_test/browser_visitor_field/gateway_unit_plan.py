"""Render a transient 8443 signer-free gateway unit. No side effects."""
from ipaddress import IPv4Address
import argparse,hashlib,json,os,pwd,re,stat,time
from pathlib import Path
SYSTEMD="/usr/bin/systemd-run"
PYTHON="/usr/bin/python3"
BASE=Path("/run/omega-00001-visitor")
GATEWAY_SHA="a271537e9dbd08edbd71f37c20505121ad19dcf49fc3d83ddb76a47ff73c387a"
RE=re.compile(r"[0-9a-f]{64}")
HARDENING=("NoNewPrivileges=yes","ProtectSystem=strict","ProtectHome=yes","PrivateDevices=yes",
           "PrivateTmp=yes","ProtectClock=yes","ProtectKernelTunables=yes","ProtectKernelModules=yes",
           "ProtectKernelLogs=yes","ProtectControlGroups=yes","RestrictAddressFamilies=AF_INET AF_UNIX",
           "RestrictSUIDSGID=yes","RestrictNamespaces=yes","LockPersonality=yes","UMask=0077",
           "CapabilityBoundingSet=","Restart=no","TimeoutStopSec=8s","LimitCORE=0",
           "StandardError=null","StandardOutput=null")
def require(b):
    if not b: raise ValueError("gateway service plan invalid")
def render(pl,now):
    require(set(pl)=={"scope","private_bind","public_ip","origin","edge_expires","aws_stop","gateway_sha","service_account","ready"})
    s=pl["scope"]
    account=pl["service_account"]
    require(account in ("ubuntu","sovereign-edge"))
    require(type(s) is str and RE.fullmatch(s) and pl["gateway_sha"]==GATEWAY_SHA)
    require(type(now) is int and type(pl["edge_expires"]) is int and type(pl["aws_stop"]) is int
        and now<pl["edge_expires"] and pl["edge_expires"]+8<=pl["aws_stop"] and pl["aws_stop"]-now<=7200)
    require(set(pl["ready"])=={"scope","stop_readback","certificate_ip_san","acme_closed"} 
        and pl["ready"]["scope"]==s and all(pl["ready"][n] is True for n in ("stop_readback","certificate_ip_san","acme_closed")))
    public,private=IPv4Address(pl["public_ip"]),IPv4Address(pl["private_bind"])
    require(public.is_global and private.is_private and not (private.is_loopback or private.is_link_local)
        and not private.is_unspecified and not private.is_reserved and pl["origin"]==f"https://{public}:8443")
    root=BASE/s
    unit="omega-00001-private-"+s[:20]
    props=HARDENING+(f"RuntimeMaxSec={pl['edge_expires']-now}s",f"ReadWritePaths={root/'mailbox'}")
    argv=[SYSTEMD,"--unit="+unit,"--service-type=exec","--uid="+account,"--gid="+account]
    argv += ["--property="+x for x in props]
    argv += ["--",PYTHON,"-IB",str(root/"gateway.py"),"serve","--authorized-private-test",
             "--config",str(root/"runtime.json"),"--bind",str(private),"--port","8443",
             "--cert",str(root/"tls/fullchain.pem"),"--key",str(root/"tls/key.pem")]
    return {"scope":s,"unit":unit,"argv":argv}
def digest(fd,n):
    with os.fdopen(os.open(fd,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as f:
        st=os.fstat(f.fileno());require(stat.S_ISREG(st.st_mode) and 0<st.st_size<=n)
        data=f.read(n+1)
    require(len(data)==st.st_size)
    return data
def main():
    p=argparse.ArgumentParser()
    p.add_argument("plan",type=Path);p.add_argument("sha256")
    a=p.parse_args()
    source=digest(a.plan,16384);require(hashlib.sha256(source).hexdigest()==a.sha256)
    plan=json.loads(source)
    arm=render(plan,int(time.time()))
    root=BASE/plan["scope"]
    require(root.resolve()==root and root.is_dir())
    account=pwd.getpwnam(plan["service_account"])
    require(account.pw_uid!=0 and root.stat().st_uid==account.pw_uid)
    for filename in ("runtime.json","tls/key.pem"):
        item=(root/filename).lstat()
        require(stat.S_ISREG(item.st_mode) and item.st_uid==account.pw_uid and item.st_mode&0o077==0)
    require(hashlib.sha256(digest(root/"gateway.py",131072)).hexdigest()==GATEWAY_SHA)
    cfg=json.loads(digest(root/"runtime.json",16384))
    require(cfg["scope"]==plan["scope"] and cfg["expires"]==plan["edge_expires"]
        and cfg["mailbox"]==str(root/"mailbox") and cfg["proofs"]==str(root/"proofs") and cfg["build"]==str(root/"build"))
    print(json.dumps(arm,separators=(",",":")))
if __name__=="__main__":
    try: main()
    except (ValueError,OSError,TypeError,KeyError,AttributeError): raise SystemExit("Private gateway service plan refused.")
