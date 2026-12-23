"""Closed privileged delivery protocol for the reviewed private H45 bootstrap.

This module validates the closed envelope and returns argv; it never invokes
SSH. An independently approved controller and current STOP receipt are
required before the scoped transport may be used. A launch is not retryable.
"""
import hashlib
import io
import json
import re
import shlex
import tarfile

from fresh_h45_delivery import BOOT as BOOTSTRAP, SOURCE
from fresh_h45_preview_delivery import STOCK_ENTRY, PARSER as PREVIEW, WAL_SOURCE, REVIEW
import fresh_h45_transport as controller
import fresh_h45_provider as provider
from payment_provider_stdio import digest

# Reuse the frozen preview parser, changing exactly the two protected inputs.
def _replace(s,old,new):
    if s.count(old)!=1:
        raise ValueError("reviewed diagnostic parser changed")
    return s.replace(old,new)


PARSER = _replace(PREVIEW, 'CAP=16<<20', 'CAP=20<<20')
PARSER = _replace(PARSER, '"data/h3-readback.json"}',
                  '"data/h3-readback.json","operator/renewed-h3.json","operator/operator-barrier.json","operator/fresh-authority.json"}')
PARSER = _replace(PARSER, 'cfg["renewed_sha256"] is None',
                  'h(files["operator/renewed-h3.json"])==cfg["renewed_sha256"]')
PARSER += r'''
def active(wire, wire_pin, boot_pin, run, seat, decision, scope_pin, barrier_pin):
    files,cfg=unpack(wire,wire_pin,boot_pin,run,seat,decision,SOURCE,WAL_SOURCE,REVIEW)
    guest=cfg["guest_config"]
    bound=guest["scope"]
    def canonical_pin(obj):
        return h(json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                            allow_nan=False).encode())
    need(canonical_pin(bound)==scope_pin and canonical_pin(guest)==cfg["guest_config_pin"])
    authority=parse(files["operator/fresh-authority.json"])
    need(set(authority)=={"plan","decision","rows","ttl"} and
         canonical_pin(authority["decision"])==decision and
         canonical_pin(authority["rows"])==authority["decision"]["reports"] and
         canonical_pin(authority["plan"])==authority["decision"]["plan"] and
         authority["decision"]["run"]==run==authority["plan"]["run"] and
         authority["plan"]["stop"]["at"]==bound["stop"] and
         type(authority["ttl"]) is int and authority["ttl"]>0)
    barrier=files["operator/operator-barrier.json"]
    doc=parse(barrier)
    need(pin(scope_pin) and pin(barrier_pin) and h(barrier)==barrier_pin
         and set(doc)=={"scope","run","reports"} and doc["scope"]==guest["scope_pin"]==scope_pin
         and doc["run"]==run and pin(doc["reports"])
         and pin(cfg["renewed_sha256"])
         and guest["not_before"]<bound["stop"] and type(guest["frame_bytes"]) is int
         and 0<guest["frame_bytes"]<0xffffffff)
    return files,cfg
'''
exec(compile(PARSER,'<h4-active-parser>','exec'))

