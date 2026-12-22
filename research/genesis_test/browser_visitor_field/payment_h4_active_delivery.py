"""Closed privileged delivery protocol for the reviewed private H4 bootstrap.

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

from payment_boot_delivery import BOOTSTRAP, SOURCE
from payment_h4_preview_delivery import PARSER as PREVIEW, WAL_SOURCE, REVIEW
import payment_h4_controller as controller
import payment_provider_gate as provider
from payment_provider_stdio import digest

# Reuse the frozen preview parser, changing exactly the two protected inputs.
def _replace(s,old,new):
    if s.count(old)!=1:
        raise ValueError("reviewed diagnostic parser changed")
    return s.replace(old,new)


PARSER = _replace(PREVIEW, 'CAP=16<<20', 'CAP=20<<20')
PARSER = _replace(PARSER, '"data/h3-readback.json"}',
                  '"data/h3-readback.json","operator/renewed-h3.json","operator/operator-barrier.json"}')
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

REMOTE=r'''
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
bootstrap=pathlib.Path("/opt/sovereign/h4-inactive/payment_guest_bootstrap.py")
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
    print("H4 INPUTS STAGED "+wire_pin,flush=True)
    subprocess.run(["/opt/sovereign/pending-kit/python/bin/python3.12","-ISB",str(bootstrap),
                    "--approved-provider-bootstrap",boot_pin],check=True)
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

def active_source_argv(plan,decision,decision_sha,transport,known_hosts,who,
                       observation_raw,route_evidence,gateway_instance,challenge,earliest,now,
                       seat,packet, independently_verified_barrier_pin):
    """Return the one fixed private SSH command, not an execution method."""
    controller.validate_plan(plan,decision,decision_sha,transport,known_hosts,now)
    controller.shape(who,'Account Arn')
    need(who['Account']==transport['account'] and type(who['Arn']) is str
         and re.fullmatch(r'arn:aws:(?:sts|iam)::'+transport['account']+r':[A-Za-z0-9+=,.@_/-]+',who['Arn'])
         and provider.digest({'operator':who['Arn']})==transport['operator'])
    from payment_boot_delivery import decode
    provider.verify(plan,decode(observation_raw),challenge,'gateway-ready',earliest,now)
    controller.ready_route(plan,route_evidence,gateway_instance,challenge,earliest,now)
    controller.shape(packet,'wire wire_pin bootstrap_pin run seat decision scope barrier_pin read_only_wire_pin mode')
    need(seat in provider.SEATS and packet['seat']==seat and packet['run']==plan['run']
         and packet['decision']==decision_sha and packet['mode']=='active-inputs-only-not-installed'
         and pin(packet['read_only_wire_pin']) and packet['barrier_pin']==independently_verified_barrier_pin)
    files,cfg=active(packet['wire'],packet['wire_pin'],packet['bootstrap_pin'],plan['run'],seat,
                     decision_sha,packet['scope'],independently_verified_barrier_pin)
    guest=cfg["guest_config"]
    expected={'run':plan['run'],'decision':decision_sha,'stop':plan['stop']['at'],
              'h3_tip':provider.H3,'devices':{s:x['volume'] for s,x in plan['seats'].items()}}
    want=plan['seats'][seat]
    need(guest["scope"]==expected and packet["scope"]==digest(expected)
         and guest['not_before']==plan['approved_from']
         and guest['approval_pin']==want['approval'] and guest['binding']==want['binding']
         and all(guest[k]==transport['seats'][seat][k] for k in ('node','volume','root_volume'))
         and decode(files['provider/stop-readback.json'])=={
             'decision':decision_sha,'scope':packet['scope'],'seat':seat,'device':want['volume'],
             'stop':plan['stop']['at'],'independent_stop_verified':True})
    cmd=closed_active_argv(packet['wire'],packet['wire_pin'],packet['bootstrap_pin'],plan['run'],seat,
                          decision_sha,packet['scope'],independently_verified_barrier_pin,plan['stop']['at'])
    return controller._pinned_ssh(transport,plan,seat,cmd,now)


def claim_active_source_argv(private_claims, **inputs):
    """Persist the unique active attempt before any external adapter can send."""
    argv=active_source_argv(**inputs)
    controller._claim(private_claims,inputs,'active',inputs['packet']['wire_pin'])
    return argv
