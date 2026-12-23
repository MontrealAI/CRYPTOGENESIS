"""Root-local one-use gateway install. Existing same-window TLS files stay local.
All input bytes are checked against a separately pinned controller inventory.
"""
import hashlib,json,os,pwd,re,secrets,ssl,stat,subprocess,sys,time
from pathlib import Path

BASE=Path('/run/omega-00001-visitor')
MODULES='guest_entry link relay conduit supervisor frames install_page reconstruct publication runtime cutover external handoff locked_exchange'.split()


def need(ok):
    if not ok:raise ValueError('gateway installation held')


def h(b):return hashlib.sha256(b).hexdigest()


def check(p,directory=False):
    st=p.lstat()
    need(p.resolve(strict=True)==p and st.st_uid==0 and not st.st_mode&0o022)
    need(stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode) and st.st_nlink==1)


def write(p,raw,gid):
    with p.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fchown(f.fileno(),0,gid)
        os.fchmod(f.fileno(),0o440)
        os.fsync(f.fileno())
    check(p)
    need(p.read_bytes()==raw)


def inventory(run,doc,build):
    need(re.fullmatch('[a-f0-9]{64}',run) and h(build)==doc['initial'])
    files=json.loads(build)['files']
    need(len(files)==22 and {'index.html','fr.html','verify.js'}<=files.keys())
    name='omega-h45-'+run
    units={name+s for s in ('.socket','.service','-close.timer','-close.service')}
    expected={'initial/'+k:v for k,v in files.items()}
    expected['initial/build.json']=doc['initial']
    expected['relay.json']=doc['relay']
    expected['gateway.py']=doc['edge']
    paths=set(expected)|{'fresh_h45_'+m+'.py' for m in MODULES}|{'units/'+k for k in units}
    need(set(doc['files'])==paths and all(doc['files'][k]==v for k,v in expected.items()))
    for key in paths:
        need(re.fullmatch(r'[a-zA-Z0-9_./-]+',key) and
             all(p not in ('','.','..') for p in key.split('/')))
        value=doc['files'][key]
        need(re.fullmatch('[0-9a-f]{64}',value))
    return units


def install(run,pin):
    need(os.geteuid()==0 and re.fullmatch('[a-f0-9]{64}',run))
    os.umask(0o077)
    root=BASE/run
    for p in (BASE,root,root/'tls'):check(p,True)
    for p in ('key.pem','fullchain.pem'):check(root/'tls'/p)
    edge=pwd.getpwnam('sovereign-edge')
    uid,gid=edge.pw_uid,edge.pw_gid
    need(uid>0 and gid>0 and (root/'tls/key.pem').stat().st_gid==gid
         and stat.S_IMODE((root/'tls/key.pem').stat().st_mode)==0o440)
    inp=sys.stdin.buffer
    raw=inp.readline(32769)
    need(len(raw)<=32768 and h(raw)==pin)
    doc=json.loads(raw)
    need(doc['run']==run and time.time()<doc['expires']<=doc['stop']-8<=time.time()+1200)
    leaf=ssl.PEM_cert_to_DER_cert((root/'tls/fullchain.pem').read_text().split('-----END CERTIFICATE-----')[0]+'-----END CERTIFICATE-----')
    need(h(leaf)==doc['server'])
    payload={}
    need(len(doc['files'])==len(MODULES)+29)
    total=0
    for key in sorted(doc['files']):
        n=int.from_bytes(inp.read(4),'big')
        total+=n
        need(0<n<=12<<20 and total<=40<<20)
        data=inp.read(n)
        need(len(data)==n and h(data)==doc['files'][key])
        payload[key]=data
    need(inp.read(1)==b'')
    units=inventory(run,doc,payload['initial/build.json'])
    preview=root/'preview.bin'
    check(preview)
    need(stat.S_IMODE(preview.lstat().st_mode)==0o400 and preview.stat().st_size<=41<<20)
    names=sorted(k for k in payload if k.startswith('initial/') and k!='initial/build.json')
    with preview.open('rb') as f:
        for k in ['initial/build.json',*names]:
            data=payload[k]
            need(f.read(4)==len(data).to_bytes(4,'big') and f.read(len(data))==data)
        need(f.read(1)==b'')
    c=json.loads(payload['relay.json'])
    need(all(c[k]==doc[k] for k in ('run','stop','expires','server','edge')))
    need(re.fullmatch('[0-9a-f]{64}',doc['accessDigest']))
    for name in ('initial','proofs','proofs/snapshots','mailbox','mailbox/status'):
        p=root/name
        p.mkdir(mode=0o700)
        os.chown(p,0,gid)
        p.chmod(0o750)
    for name in ('mailbox/status','mailbox'):
        (root/name).chmod(0o700)
        os.chown(root/name,uid,gid)
    for name,value in payload.items():
        if name.startswith('units/'):continue
        p=root/name
        if name.startswith('initial/'):
            parent=root/'initial'
            for component in name.split('/')[1:-1]:
                parent=parent/component
                if not parent.exists():
                    parent.mkdir()
                    os.chown(parent,0,gid)
                    parent.chmod(0o750)
                check(parent,True)
        write(p,value,gid)
    config=dict(scope=run,accessDigest=doc['accessDigest'],cookieKey=secrets.token_hex(32),
                expires=doc['expires'],build=str(root/'public'),buildSha256=doc['initial'],
                proofs=str(root/'proofs'),mailbox=str(root/'mailbox'))
    write(root/'runtime.json',json.dumps(config,sort_keys=True,separators=(',',':')).encode(),gid)
    for name in units:write(Path('/run/systemd/system')/name,payload['units/'+name],0)
    name='omega-h45-'+run
    def ctl(*args):
        left=doc['expires']-time.time()
        need(left>0)
        subprocess.run(['/usr/bin/systemctl',*args],stdout=subprocess.DEVNULL,check=True,timeout=min(12,left))
    ctl('daemon-reload')
    ctl('start',name+'-close.timer')
    ctl('is-active','--quiet',name+'-close.timer')
    ctl('start',name+'.socket')
    ctl('is-active','--quiet',name+'.socket')
    print(doc['relay'],flush=True)


if __name__=='__main__':install(*sys.argv[1:])
