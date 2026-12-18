from pathlib import Path
import sys,hashlib,json,os
R=Path(__file__).resolve().parent
def require(ok,reason):
    if not ok: raise ValueError(reason)
def sha(b): return hashlib.sha256(b).hexdigest()
def raw(v): return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def inventory():
    result={}
    for d in ['baseline','web','lib']:
        for p in (R/d).rglob('*'):
            require(not p.is_symlink(),'unexpected link')
            if p.is_file(): result[str(p.relative_to(R))]=sha(p.read_bytes())
    for p in [*R.glob('*.py'),R/'base.json',R/'tip.json',R/'selection.json',R/'package-lock.json']:
        require(not p.is_symlink(),'linked input')
        result[p.name]=sha(p.read_bytes())
    return dict(scope='disposable TEST only',files=result,python=sys.version,executable=sha(Path('/proc/self/exe').read_bytes()))
def verify(pin):
    content=(R/'runtime.json').read_bytes()
    require(sha(content)==pin,'runtime pin')
    require(raw(inventory())==content,'runtime substitution')
if __name__=='__main__':
    content=raw(inventory())
    (R/'runtime.json').write_bytes(content)
    print(sha(content))
