"""Offline validation/rendering of an existing H2 trial's readiness evidence."""
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
import argparse, json, os, re, stat, sys, time

NAMES=("stock-image","history","guest-dependencies","owner-helper","gateway","controls","channel")
SEATS=tuple(f"seat-{n}" for n in "abcd")
RUNTIME="b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984"

def require(val,why):
    if not val: raise ValueError(why)

def hexpin(v):
    return type(v) is str and re.fullmatch(r"[0-9a-f]{64}",v)

def object_pairs(pairs):
    d=dict(pairs)
    require(len(d)==len(pairs),"duplicate evidence field")
    return d

def read_pin(path, pin, cap=3<<20):
    require(hexpin(pin),"independent byte digest required")
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW),"rb") as f:
        st=os.fstat(f.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid() and not st.st_mode&0o077
                and 0<st.st_size<=cap,"private regular bounded evidence required")
        b=f.read(cap+1)
    require(len(b)==st.st_size and sha256(b).hexdigest()==pin,"evidence no longer matches independent pin")
    return json.loads(b,object_pairs_hook=object_pairs)

def fields(d,keys):
    return type(d) is dict and set(d)==set(keys.split())

def check(e,now):
    require(fields(e,"schema run_id before stop_at gateway validators expected_origin expected_app_sha256 checkpoint_tip source_pins observations")
            and e["schema"]=="community-00001-preprompt-readiness/1"
            and hexpin(e["run_id"]) and hexpin(e["expected_app_sha256"])
            and type(e["before"]) is int and type(e["stop_at"]) is int and e["before"]<=now<e["stop_at"]
            and type(e["checkpoint_tip"]) is str and re.fullmatch("[a-f0-9]{96}:[a-f0-9]{96}",e["checkpoint_tip"]),
            "exact approved run or operating interval unavailable")
    ids=e["validators"]
    require(set(ids)==set(SEATS) and len(set(ids.values()))==4
            and e["gateway"] not in ids.values()
            and all(type(n) is str and re.fullmatch("i-[a-f0-9]{17}",n) for n in [e["gateway"],*ids.values()]),
            "expected four existing validators and one existing gateway")
    origin=e["expected_origin"]; u=urlsplit(origin)
    require(u.scheme=="https" and u.hostname and u.port==8443 and not any([u.path,u.username,u.password,u.query,u.fragment])
            and u.netloc==origin.removeprefix("https://"),"exact single private HTTPS origin")
    pins=e["source_pins"]; obs=e["observations"]
    require(set(pins)==set(obs)==set(NAMES) and all(hexpin(v) for v in pins.values()),"missing independent observation")
    for k,row in obs.items():
        require(type(row) is dict and row.get("artifact_sha256")==pins[k] and row.get("run_id")==e["run_id"]
                and type(row.get("seen")) is int and 0<row["seen"]<=now,"wrong evidence digest, run or time")
    r=obs["stock-image"]
    require(r.get("runtime")==RUNTIME and r.get("modules")==770 and r.get("inventory")==1448
            and r.get("authenticated") is True and r.get("disabled_check") is True and r.get("prebuilt") is True,
            "authenticate and stage the existing prebuilt Ubuntu kit before prompting")
    r=obs["history"]
    require(r.get("height")==2 and r.get("tip")==e["checkpoint_tip"] and r.get("independent_replay") is True
            and r.get("staged") is True,"pre-stage the exact independently replayed H2 history")
    r=obs["guest-dependencies"]
    require(r.get("staged") is True and r.get("manifest_verified") is True and r.get("renewal_pending") is True
            and set(r.get("seats",[]))==set(SEATS),"pre-stage invariant H2 guest dependencies without claiming restore")
    r=obs["owner-helper"]
    require(r.get("inert") is True and r.get("transport_verified") is True
            and r.get("owner_start_marker_absent") is True,"prepare owner dependencies and private exchange before unlock")
    r=obs["gateway"]
    require(e["before"]<=r["seen"] and r.get("origin")==origin and r.get("peer_verified") is True
            and r.get("https_status")==200 and r.get("app_sha256")==e["expected_app_sha256"]
            and r.get("read_only") is True,"verify actual private HTTPS app and read-only state without posting")
    r=obs["controls"]
    require(e["before"]<=r["seen"] and r.get("independent_readback") is True and r.get("cash_increment_zero") is True
            and r.get("edge_aws_stop")==e["stop_at"] and r.get("temporary_cleanup_enabled") is True
            and type(r.get("validator_aws_stop")) is int and now<r["validator_aws_stop"]<=r["edge_aws_stop"]
            and set(r.get("covered",[]))=={e["gateway"],*ids.values()},"real exact-five STOP / cleanup readback")
    r=obs["channel"]
    require(e["before"]<=r["seen"] and r.get("known_hosts_verified") is True and r.get("actual_socket_path_verified") is True
            and set(r.get("socket_paths",{}))==set(SEATS),"known-host authenticated short actual socket path check")
    # sockaddr_un.sun_path is a Linux ABI limit, not an application traffic/time limit.
    for n,p in r["socket_paths"].items():
        require(type(p) is str and p.startswith("/") and len(os.fsencode(p))<108
                and Path(p).name==n+".socket" and Path(p).parent!=Path("/"),
                "unusable local UNIX socket path; shorten the socket directory")
    require(len(set(r["socket_paths"].values()))==4,"four distinct control sockets")
    return {"run_id":e["run_id"],"height":2,"next":"Existing operator may begin its already-approved local witness step.",
            "evidence_only":True}

def cutoff(e, cp, now):
    check(e,now)
    require(fields(cp,"schema statement approvals") and cp["schema"]=="cryptogenesis.checkpoint-bundle.v1",
            "stock checkpoint bundle required")
    s=cp["statement"]
    require(s["block_id"]==e["checkpoint_tip"] and s["height"]==2 and type(s["issued_at"]) is int
            and type(s["valid_until"]) is int and s["issued_at"]<=now<s["valid_until"],
            "exact renewed signed H2 floor and current expiry required")
    aws=e["observations"]["controls"]["validator_aws_stop"]
    # Stock prepare/guest compares strictly with valid_until; existing bootstrap
    # requires AWS STOP 30 seconds after guest STOP. No new timing cap is added.
    guest=min(s["valid_until"]-1,aws-30)
    require(now<guest,"checkpoint or approved AWS STOP does not cover a remaining guest interval")
    return {"guest_stop":guest,"aws_stop":aws,"valid_until":s["valid_until"],
            "qualification":"arithmetic only; run stock r3 prepare to authenticate proof and effective guest bounds"}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=["preprompt","cutoff"])
    p.add_argument("evidence",type=Path);p.add_argument("evidence_sha")
    p.add_argument("checkpoint",type=Path,nargs="?");p.add_argument("checkpoint_sha",nargs="?")
    a=p.parse_args()
    try:
        e=read_pin(a.evidence,a.evidence_sha,65536); now=int(time.time())
        if a.phase=="preprompt":
            require(a.checkpoint is a.checkpoint_sha is None,"no owner proof needed before prompt")
            v=check(e,now)
        else: v=cutoff(e,read_pin(a.checkpoint,a.checkpoint_sha),now)
        print(json.dumps(v,sort_keys=True))
    except (AttributeError,TypeError,KeyError,OSError,ValueError):
        sys.exit("Readiness evidence incomplete. Do not prompt until the existing prerequisite is verified.")

if __name__=="__main__":main()
