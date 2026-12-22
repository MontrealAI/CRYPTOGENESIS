"""Private owner-local witness courier for one Safari TEST payment.

No AWS, HTTP, validator, sponsor or payment signer interface. This module may
only be called from the approved local terminal and measured offline runtime.
A separate authenticated operator delivers the exact authority, observed ID
and witness request to the owner-only spool; this module cannot publish them.
"""
import os
import re
import signal
import stat
import sys
import time
from hashlib import sha256
from pathlib import Path

from cryptogenesis import history, ledger, wallet
from cryptogenesis.codec import canonical, loads
from h3_payment_readback import certified_funded_floor,verified_h3_renewal
from owner_h4_witness import witnessed_payment_once

WITNESSES=("witness-1","witness-2")
UNLOCK_SOURCE="1acf915e613b15fb5e6c20e57bf39245abe77c9aa08e6e6e799d35fa2639d2f6"
CAP=3<<20
GENESIS="91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):return sha256(raw).hexdigest()


def pin(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}",value) is not None


def private(root):
    root=Path(root)
    f=root.lstat()
    require(root.is_absolute() and root.resolve(strict=True)==root and stat.S_ISDIR(f.st_mode)
            and f.st_uid==os.geteuid() and stat.S_IMODE(f.st_mode)==0o700,"private owner spool required")
    return root


def read(path, limit, expected=None, *, private_mode=True):
    fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as reader:
        f=os.fstat(reader.fileno())
        require(stat.S_ISREG(f.st_mode) and f.st_uid==os.geteuid() and 0<f.st_size<=limit,
                "owner input is not an expected regular file")
        raw=reader.read(limit+1)
        after=os.fstat(reader.fileno())
    stamp=lambda p:(p.st_dev,p.st_ino,p.st_size,p.st_mtime_ns,p.st_ctime_ns)
    require(stat.S_ISREG(f.st_mode) and f.st_uid==os.geteuid()
            and (not private_mode or not f.st_mode&0o077) and 0<len(raw)==f.st_size<=limit
            and stamp(f)==stamp(after)==stamp(path.lstat())
            and (expected is None or pin(expected) and sha(raw)==expected),"owner source changed")
    return raw


def decode(raw, limit=CAP):
    d=loads(raw,max_bytes=limit)
    c=canonical(d,max_bytes=limit)
    require(raw in (c,c+b"\n"),"noncanonical owner input")
    return d


def authority(raw,expected,now):
    require(pin(expected) and sha(raw)==expected,"wrong approved owner scope bytes")
    d=decode(raw,65536)
    require(set(d)=={"schema","run_id","not_before","stop","proofs","decision","retained_pin"}
            and d["schema"]=="community-00001-witness-only-h4/1"
            and all(pin(d[k]) for k in ("run_id","decision","retained_pin"))
            and type(d["not_before"]) is type(d["stop"]) is int
            and d["not_before"]<=now<d["stop"],"owner scope not current")
    return d


def make_fragments(funded, head, keys, backend, now, stop):
    prof=funded["profile"]; pol=prof["policy"]
    maximum=pol["maximum_age_seconds"]
    require(head.chain_id==prof["chain"] and head.height in (3,4)
            and now<stop<now+maximum and set(keys)==set(WITNESSES),"proof must cover the actual approved window")
    stmt=dict(schema=history.STATEMENT,chain_id=prof["chain"],policy_digest=prof["pin"],
        policy_version=pol["version"],height=head.height,block_id=head.tip,
        state_root=head.state_commitment(),issued_at=now,valid_until=now+maximum)
    return [history._sign(n,keys[n],stmt,pol,backend) for n in WITNESSES]


