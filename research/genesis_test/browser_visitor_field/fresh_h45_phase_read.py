"""Read-only pinned gateway probe. Never returns mailbox contents or credentials."""
import hashlib,json,os,re,ssl,stat,sys,time
from pathlib import Path

def need(ok):
    if not ok:raise ValueError('gateway phase mismatch')

def h(raw):return hashlib.sha256(raw).hexdigest()

def encode(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def checked(path,limit,owner=0):
    need(path.resolve(strict=True)==path)
    fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        st=os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_uid==owner and st.st_nlink==1
             and st.st_mode&0o022==0 and 0<st.st_size<=limit)
        raw=f.read(limit+1)
        need(len(raw)==st.st_size and st.st_mtime_ns==os.fstat(fd).st_mtime_ns)
        return raw

def request_ids(root,mode):
    box=root/'mailbox'
    owner=box.stat().st_uid
    need(box.resolve(strict=True)==box and box.is_dir() and owner!=0 and stat.S_IMODE(box.stat().st_mode)==0o700)
    ids={}
    for name,key in [('grant-request.json','grant'),('payment.wire.json','payment')]:
        path=box/name
        if not os.path.lexists(path):continue
        raw=checked(path,131072,owner)
        doc=json.loads(raw)
        if key=='grant':
            need(raw in (encode(doc),encode(doc)+b'\n') and set(doc)=={'id','proof','body'})
            value=doc.pop('id')
            need(h(encode(doc))==value)
            ids[key]=value
        else:
            need(raw==encode(doc))
            ids[key]=h(raw)
    need(set(ids)=={'locked':set(),'registration':{'grant'},'payment':{'grant','payment'}}[mode])
    return ids

def probe(run,challenge,mode,deadline):
    stop=int(deadline)
    need(os.geteuid()==0 and time.time()<stop<=time.time()+1200 and
         all(re.fullmatch('[a-f0-9]{64}',x) for x in (run,challenge)))
    root=Path('/run/omega-00001-visitor')/run
    for p in (root.parent,root,root/'tls',root/'public',root/'proofs'):
        st=p.lstat()
        need(p.resolve(strict=True)==p and stat.S_ISDIR(st.st_mode) and st.st_uid==0 and not st.st_mode&0o022)
    leaf=checked(root/'tls/fullchain.pem',65536).decode().split('-----END CERTIFICATE-----')[0]+'-----END CERTIFICATE-----'
    raw=checked(root/'public/build.json',16384)
    edge=h(checked(root/'gateway.py',2<<20))
    import subprocess
    name='omega-h45-'+run
    for suffix in ('.service','.socket','-close.timer'):
        subprocess.run(['/usr/bin/systemctl','is-active','--quiet',name+suffix],
            timeout=4,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if mode=='locked':
        # The edge launches only after the opening frame. Check the service
        # cgroup independently rather than infer inactivity from an empty box.
        cg=subprocess.check_output(['/usr/bin/systemctl','show','-p','ControlGroup','--value',name+'.service'],timeout=4).decode().strip()
        need(cg=='/system.slice/'+name+'.service')
        members=(Path('/sys/fs/cgroup')/cg.lstrip('/')/'cgroup.procs').read_text().split()
        need(len(members)==1 and b'fresh_h45_supervisor.py' in (Path('/proc')/members[0]/'cmdline').read_bytes())
    doc=json.loads(raw)
    need(doc['guidedEndsAt']==stop and len(doc['files'])==22)
    for name,pin in doc['files'].items():
        need(re.fullmatch('[A-Za-z0-9._/-]+',name) and all(p not in ('','.','..') for p in name.split('/')))
        need(h(checked(root/'public'/name,12<<20))==pin)
    snap=json.loads(checked(root/'proofs/current.json',1024))['snapshot']
    need(re.fullmatch('[a-f0-9]{64}',snap))
    d=root/'proofs/snapshots'/snap
    manifest=checked(d/'SHA256SUMS',131072)
    pins=checked(d/'pins.json',1048576)
    need(h(manifest)==snap and h(pins)+'  pins.json' in manifest.decode().splitlines())
    p=json.loads(pins)
    need(p['height']==(4 if mode=='payment' else 3) and p['fresh'] is True
         and p['walletFloor']==doc['profile']['walletFloor']
         and p['witnessIssuedAt']<=time.time()<p['witnessValidUntil'])
    ids=request_ids(root,mode)
    need(not os.path.lexists(root/'STOP') and time.time()<stop)
    print(encode(dict(run=run,challenge=challenge,mode=mode,build=h(raw),snapshot=snap,
         ids=ids,edge=edge,leaf=h(ssl.PEM_cert_to_DER_cert(leaf)),floor=p['walletFloor']['tip'])).decode())

if __name__=='__main__':probe(*sys.argv[1:])
