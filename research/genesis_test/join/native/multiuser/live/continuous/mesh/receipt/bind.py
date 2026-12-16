"""Create a separate offline copy of the private TEST controls for the corrected app.
This does not install, start, commission, or resume a service.
"""
from pathlib import Path
import json
import sys
from prepare import BASE, digest

HERE = Path(__file__).resolve().parent
NEW = '9708a7f6139b7a85336398128e6fc6f440af06615f98d5c85b0e4968f3bfae6e'
INPUTS = {
    'fence.py':'a958473f4943a033c84808567e18b3aaee29edbe66358f35d52348c20c33fdc2',
    'gap/continue.sh':'bb976132820b4b8f5f672d8b973ee1fd3c2c52e2c40cc3909ab12379d4b48ecf',
    'gap/trial.py':'64279eef6be8b0fb951bd86b1269e4917c8de9387c76040c43e882dfb0994125',
    'gap/audit.py':'b21cc0fc5059b24f9253686c9b4410b7d2a3f948e0f86cbefbf0b9e46ddff05f',
}


def verify(app):
    data=(app/'FRONTS.json').read_bytes()
    if digest(data)!=NEW:
        raise ValueError('Wrong receipt build')
    expected=json.loads(data)['files']
    if app.is_symlink() or any(p.is_symlink() for p in app.rglob('*')):
        raise ValueError('Indirect app path')
    files={str(p.relative_to(app)):digest(p.read_bytes()) for p in app.rglob('*') if p.is_file()}
    if files!={**expected,'FRONTS.json':NEW}:
        raise ValueError('Different application')


def bind(app, out):
    verify(app)
    files={}
    for name,pin in INPUTS.items():
        data=(HERE.parent/'fronts'/name).read_bytes()
        if digest(data)!=pin:
            raise ValueError('Changed control '+name)
        if name in ('gap/continue.sh','fence.py'):
            if data.count(BASE.encode())!=1:
                raise ValueError('Expected a single app pin')
            data=data.replace(BASE.encode(),NEW.encode())
        if name=='fence.py':
            # Bind to the identical exclusive inbox implementation in this copy.
            data=data.replace(b"parents[2]/'commission'/'admission.py'",b"parent/'admission.py'")
        files[name]=data
    data=(HERE.parents[1]/'commission/admission.py').read_bytes()
    if digest(data)!='ede0369cda0435f900550790dbe8dea1feafd3e4c2d1188f61f5b6dd20a21410':
        raise ValueError('Changed lock')
    files['admission.py']=data
    out.mkdir(mode=0o700)
    for name,data in files.items():
        (out/name).parent.mkdir(exist_ok=True)
        (out/name).write_bytes(data)
    return {k:digest(v) for k,v in files.items()}


if __name__=='__main__':
    print(json.dumps(bind(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