def local_run(root, vault_path, unlock_source, authority_pin, backend):
    """Only activate when the owner is present with separately authorized scope."""
    require(sys.stdin.isatty(),"owner unlock requires a local terminal")
    cg=next(x.split(":",2)[2] for x in Path("/proc/self/cgroup").read_text().splitlines()
            if x.startswith("0:"))
    require((Path("/sys/fs/cgroup")/cg.lstrip("/")/"memory.swap.max").read_text().strip()=="0",
            "owner process must be in the existing no-swap scope")
    root=private(root)
    au=authority(read(root/"owner-authority.json",65536,authority_pin),authority_pin,int(time.time()))
    stamp_deadline=time.monotonic()+au["stop"]-time.time()
    def window():
        require(time.time()<au["stop"] and time.monotonic()<stamp_deadline and not os.path.lexists(root/"STOP"),
                "owner window stopped")
    require(au["proofs"]["genesis"]==GENESIS,"wrong approved Community Genesis")
    funded=certified_funded_floor(read(root/"public-profile.json",262144),
        [read(root/f"seal-{n}.json",CAP) for n in (1,2,3)],
        read(root/"retained-witnessed-3.json",CAP),au["proofs"],backend)
    pol=funded["profile"]["policy"]
    retained=funded["retained"]
    require(sha(canonical(retained))==au["retained_pin"]
            and au["stop"]<int(time.time())+pol["maximum_age_seconds"],
            "retained floor or native witness window differs from the authorization")
    unlock_code=read(Path(unlock_source),131072,UNLOCK_SOURCE,private_mode=False)
    ns={"__name__":"measured_local_unlock_only","__file__":str(unlock_source)}
    exec(compile(unlock_code,str(unlock_source),"exec"),ns)
    window()
    wallet.write_json(root/"owner-unlock-claimed.json",{"run_id":au["run_id"],"authority":authority_pin})
    gp=root/"gpg";gp.mkdir(mode=0o700)
    vault=Path(vault_path)
    require(vault.is_absolute() and vault.resolve()==vault,"expected the original local vault path")
    old_handler=signal.getsignal(signal.SIGALRM)
    signal.signal(signal.SIGALRM,lambda *_:window())
    signal.setitimer(signal.ITIMER_REAL,.25,.25)
    try:
        clear=ns["unlock"](read(vault,524288),gp)
        window()
        require(clear["schema"]=="community-00001-ubuntu-wallets/1","wrong local witness vault")
        keys={}
        for n in WITNESSES:
            k=wallet.validate_wallet(clear["wallets"]["witnesses"][n],backend)
            policy=ledger.make_policy(k.values())
            require({x:policy[x] for x in ("keys","threshold")}==pol["witnesses"][n],"unauthorized witness identity")
            keys[n]=k
        del clear
        now=int(time.time())
        require(now>funded["anchor"]["issued_at"],"H3 witness renewal must be newer")
        renewed=history.assemble(make_fragments(funded,funded["head"],keys,backend,now,au["stop"]))
        verified_h3_renewal(funded["head"],retained,renewed,tip_pin=funded["head"].tip,
            retained_pin=au["retained_pin"],witness_policy=pol,witness_pin=funded["profile"]["pin"],
            backend=backend,now=now,stop=au["stop"])
        window()
        wallet.write_json(root/"renewed-h3.json",renewed,max_bytes=CAP)
        for name in ("observed-payment.json","witness-4-request.json","seal-4.json"):
            while not os.path.lexists(root/name):
                window();time.sleep(.2)
        window()
        seen=decode(read(root/"observed-payment.json",4096))
        require(set(seen)=={"authority","run_id","payment_id"} and seen["run_id"]==au["run_id"]
                and seen["authority"]==authority_pin and pin(seen["payment_id"]),
                "independent returning-wallet transaction not observed")
        scope={"run_id":au["run_id"],"h3_tip":funded["head"].tip,
               "payment_id":seen["payment_id"],"stop":au["stop"]}
        return witnessed_payment_once(root,funded,renewed,retained_pin=au["retained_pin"],
            scope=scope,scope_pin=sha(canonical(scope)),request=decode(read(root/"witness-4-request.json",8192)),
            seal_raw=read(root/"seal-4.json",funded["head"].round_envelope_budget+1),
            backend=backend,clock=time.time,verify_window=window,
            sign_witnesses=lambda head,now:make_fragments(funded,head,keys,backend,now,au["stop"]))
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,old_handler)
