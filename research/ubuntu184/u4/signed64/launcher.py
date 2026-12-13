"""Exercise launch argument construction and operator controls without sudo or a running unit."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

U4=Path(__file__).resolve().parents[1]


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def shell(root,script,*args,ok=True):
    proc=subprocess.run(['/bin/bash',str(script),*args],stdin=subprocess.DEVNULL,
                        env={'PATH':'/usr/bin:/bin','APPROVED_SSD_WORKSPACE':str(root)},
                        capture_output=True,timeout=15)
    check((proc.returncode==0)==ok,'wrong shell disposition')
    return proc.stdout


def control():
    check(os.getuid()!=0 and sys.flags.isolated and __debug__,'unprivileged isolated test only')
    plan=json.loads((U4/'plan.json').read_bytes())
    for name in ('launch','operator'):
        check(hashlib.sha256((U4/name).read_bytes()).hexdigest()==plan['launcher' if name=='launch' else name],'launcher hash drift')
        subprocess.run(['/bin/bash','-n',str(U4/name)],check=True)
    with TemporaryDirectory() as folder:
        root=Path(folder).resolve()
        source=(U4/'launch').read_text()
        invoke='exec /usr/bin/sudo -k /usr/bin/systemd-run '
        check(source.count(invoke)==1 and source.count('sudo')==1,'unexpected authorization boundary')
        # Exercise a disposable instrumented copy. No privileged command runs.
        script=root/'launch'
        script.write_text(source.replace(invoke,"printf '%s\\0' "))
        operator=root/'operator'
        operator.write_bytes((U4/'operator').read_bytes())
        approval=root/'approval.json'
        approval.write_bytes(b'{"test":true}\n')
        digest=hashlib.sha256(approval.read_bytes()).hexdigest()
        refusals=[('launch',),('launch','bad'),('launch','0'*64),('launch',digest,'extra'),
                  ('other',),('stop','extra'),('status','extra')]
        for args in refusals:
            check(not shell(root,operator,*args,ok=False),'unexpected invocation')
        raw=shell(root,operator,'launch',digest)
        check(raw.endswith(b'\0'),'missing argument record')
        args=raw[:-1].decode().split('\0')
        check(args[:5]==['--unit=sovereign-u4','--service-type=exec','--collect',
                        '--uid='+str(os.getuid()),'--gid='+str(os.getgid())],'wrong user or service')
        check(args[-6:]==[str(root/'venv/bin/python'),'-I','-B',str(root/'batch.py'),'service',digest],
              'unexpected payload')
        props=[x.removeprefix('--property=') for x in args[5:-6] if x.startswith('--property=')]
        env=['APPROVED_SSD_WORKSPACE='+str(root),'TMPDIR='+str(root),'HOME='+str(root),
             'CRYPTOGENESIS_BUNDLED_LIBCRYPTO='+str(root/'libcrypto.so.3')]
        check(args[5:-6]==['--property='+s for s in props]+['--setenv='+s for s in env],'unregistered option')
        required={'RuntimeMaxSec='+str(plan['lease_seconds']),'Restart=no','Delegate=yes',
                  'DelegateSubgroup=control','KillMode=control-group','PrivateNetwork=yes',
                  'NoNewPrivileges=yes','UMask=0077','CPUAccounting=yes','MemoryAccounting=yes',
                  'IOAccounting=yes','TasksMax=infinity','MemorySwapMax=0','ProtectSystem=strict',
                  'ReadWritePaths='+str(root),'PrivateTmp=yes','CapabilityBoundingSet=',
                  'TimeoutStopSec=60','LimitNOFILE=65536','Nice=10'}
        check(len(props)==len(required) and set(props)==required,'service policy drift')
        # Syntax only. The test unit uses a harmless executable and is never started.
        unit=root/'sovereign-u4.service'
        unit.write_text('[Service]\nType=exec\nUser='+str(os.getuid())+'\nGroup='+str(os.getgid())+
                        '\nExecStart=/usr/bin/true\n'+'\n'.join(props)+'\n')
        proc=subprocess.run(['/usr/bin/systemd-analyze','verify','--man=no',str(unit)],capture_output=True)
        check(proc.returncode==0 and not proc.stderr,'systemd property validation failed')
        check(not (root/'STOP').exists(),'spurious stop')
        shell(root,operator,'stop')
        marker=root/'STOP'
        check(marker.is_file() and marker.stat().st_mode&0o777==0o600,'missing or exposed stop')
        marker.write_bytes(b'existing stop')
        shell(root,operator,'stop',ok=False)
        check(marker.read_bytes()==b'existing stop','stop overwritten')
        check(b'STOP requested' in shell(root,operator,'status'),'missing stop status')
        version=subprocess.check_output(['/usr/bin/systemd-analyze','--version']).splitlines()[0].split()[1]
        return dict(launcher=plan['launcher'],operator=plan['operator'],plan=hashlib.sha256(
                    (U4/'plan.json').read_bytes()).hexdigest(),control=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    invalid_invocations_refused=len(refusals),properties_checked=len(props),
                    systemd_syntax_version=int(version),status_detected_stop=True,stop_no_clobber=True,
                    terminal_approval_exercised=False,unit_started=False,dispatch=False,score=False)


if __name__=='__main__':
    print(json.dumps(control(),sort_keys=True))
