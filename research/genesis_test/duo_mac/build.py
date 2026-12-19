"""Rebuild original public modules. Reject any difference from the field inventory."""
import pathlib,sys,zipfile,subprocess,hashlib
root=pathlib.Path(sys.argv[1])
exclude={'qualification/sovereign_key_recovery/desktop_trial/'+p+'.py' for p in ('botan_interop','graphical')}
paths=[p for d in ('qualification','cryptogenesis','sovereign_compute') for p in sorted((root/d).rglob('*.py')) if p.relative_to(root).as_posix() not in exclude]
if len(paths)!=770:raise ValueError(len(paths))
with zipfile.ZipFile('site/core.zip','w') as z:
    for p in paths:
        z.writestr(zipfile.ZipInfo(p.relative_to(root).as_posix()),p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
for line in pathlib.Path('site.sha256').read_text().splitlines():
    digest,name=line.split('  ')
    p=pathlib.Path(name)
    if name.startswith('site/py/') and not p.exists():
        p.parent.mkdir(exist_ok=True)
        subprocess.run(['curl','-fsSL','--retry','3','-o',name,'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/'+p.name],check=True)
    if hashlib.sha256(p.read_bytes()).hexdigest()!=digest: raise ValueError(name)
    print('matched',name)
