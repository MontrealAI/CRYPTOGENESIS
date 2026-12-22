"""Inactive H4 guest bootstrap for installation by a separately approved provider.

This file has no network or provider API. The exact source hash must be bound
in the existing provider install inventory. Provider claims and Safari payment
IDs arrive only via the authenticated root-local staging service, never stdin.
Before this entrypoint is installed, only --verify-source is eligible.
"""
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
BOOT=Path("/run/sovereign-h4/bootstrap.json")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(value):
    return hashlib.sha256(value).hexdigest()


def exact_file(path, cap, expected=None, *, private=True):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        st=os.fstat(f.fileno())
        check(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid()
              and 0<st.st_size<=cap and (not private or stat.S_IMODE(st.st_mode)==0o600),
              "invalid staged source or control file")
        value=f.read(cap+1)
        end=os.fstat(f.fileno())
    check(len(value)==st.st_size and (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)==
          (end.st_dev,end.st_ino,end.st_size,end.st_mtime_ns)
          and (expected is None or sha(value)==expected),"staged input changed")
    return value


def measured_sources(root, wanted):
    root=Path(root)
    check(root.is_absolute() and root.resolve(strict=True)==root,"candidate path differs")
    check(re.fullmatch("[a-f0-9]{64}",wanted) is not None,"candidate manifest pin required")
    raw=exact_file(root/"SHA256SUMS",32768,wanted,private=False)
    rows={}
    for line in raw.decode("ascii").splitlines():
        digest, name=line.split("  ",1)
        check(re.fullmatch("[a-f0-9]{64}",digest) and re.fullmatch("[a-z_][a-z0-9_]*\.(py|mjs)",name)
              and name not in rows,"unexpected staged source path")
        rows[name]=digest
    check({"payment_guest_assembly.py","owner_local_h4.py","payment_edge_h3.py",
           "pinned_stock_bootstrap.py","pending_kernel_mount.py","field_driver.py","wal.py"}<=set(rows)
          and {p.name for p in root.iterdir()}==set(rows)|{"SHA256SUMS"},"source inventory not closed")
    for name,digest in rows.items():
        exact_file(root/name,1<<20,digest,private=False)
    return raw


def parse(raw):
    def unique(pairs):
        result={}
        for k,v in pairs:
            check(k not in result,"duplicate staged key")
            result[k]=v
        return result
    obj=json.loads(raw,object_pairs_hook=unique)
    canon=json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    check(raw in (canon,canon+b"\n"),"staged file not canonical")
    return obj


def private_dir(path):
    p=Path(path);s=p.lstat()
    check(p.is_absolute() and p.resolve()==p and stat.S_ISDIR(s.st_mode)
          and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700,"staging directory not private")
    return p


def bootstrap(config_pin, *, preflight=False):
    check(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
          and os.geteuid()==0,"approved isolated provider bootstrap required")
    private_dir(BOOT.parent)
    cfg=parse(exact_file(BOOT,65536,config_pin))
    check(set(cfg)=={"source_dir","source_pin","guest_config","guest_config_pin","proofs","provider","renewed_sha256"},
          "bootstrap scope differs")
    source=private_dir(cfg["source_dir"])
    measured_sources(source,cfg["source_pin"])
    sys.path.insert(0,str(source))
    from pinned_stock_bootstrap import attach_stock_baseline
    stock,_=attach_stock_baseline(cfg["guest_config"]["kit"])
    import reconcile_guest
    from h3_payment_readback import certified_funded_floor
    from payment_guest_assembly import read_original_preflight, serve_original
    from cryptogenesis import wallet
    from field_driver import read_review
    data=private_dir(cfg["guest_config"]["control"])
    operator=private_dir(BOOT.parent/"operator")
    provider=private_dir(BOOT.parent/"provider")
    check(len({operator,provider,data,source})==4 and all(
        a not in b.parents for a,b in ((source,data),(data,provider),(data,operator),(operator,provider),(provider,operator))),
        "independent stage separation lost")
    config=cfg["guest_config"]
    # No cryptographic claim is accepted solely because it arrived over stdin.
    def check_provider():
        return parse(exact_file(provider/"stop-readback.json",65536,cfg["provider"]))
    a=reconcile_guest.load_stock(stock)
    proofs=cfg["proofs"]
    fd=certified_funded_floor(exact_file(data/"public-profile.json",262144,proofs["profile"]),
       [exact_file(data/f"seal-{n}.json",3<<20,proofs["seals"][n-1]) for n in (1,2,3)],
       exact_file(data/"witnessed-3.json",3<<20,proofs["owner_proof"]),proofs,a["c"])
    if preflight:
        check(cfg["renewed_sha256"] is None,"diagnostic stage must not carry an operational renewal")
        return read_original_preflight(config,cfg["guest_config_pin"],fd,
            authenticated_provider=check_provider(),confirm_provider=check_provider,
            confirm_package=lambda _:measured_sources(source,cfg["source_pin"]))
    check(type(cfg["renewed_sha256"]) is str and re.fullmatch("[a-f0-9]{64}",cfg["renewed_sha256"]),
          "approved operational renewal pin missing")
    renewed=parse(exact_file(operator/"renewed-h3.json",3<<20,cfg["renewed_sha256"]))
    _,_,_,roster=read_review(data/"review.zip",reconcile_guest.REVIEW)
    def claim(run,seat,cohort,report):
        root=private_dir(config["claim_root"])
        wallet.write_json(root/f"h4-attach-{run}-{seat}.json",
                          {"run":run,"seat":seat,"cohort":cohort,"report":report})
    return serve_original(config,cfg["guest_config_pin"],fd,renewed,roster,a["c"],
        authenticated_provider=check_provider(),confirm_provider=check_provider,
        confirm_package=lambda _:measured_sources(source,cfg["source_pin"]),
        read_operator_barrier=lambda:parse(exact_file(operator/"operator-barrier.json",4096)),
        read_observed_payment=lambda:parse(exact_file(operator/"observed-payment.json",4096)),
        claim_once=claim)


if __name__=="__main__":
    try:
        if len(sys.argv)==4 and sys.argv[1]=="--verify-source":
            measured_sources(Path(sys.argv[2]),sys.argv[3])
            print("PASS: inactive H4 source inventory verified")
        elif len(sys.argv)==3 and sys.argv[1] in ("--approved-provider-bootstrap","--approved-read-only-preflight"):
            check(re.fullmatch("[a-f0-9]{64}",sys.argv[2]) is not None,"exact bootstrap pin required")
            preflight=sys.argv[1]=="--approved-read-only-preflight"
            result=bootstrap(sys.argv[2],preflight=preflight)
            if preflight:
                print(json.dumps(result,sort_keys=True,separators=(",",":")),flush=True)
        else:
            raise ValueError("no authorized operational entrypoint")
    except Exception:
        sys.exit("HOLD: private H4 bootstrap refused; preserve evidence and verify STOP.")
