"""Reproducible four-NODE private TEST. Accept only the exact B2 archive."""
from pathlib import Path
import hashlib, os, subprocess, tempfile, tarfile, shutil
src=Path(__file__).resolve().parent
archive=Path('B2.tar.gz')
if hashlib.sha256(archive.read_bytes()).hexdigest()!='c88a8da4f89a7eade1762e124adaed100fa918ed9a7a2625dc7b5420de7a92c4':
    raise ValueError('B2 digest mismatch')
os.umask(0o077)
with tempfile.TemporaryDirectory(dir='.') as temporary:
    work=Path(temporary)
    with tarfile.open(archive,'r:gz') as t:
        t.extractall(work,filter='data')
    base=work/'B1'
    subprocess.run(['sha256sum','--quiet','--check','FILES.sha256'],cwd=base,check=True)
    out=work/'Four-NODE-TEST'
    out.mkdir()
    for entry in ['node','node_modules','gossip','licenses','DENQUE-LICENSE','GOSSIPSUB-LICENSE','NODE-LICENSE']:
        (base/entry).rename(out/entry)
    for name,before in [('entrance.mjs','// Host supplies'),('relay-window.mjs','// The trusted host must')]:
        raw=(base/name).read_text()
        if before not in raw:raise ValueError(name)
        raw=raw.split(before)[0].replace("import { transferWindow, startMeteredRelay } from './relay-window.mjs'\n","")
        (out/name).write_text(raw)
    names='host fixture client-policy commission-roles dialer four-node-links receiver replica route-availability source-bound-relay source-tcp'
    for name in [n+'.mjs' for n in names.split()]+['OPERATIONS.md']:
        shutil.copyfile(src/name,out/name)
    files=sorted((p for p in out.rglob('*') if p.is_file()),key=bytes)
    with (out/'FILES.sha256').open('x') as h:
        for p in files:h.write(hashlib.sha256(p.read_bytes()).hexdigest()+'  ./'+str(p.relative_to(out))+'\n')
    for p in [out,*out.rglob('*')]:
        if p.is_symlink():raise ValueError(p)
        p.chmod(0o700 if p.is_dir() or p==out/'node' else 0o600)
    subprocess.run(['bash','-eo','pipefail','-c','tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner -cf - Four-NODE-TEST | gzip -1n > Four-NODE-TEST.tar.gz'],cwd=work,check=True)
    result=work/'Four-NODE-TEST.tar.gz'
    digest=hashlib.sha256(result.read_bytes()).hexdigest()
    os.link(result,result.name)
    print(digest,result.name,len(files),'inventory entries')
