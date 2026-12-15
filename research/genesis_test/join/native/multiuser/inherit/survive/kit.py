"""Derive from the verified payment baseline. No Compute runtime in this kit."""
import hashlib,json,sys,shutil,subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
parent=here.parent
web=parent.parent.parent/'web'
phone=parent.parent/'phone2'


def edit(file,before,after):
    data=file.read_text()
    assert data.count(before)==1,before
    file.write_text(data.replace(before,after))


def build(out):
    out=Path(out).resolve()
    subprocess.run([sys.executable,'rebuild.py',str(web),str(out)],cwd=phone,check=True)
    for name in ('index.html','phone.js'):
        shutil.copy(here/name if (here/name).exists() else parent/name,out)
    shutil.copy(here/'stream.js',out)
    edit(out/'index.html','<p id="expiry">','<p id="confirmed"></p><p id="expiry">')
    edit(out/'index.html','<script src="phone.js">','<script src="stream.js"></script><script src="phone.js">')
    (out/'field.py').write_bytes((web/'field.py').read_bytes()+b'\n'+(here/'stream.py').read_bytes())
    edit(out/'worker.js','    if(guard)await guard.check()',"""    if(data[0]==='heap_bytes'){
      postMessage({result:py._module.HEAPU8.byteLength});return
    }
    if(guard)await guard.check()""")
    mesh=out/'mesh.js'
    mesh.write_text(mesh.read_text().split('async function fetchParts')[0])
    network=out/'network.js'
    edit(network,'let sock,chain=', 'let route=0,sock,chain=')
    edit(network,"'wss://'+location.host", "endpoint(config.relays[route++%config.relays.length]).replace(/^http/,'ws')")
    edit(network,'const submit=item&&(sentOn!==sock||Date.now()>=retryAfter)',
         "const submit=item&&(key==='intent'?!sentOn:sentOn!==sock||Date.now()>=retryAfter)")
    return {p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(out.rglob('*')) if p.is_file()}


if __name__=='__main__':
    print(json.dumps(build(sys.argv[1]),indent=2))
