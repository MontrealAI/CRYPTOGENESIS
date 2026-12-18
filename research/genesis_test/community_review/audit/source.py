"""Reconstruct both Git trees from path/mode/blob inventories. Verify the actual module archives."""
import hashlib,io,json,zipfile,difflib
from pathlib import Path
BASE=('f1451c5747db481977bc0b1bf2aac89130108ad7','aec0f1238818588b9dffd60c5611fb7d378798bd')
TIP=('9ca55009a0a94fe0b9034d8ab0bff9ed9008e3b3','8d23a43e1c8511b8a3909feac4ae649a10df00a9')
def git(kind,b):
    return hashlib.sha1(kind.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def tree(entries):
    root={}
    for name,v in entries.items():
        obj=root
        *parents,leaf=name.split('/')
        for p in parents: obj=obj.setdefault(p,{})
        obj[leaf]=v
    def walk(d):
        result=b''
        for k,v in sorted(d.items(),key=lambda i:(i[0]+('/' if isinstance(i[1],dict) else '')).encode()):
            mode,h=('40000',walk(v)) if isinstance(v,dict) else v
            result+=(mode+' '+k).encode()+b'\0'+bytes.fromhex(h)
        return git('tree',result)
    return walk(root)
def require(ok,key):
    if not ok: raise ValueError(key)
def sources(base):
    a,b=[json.loads((base/(n+'.json')).read_bytes()) for n in ['base','tip']]
    require(tree(a)==BASE[1] and tree(b)==TIP[1],'tree mismatch')
    diff=[[k,a.get(k),b.get(k)] for k in sorted(a.keys()|b.keys()) if a.get(k)!=b.get(k)]
    skip={'qualification/sovereign_key_recovery/desktop_trial/'+s+'.py' for s in ['botan_interop','graphical']}
    dirs=['qualification','cryptogenesis','sovereign_compute']
    def modules(x):
        return [k for d in dirs for k in sorted(x) if k.startswith(d+'/') and k.endswith('.py') and k not in skip]
    names=modules(a)
    require(names==modules(b),'package membership')
    patch=[]
    buf=io.BytesIO()
    with zipfile.ZipFile(base/'web/core.zip') as z,zipfile.ZipFile(buf,'w') as output:
        require(z.namelist()==names,'module count/order')
        for k in names:
            old=(base/'baseline'/k).read_bytes()
            new=z.read(k)
            require(git('blob',old)==a[k][1] and git('blob',new)==b[k][1],k)
            if old!=new:
                patch.extend(difflib.unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),'a/'+k,'b/'+k))
            output.writestr(zipfile.ZipInfo(k),new,compress_type=zipfile.ZIP_DEFLATED)
    require(buf.getvalue()==(base/'web/core.zip').read_bytes(),'zip rebuild requires pinned zlib')
    for name in ['worker.js','journal.js','runtime.js','port.py','field.py']:
        require(git('blob',(base/'web'/name).read_bytes())==b['research/genesis_test/join/native/web/'+name][1],name)
    for k,v in json.loads((base/'settled.json').read_bytes()).items():
        for p,digest in v['files'].items():
            if p.startswith('kit/NODE-P1/src/'):
                path=p.removeprefix('kit/NODE-P1/src/')
                with zipfile.ZipFile(base/'web/core.zip') as z:
                    require(hashlib.sha256(z.read(path)).hexdigest()==digest,path)
    return diff,''.join(patch)
