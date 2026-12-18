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
