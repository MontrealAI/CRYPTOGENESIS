"""Construct a new private loopback kit, never edit the pinned phone2 kit."""
import hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
base = here.parent.parent
def build(out):
    out = Path(out).resolve()
    subprocess.run([sys.executable,'rebuild.py',str(base/'web'),str(out)],cwd=here.parent/'phone2',check=True)
    def append(name,*paths):
        with (out/name).open('ab') as f:
            for path in paths:
                f.write(b'\n'+(here/path).read_bytes()+b'\n')
    shutil.copy(here/'strict.py',out)
    append('field.py','../candidate/extension.py','operations.py')
    field = out/'field.py'
    line = '    self._fresh()\n    accounts=current.state["accounts"]'
    source = field.read_text()
    if source.count(line) != 1:
        raise ValueError("unexpected wallet adapter")
    field.write_text(source.replace(line, '    self.rows=rows\n'+line))
    network = out/'network.js'
    bus = (base/'web/network.js').read_text().split('class Bus{')[1].split('async function pinHistory')[0]
    transport = network.read_text().replace("'wss://'+location.host", "endpoint(location.origin).replace(/^http/,'ws')+''")
    transport = transport.replace("const submit=item&&(sentOn!==sock||Date.now()>=retryAfter)",
        "const submit=item&&(key==='intent'?!sentOn:sentOn!==sock||Date.now()>=retryAfter)")
    network.write_text(transport+'\nclass Bus{'+bus)
    mesh = out/'mesh.js'
    mesh.write_text(mesh.read_text().replace("credentials:'same-origin'","credentials:'omit'"))
    worker = out/'worker.js' 
    content=worker.read_text().replace("  py.runPython(await(await fetch('field.py'))",
        "  py.runPython(await(await fetch('strict.py')).text())\n  py.runPython(await(await fetch('field.py'))")
    worker.write_text("""function runStrict(raw,readOnly,args){
 const bytes=Uint8Array.from(atob(raw),c=>c.charCodeAt(0))
 const instance=new WebAssembly.Instance(new WebAssembly.Module(bytes))
 return instance.exports[readOnly?'query':'execute'](...JSON.parse(args).map(BigInt)).toString()
}
"""+content)
    for name in ('lab.html','lab.js','phone.js','index.html','phone.css'):
        if (here/name).exists():
            shutil.copy(here/name,out)
    files={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
           for p in sorted(out.rglob('*')) if p.is_file()}
    return files
if __name__=='__main__':
    print(json.dumps(build(sys.argv[1]),indent=2))
