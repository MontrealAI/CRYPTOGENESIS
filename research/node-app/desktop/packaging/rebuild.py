"""Engineering rebuild from exact hosted test2 runtime bytes. No activation."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def restore(base,components):
    expected={p:h for p,h in known.items() if p.startswith(('bin/','lib/','licenses/'))}
    with subprocess.Popen(['dpkg-deb','--fsys-tarfile',deb],stdout=subprocess.PIPE) as proc:
        with tarfile.open(mode='r|',fileobj=proc.stdout) as tar:
            for info in tar:
                prefix='./opt/sovereign-node-test-mirror/'
                if not info.name.startswith(prefix) or info.isdir():
                    continue
                rel=info.name[len(prefix):]
                if rel not in expected:
                    continue
                assert info.isreg() and not info.mode & 0o6022
                assert Path(rel).as_posix()==rel and '..' not in Path(rel).parts
                assert not rel.endswith(('.pem','.key','.crt','.p12','.journal','.sqlite'))
                target=base/rel
                target.parent.mkdir(parents=True,exist_ok=True)
                with target.open('xb') as f:
                    shutil.copyfileobj(tar.extractfile(info),f)
                assert sha(target)==expected.pop(rel)
        proc.stdout.read()
        assert proc.wait()==0 and not expected
    components.update((item['name'],item['version']) for item in bom['components'])

if __name__=='__main__':
    assert sys.flags.isolated and sys.dont_write_bytecode and __debug__ and os.getuid()!=0
    os.umask(0o077)
    desktop=Path(__file__).resolve().parents[1]
    stage,kit,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
    sys.path[:0]=[str(desktop),str(desktop/'packaging')]
    import assemble,build
    deb=stage/'sovereign-node-test-mirror_0.2.0~test2_amd64_UNSIGNED.deb'
    assert sha(deb)=='0bd1329b050d20ff842241bdb90f734b5a23204bac093b9c9a9372c21bd2d2f9'
    assert sha(stage/'FILES.sha256')=='160341a2ff8dd3bbe5fb13ac06278605411bf8b1da96e41c5c3e333c7eda8081'
    assert sha(stage/'mirror.cdx.json')=='b3f87b8602a8a8bec4b8dc63f23cb04e7dd58d25c3c307483451cd763afb4d20'
    bom=json.loads((stage/'mirror.cdx.json').read_bytes())
    prefix='opt/sovereign-node-test-mirror/'
    known={l[66+len(prefix):]:l[:64] for l in (stage/'FILES.sha256').read_text().splitlines()
           if l[66:].startswith(prefix)}
    build.runtime=restore
    with tempfile.TemporaryDirectory(dir=out.parent) as work:
        app=Path(work)/'software'
        assemble.assemble(kit,app)
        build.build(app,out)
