"""Check independently pinned downloads and compute the candidate file inventory offline."""
from hashlib import sha256
from pathlib import Path
import json,sys,zipfile

PIN='440958b63e6bb876e781b509960879afeda3e4968e8db0579c24b91fdedb292c'

def digest(data):
    return sha256(data).hexdigest()

def check(assets,client):
    sums=(assets/'SHA256SUMS').read_bytes()
    if digest(sums)!=PIN:raise ValueError('Wrong TEST release manifest')
    for line in sums.decode().splitlines():
        expected,name=line.split('  ')
        with (assets/name).open('rb') as f:
            h=sha256()
            for part in iter(lambda:f.read(1024*1024),b''):h.update(part)
        if h.hexdigest()!=expected:raise ValueError('Wrong asset '+name)
    with zipfile.ZipFile(assets/'Website.zip') as z:
        orig={k:digest(z.read(k)) for k in z.namelist() if not k.endswith('/')}
    paths=list(client.rglob('*'))
    local={p.relative_to(client).as_posix():digest(p.read_bytes()) for p in paths if p.is_file() and not p.is_symlink()}
    if orig!=local or any(p.is_symlink() for p in paths):
        raise ValueError('Unexpected extracted website')
    from relay import overlay
    patches={name[1:]:digest(content.encode()) for name,content in overlay(client).items()}
    encoded=json.dumps({**orig,**patches},sort_keys=True,separators=(',',':')).encode()
    return dict(manifest=PIN,files=len(orig),patches=patches,candidate=digest(encoded))

if __name__=='__main__':print(json.dumps(check(*map(Path,sys.argv[1:])),indent=2))
