"""Authenticate the original disk-preview claim after the browser floor is renewed.
Reconstruct the old byte string solely for comparison. Never send it again.
"""
import os,stat
from pathlib import Path
from cryptogenesis.codec import canonical
from fresh_h45_transport import validate_plan
from fresh_h45_preview_delivery import preview_wire,parse,h
from fresh_h45_provider import digest
from fresh_h45_receipts import need


def historical_files(files,old_pin,new_pin):
    need(old_pin!=new_pin)
    boot=parse(files['bootstrap.json'])
    guest=boot['guest_config']
    receipt=parse(files['provider/stop-readback.json'])
    scope=guest['scope']
    need(boot['guest_config_pin']==digest(guest)
         and boot['provider']==h(files['provider/stop-readback.json'])
         and receipt['decision']==scope['decision']==new_pin
         and receipt['scope']==guest['scope_pin']==digest(scope))
    old=dict(scope,decision=old_pin)
    old_guest=dict(guest,scope=old,scope_pin=digest(old))
    old_receipt=canonical(dict(receipt,scope=digest(old),decision=old_pin))+b'\n'
    old_boot=dict(boot,guest_config=old_guest,guest_config_pin=digest(old_guest),provider=h(old_receipt))
    return {**files,'bootstrap.json':canonical(old_boot)+b'\n','provider/stop-readback.json':old_receipt}


def verify_claim(directory,gate,preview,initial,expected,now):
    plan=gate['plan']
    old,raw,prior=initial
    seat,run=gate['seat'],plan['run']
    need(old['gateway_build']!=plan['gateway_build'] and
         canonical(plan)==canonical(dict(old,gateway_build=plan['gateway_build'])))
    validate_plan(old,raw,prior,gate['transport'],gate['known_hosts'],now)
    files=historical_files(preview['files'],prior,gate['decision_sha'])
    _,pin=preview_wire(files,h(files['bootstrap.json']),run,seat,prior)
    need(pin==expected)
    root=Path(directory)
    st=root.lstat()
    need(root.resolve(strict=True)==root and stat.S_ISDIR(st.st_mode)
         and st.st_uid==os.geteuid() and stat.S_IMODE(st.st_mode)==0o700)
    path=root/f'h4-fresh-preview-{run}-{seat}.claim'
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        st=os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid() and st.st_nlink==1
             and stat.S_IMODE(st.st_mode)==0o600 and
             f.read(1024)==canonical(dict(run=run,seat=seat,wire=pin,decision=prior))+b'\n')
    # The active packer independently serializes the updated input.
    return preview_wire(preview['files'],preview['bootstrap_sha'],run,seat,gate['decision_sha'])[1]