REMOTE='STOCK_ENTRY='+repr(STOCK_ENTRY)+'\n'+r'''
import hashlib,io,json,os,pathlib,re,select,shutil,stat,subprocess,sys,tarfile,time
''' + "\n" + f"SOURCE={SOURCE!r}\nWAL_SOURCE={WAL_SOURCE!r}\nREVIEW={REVIEW!r}\n" + PARSER + r'''
wire_pin,boot_pin,run,seat,decision,scope,barrier_pin,bootstrap_pin,length,stop=sys.argv[1:]
length,stop=int(length),int(stop)
def mounts():
    return [(l.split(" - ",1)[0].split()[4],l.split(" - ",1)[1].split()[0])
            for l in pathlib.Path("/proc/self/mountinfo").read_text().splitlines()]
need(os.geteuid()==0 and os.stat("/proc/self/ns/mnt").st_ino!=os.stat("/proc/1/ns/mnt").st_ino
     and mounts().count(("/run","tmpfs"))==1 and 0<length<=CAP and time.time()<stop)
root=pathlib.Path("/run/sovereign-h4")
bootstrap=pathlib.Path("/opt/sovereign/h45-inactive/payment_guest_bootstrap.py")
s=bootstrap.lstat()
need(bootstrap.resolve()==bootstrap and stat.S_ISREG(s.st_mode)
     and s.st_uid==0 and not s.st_mode&0o022 and h(bootstrap.read_bytes())==bootstrap_pin)
payload=bytearray()
deadline=time.monotonic()+stop-time.time()
while len(payload)<length:
    remaining=min(stop-time.time(),deadline-time.monotonic())
    need(remaining>0 and select.select([0],[],[],remaining)[0])
    block=os.read(0,min(length-len(payload),1<<16))
    need(bool(block))
    payload.extend(block)
files,cfg=active(bytes(payload),wire_pin,boot_pin,run,seat,decision,scope,barrier_pin)
need(cfg["guest_config"]["not_before"]<=time.time()<stop==cfg["guest_config"]["scope"]["stop"])
os.umask(0o077)
root.mkdir(mode=0o700)
born=root.stat()
try:
    for name in ("data","provider","operator","original-state","device-locks","unused-claims"):
        (root/name).mkdir(mode=0o700)
    for name in sorted(set(files)-{"bootstrap.json"})+["bootstrap.json"]:
        with (root/name).open("xb") as out:
            out.write(files[name]);out.flush();os.fsync(out.fileno())
    print("H45 INPUTS STAGED "+wire_pin,flush=True)
    subprocess.run(["/opt/sovereign/pending-kit/python/bin/python3.12","-ISB","-c",STOCK_ENTRY,str(bootstrap),
                    "--approved-fresh-h45-bootstrap",boot_pin],check=True)
finally:
    s=root.lstat()
    need(stat.S_ISDIR(s.st_mode) and (s.st_dev,s.st_ino)==(born.st_dev,born.st_ino)
         and not any(p==str(root) or p.startswith(str(root)+"/") for p,_ in mounts()))
    shutil.rmtree(root)
'''


def closed_active_argv(wire,wire_pin,boot_pin,run,seat,decision,scope,barrier_pin,stop):
    """Offline wire acceptance; use only as a command inside the Mac scope gate."""
    _,cfg=active(wire,wire_pin,boot_pin,run,seat,decision,scope,barrier_pin)
    need(type(stop) is int and cfg["guest_config"]["scope"]["stop"]==stop)
    return shlex.join(["sudo","-n","--","/usr/bin/unshare","--mount","--propagation","private","--",
         "/usr/bin/python3","-ISB","-c",REMOTE,wire_pin,boot_pin,run,seat,decision,scope,
         barrier_pin,BOOTSTRAP,str(len(wire)),str(stop)])


