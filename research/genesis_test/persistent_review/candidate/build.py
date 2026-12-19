"""Build a TEST worker from reviewed #190 files, independently of the integrated Python payload."""
from pathlib import Path
import sys,json,hashlib,zipfile,io
sys.path.insert(0,str(Path(__file__).resolve().parent))
from source import BASE,TIP,git,tree,require
from review import raw,read,sha
from pathlib import Path
R=Path(__file__).resolve().parent
def build():
    a,b=[read(R/(n+'.json')) for n in ('base','tip')]
    require(tree(a)==BASE[1] and tree(b)==TIP[1],'Git inventories')
    dirs=['qualification','cryptogenesis','sovereign_compute']
    omit={'qualification/sovereign_key_recovery/desktop_trial/'+p+'.py' for p in ('botan_interop','graphical')}
    paths=[k for d in dirs for k in sorted(a) if k.startswith(d+'/') and k.endswith('.py') and k not in omit]
    changed={}
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for k in paths:
            data=(R/'baseline'/k).read_bytes()
            require(git('blob',data)==a[k][1],k)
            if a[k]!=b[k]: changed[k]=dict(test=b[k][1],baseline=a[k][1],selected_sha256=sha(data))
            z.writestr(zipfile.ZipInfo(k),data,compress_type=zipfile.ZIP_DEFLATED)
    require(len(paths)==770 and len(changed)==14,'inventory')
    web=R/'web'
    old='61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd'
    new=sha(buf.getvalue())
    prefix='research/genesis_test/join/native/web/'
    for k in ['field.py','port.py','runtime.js','worker.js','journal.js']:
        data=(web/k).read_bytes()
        if k=='worker.js': data=data.replace(new.encode(),old.encode())
        require(git('blob',data)==b[prefix+k][1],k)
    return buf.getvalue(),(web/'worker.js').read_bytes().replace(old.encode(),new.encode()),changed
if __name__=='__main__':
    core,worker,report=build()
    (R/'web/core.zip').write_bytes(core)
    (R/'web/worker.js').write_bytes(worker)
    (R/'selection.json').write_bytes(raw(report))
    print(sha(core))
