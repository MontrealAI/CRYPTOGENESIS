"""Read only the disjoint E manifest. Original A/B/C remain locked by range.py."""
from pathlib import Path
import json,hashlib,sys
D=Path(__file__).resolve().parent
PIN='98f796933c30e83764faa766aaa1ca2c494f9ec46e5e591e630869dac919471d'
def inventory():
    blob=(D/'next-terms.json').read_bytes()
    if hashlib.sha256(blob).hexdigest()!=PIN:raise ValueError('changed E terms')
    return json.loads(blob)['batch']
def files():
    out={}
    for n,m in inventory().items():
        src=D/'inputs'/'E'/n
        if not src.is_file() or src.is_symlink():raise ValueError('need E inputs')
        data=src.read_bytes()
        if hashlib.sha256(data).hexdigest()!=m['sha256']:raise ValueError('input changed')
        out[n]=data
    return out
if __name__=='__main__':
    for n,m in inventory().items():
        body=(Path(sys.argv[1])/m['origin']).read_bytes()
        if hashlib.sha256(body).hexdigest()!=m['sha256']:raise ValueError(n)
        dst=D/'inputs'/'E'/n
        dst.parent.mkdir(exist_ok=True,parents=True)
        if not dst.exists():
            with dst.open('xb') as f:f.write(body)
    print(len(files()))
