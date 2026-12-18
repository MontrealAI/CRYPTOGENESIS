"""Offline gate for the pinned lab configuration. Never starts a service."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from review import gate,sha,raw,require,read
def verify(root,b,pin,cfg,name,policy,stage,measurement):
    gate(b,pin,cfg,name,policy,measurement,stage)
    require(sha(Path(sys.executable).read_bytes())==b['validator_executable']==measurement['executable'],'interpreter')
    for key,h in {**measurement['files'],**b['extra_files']}.items():
        p=root/key
        if key.startswith('kit/'): p=root/key[4:]
        if key.startswith('python/'): p=Path(sys.base_prefix)/key[7:]
        require(sha(p.read_bytes())==h,key)
    for name,h in b['inputs'].items():
        if name.startswith(('web/','audit/')): require(sha((root/name).read_bytes())==h,name)
    require(sha((root/'chromium').read_bytes())==b['chromium'],'browser engine')
if __name__=='__main__':
    folder,pin,profile,seat,public,stage,measurement=sys.argv[1:]
    verify(Path.cwd(),read(Path(folder)/'build.json'),pin,read(profile),seat,read(public),stage,read(measurement))
    print('Recorded lab identity matched. No authorization to sign or deploy.')