def prepare_active(preview,seat,plan,decision,approved_pin,rows,ttl,funded,renewed,backend,now):
    """Rebind diagnostics to the separately authorized final four-seat decision."""
    from cryptogenesis.codec import canonical,MAX_BYTES
    from fresh_h45_binding import bind_active
    from fresh_h45_receipts import check_floor,scope as bank
    from h3_payment_readback import verified_h3_renewal
    from fresh_h45_preview_delivery import preview_wire
    from payment_boot_delivery import decode
    from field_driver import RESPONSE_LIMIT
    floor=check_floor(funded)
    live,barrier=bind_active(plan,decision,approved_pin,rows,now)
    need(seat in provider.SEATS and preview["plan"]==decision["plan"]
         and preview["mode"]=="approved-read-only-preflight"
         and digest(bank(funded,ttl))==plan["sponsor_scope"]
         and digest(funded["retained"])==decision["retained"])
    verified_h3_renewal(floor,funded["retained"],renewed,tip_pin=floor.tip,
        retained_pin=decision["retained"],witness_policy=funded["profile"]["policy"],
        witness_pin=funded["profile"]["pin"],backend=backend,now=now,stop=live["stop"])
    files=dict(preview["files"])
    old=decode(files["bootstrap.json"])
    guest=old["guest_config"]
    prior=guest["scope"]
    need(prior==dict(live,decision=prior["decision"]) and preview["scope"]==guest["scope_pin"]==digest(prior)
         and guest["retained_pin"]==decision["retained"] and guest["seat"]==seat
         and old["guest_config_pin"]==digest(guest) and guest["binding"]==plan["seats"][seat]["binding"]
         and guest["approval_pin"]==plan["seats"][seat]["approval"])
    _,previous=preview_wire(files,preview["bootstrap_sha"],live["run"],seat,prior["decision"])
    def pack(x):
        return canonical(x,max_bytes=3<<20)+b"\n"
    guest=dict(guest,scope=live,scope_pin=digest(live),frame_bytes=RESPONSE_LIMIT+MAX_BYTES+4096)
    receipt=pack(dict(decision=approved_pin,scope=digest(live),seat=seat,device=live["devices"][seat],
                      stop=live["stop"],independent_stop_verified=True))
    files["provider/stop-readback.json"]=receipt
    files["operator/renewed-h3.json"]=pack(renewed)
    files["operator/operator-barrier.json"]=pack(barrier)
    files["operator/fresh-authority.json"]=pack(dict(plan=plan,decision=decision,rows=rows,ttl=ttl))
    need(len(files["operator/fresh-authority.json"])<=65536)
    boot=pack(dict(old,guest_config=guest,guest_config_pin=digest(guest),
                   provider=h(receipt),renewed_sha256=h(files["operator/renewed-h3.json"])))
    files["bootstrap.json"]=boot
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode="w",format=tarfile.USTAR_FORMAT) as archive:
        for name,value in sorted(files.items()):
            item=tarfile.TarInfo(name)
            item.mode,item.size=0o600,len(value)
            archive.addfile(item,io.BytesIO(value))
    raw=out.getvalue()
    args=(raw,h(raw),h(boot),live["run"],seat,approved_pin,digest(live),h(pack(barrier)),live["stop"])
    command=closed_active_argv(*args)
    return raw,command,previous


def claim_channel(directory,*,gate,observed,approved_pin,rows,ttl,funded,renewed,backend,
                  clock,expected_preview,expected_barrier,initial_transport):
    """Require independently stored preview and barrier digests before opening a stream.
    gate supplies authenticated preview inputs including the pinned transport decision.
    """
    from fresh_h45_preflight_inputs import preflight_files
    from fresh_h45_binding import bind_active
    from cryptogenesis.codec import canonical
    from secrets import token_hex
    plan,seat=gate["plan"],gate["seat"]
    transport=gate["transport"]
    start=int(clock())
    challenge=token_hex(32)
    who,obs,route,gateway,decision=observed(challenge)
    now=int(clock())
    need(who["Account"]==transport["account"] and
         provider.digest({"operator":who["Arn"]})==transport["operator"])
    preview=preflight_files(**gate,observation_raw=canonical(obs),route_evidence=route,
                             gateway_instance=gateway,challenge=challenge,earliest=start,now=now)
    _,barrier=bind_active(plan,decision,approved_pin,rows,now)
    need(h(canonical(barrier)+b"\n")==expected_barrier)
    raw,command,previous=prepare_active(preview,seat,plan,decision,approved_pin,rows,ttl,
                                      funded,renewed,backend,now)
    now=int(clock())
    from fresh_h45_preview_binding import verify_claim
    rebound=verify_claim(directory,gate,preview,initial_transport,expected_preview,now)
    need(previous==rebound and start<=int(clock())<plan["stop"]["at"])
    argv=controller._pinned_ssh(transport,plan,seat,command,now)
    controller._claim(directory,dict(plan=plan,seat=seat,decision_sha=approved_pin),"fresh-active",h(raw))
    return argv,raw
