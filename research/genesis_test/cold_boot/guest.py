"""Guest PID 1 helper. Only public records cross the virtio channel."""
import os,json,subprocess,sys,hashlib
from pathlib import Path
def call(*args):
    return subprocess.check_output(['/bin/busybox',*args]).decode().strip()
def write(data):
    buf=memoryview(data+b'\n')
    while buf:
        n=os.write(fd,buf)
        if n<1: raise OSError('channel')
        buf=buf[n:]
fd=os.open('/dev/vport0p1',os.O_RDWR)
stream=os.fdopen(os.dup(fd),'rb')
state=Path('/state/validator')
state.mkdir(mode=0o700,exist_ok=True)
os.chown(state,1000,1000)
with open('/dev/vda','rb') as disk:
    disk.seek(1024+104)
    volume=disk.read(16).hex()
if not any(line.startswith('/dev/vda /state ext4 ') for line in Path('/proc/mounts').read_text().splitlines()):
    raise ValueError('ext4 missing')
ident=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
write(json.dumps(dict(boot=ident,kernel=os.uname().release,volume=volume,
    runtime=hashlib.sha256(Path('/kit/runtime.json').read_bytes()).hexdigest())).encode())
name,pin,binding=json.loads(stream.readline())
if name not in ['seat-a','seat-b','seat-c','seat-d']: raise ValueError('seat')
with subprocess.Popen([sys.executable,'-ISB','/kit/service.py',pin,name,binding],
    cwd=state,stdin=subprocess.PIPE,stdout=subprocess.PIPE,env={'PATH':'/bin','HOME':str(state)},
    user=1000,group=1000,extra_groups=[]) as service:
    for line in stream:
        if line==b'REBOOT\n': break
        service.stdin.write(line)
        service.stdin.flush()
        answer=service.stdout.readline()
        if not answer: raise ValueError('service exited')
        write(answer.rstrip(b'\n'))
    service.stdin.close()
    if service.wait(timeout=20)!=0: raise ValueError('unclean service exit')
call('sync')
call('umount','/state')
write(b'OFFLINE')
