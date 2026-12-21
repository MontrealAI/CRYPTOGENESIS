"""Inert per-seat H2 staging, derived from the reviewed controller layout.

No subprocess, mount, credentials, listener or network. The operator supplies
exact independently pinned review/authorization bytes and five-resource STOP
readback through the separate existing bootstrap; no deployment here.
"""
from pathlib import Path
import re
from hashlib import sha256
from typing import Mapping
from cryptogenesis.codec import canonical,loads
from cryptogenesis.wallet import write_json
from cryptogenesis.wallet_storage import private_directory
from h2_restore_readback import decode,verify_h2
from guarded_h2_round import RUNTIME


SEATS=("seat-a","seat-b","seat-c","seat-d")
SOURCES={"seat_resume.py","h2_restore_readback.py","guest-resume.sh","inspect_store.py",
         "reconcile.py","reconcile_guest.py","field_driver.py","commission.py"}


def sha(value): return sha256(value).hexdigest()


def safe_source(path, expected):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size>2<<20:
        raise ValueError("invalid pinned source input")
    raw=p.read_bytes()
    if sha(raw)!=expected: raise ValueError("staged source differs from reviewed build")
    return raw


def stage(root, *, approval_raw, approval_sha256, confirmed_reference, target_raw, review_raw,
          reviewed, roster, cfg, stock, h1_raw,h2_raw,retained_raw,renewed_raw,
          sources:Mapping, source_pins:Mapping, channel_code, channel_pin, now):
    """Build deterministic private artifacts. Never execute scripts from package."""
    a=decode(approval_raw,approval_sha256,65536)
    allowed={"reference","schema","not_before","guest_stop","aws_stop","h2_pins","renewed_sha256",
             "targets_sha256","review_sha256"}
    if (set(a)!=allowed or a["schema"]!="community-00001-h2-visitor-private-restore/1"
        or not confirmed_reference or a["reference"]!=confirmed_reference
        or any(type(a[k]) is not int for k in ("not_before","guest_stop","aws_stop"))
        or not a["not_before"]<=now<a["guest_stop"]<a["aws_stop"]
        or a["aws_stop"]-a["not_before"]>7200 or sha(review_raw)!=a["review_sha256"]):
        raise ValueError("exact approved H2 restore package or authorized outer window differs")
    if set(sources)!=SOURCES or set(source_pins)!=SOURCES:
        raise ValueError("use the reviewed explicit guest dependency map")
    blobs={name:safe_source(sources[name],source_pins[name]) for name in sorted(SOURCES)}
    channel_source=safe_source(channel_code,channel_pin)
    targets=decode(target_raw,a["targets_sha256"],65536)
    if (set(targets)!=set(SEATS) or any(set(t)!={"instance","volume","port"} or
            not re.fullmatch(r"i-[0-9a-f]{17}",t["instance"]) or
            not re.fullmatch(r"vol-[0-9a-f]{17}",t["volume"]) or
            type(t["port"]) is not int or not 10240<=t["port"]<=65535 for t in targets.values()) or
            any(len({t[key] for t in targets.values()})!=4 for key in ("instance","volume","port"))):
        raise ValueError("targets are not distinct members of the exact independently pinned map")
    pins=a["h2_pins"]
    proof=verify_h2(cfg["genesis"],cfg["policy"],stock["c"],pins,h1_raw,h2_raw,retained_raw,
                    renewed_raw,a["renewed_sha256"],now=now)
    if (proof["valid_until"]<=a["guest_stop"] or reviewed["runtime"]!=RUNTIME
            or reviewed["chain_id"]!=proof["chain"] or reviewed["witness_policy_pin"]!=cfg["pin"]
            or reviewed["candidate_genesis_native_digest"]!=pins["genesis_digest"]):
        raise ValueError("exact review/runtime or guest stop exceeds current witness validity")
    profile=stock["digest"](cfg)
    path=Path(root).resolve()
    private_directory(path.parent,"private stage parent required",create=False)
    path.mkdir(mode=0o700)
    channel=path/"cloud-resume-channel.sh"
    channel.write_bytes(channel_source)
    channel.chmod(0o700)
    bindings={}
    for seat in SEATS:
        ident=stock["digest"](roster[seat])
        binding=stock["digest"](dict(runtime=RUNTIME,seat=seat,profile=profile,identity=ident))
        if binding!=reviewed["seat_bindings"][seat]:
            raise ValueError("exact existing enrolled seat binding changed")
        grant=dict(schema="community-test-seat/1",decision="FOUNDER-APPROVED-PRIVATE-TEST",
            seat=seat,runtime=RUNTIME,binding=binding,mode="restore",capacity=cfg["genesis"]["validator_capacity"],
            genesis_sha256=pins["genesis_digest"],chain_id=proof["chain"],policy_pin=cfg["pin"])
        plan=dict(seat=seat,stop_at=a["guest_stop"],approval=grant,approval_digest=stock["digest"](grant),
                  review_sha256=a["review_sha256"],profile=profile,h2_pins=pins,renewed_sha256=a["renewed_sha256"])
        payload=canonical(plan)+b"\n"
        files={**blobs,"review.zip":review_raw,"h1-seal.json":h1_raw,"h2-seal.json":h2_raw,
            "retained.json":retained_raw,"renewed.json":renewed_raw,"plan.json":payload}
        manifest="".join(f"{sha(raw)}  {name}\n" for name,raw in sorted(files.items())).encode()
        seatdir=path/seat
        seatdir.mkdir(mode=0o700)
        for name,raw in files.items():
            f=seatdir/name
            f.write_bytes(raw)
            f.chmod(0o600)
        f=seatdir/"deps.sha"
        f.write_bytes(manifest)
        f.chmod(0o600)
        target=targets[seat]
        write_json(path/(seat+".resume-channel.json"),dict(host=target["instance"],volume=target["volume"],
                   local_port=target["port"],guest_src="/run/omega-resume-"+sha(payload)[:16],
                   guest_sha256=sha(blobs["guest-resume.sh"]),plan_sha256=sha(payload),
                   deps_sha256=sha(manifest),stop_at=a["guest_stop"]))
        expected=dict(status="verified",authority=False,seat=seat,runtime=RUNTIME,
            package_sha256=pins["genesis_digest"],review_sha256=a["review_sha256"],identity=ident,
            profile=profile,binding=binding,stop_at=a["guest_stop"],chain=proof["chain"],height=2,
            tip=proof["tip"],state=proof["state_root"],pending=[],active_round=False,
            runtime_inventory_verified=True,local_fence_verified=True)
        bindings[seat]={"identity":ident,"readback_sha256":sha(canonical(expected)+b"\n"),
                        "preflight_argv":[str(channel),seat,"verify"],"seat_argv":[str(channel),seat,"serve"]}
    channels={"profile":profile,"stop_at":a["guest_stop"],"seats":bindings}
    write_json(path/"restore-decision.json",channels)
    write_json(path/"restore-bootstrap.json",{**channels,"aws_stop_at":a["aws_stop"]})
    return {"height":2,"chain":proof["chain"],"tip":proof["tip"],
            "restore_decision_sha256":sha((path/"restore-decision.json").read_bytes()),
            "restore_bootstrap_sha256":sha((path/"restore-bootstrap.json").read_bytes())}

