"""Read-only verifier for an externally authenticated Community TEST runtime archive."""
import hashlib, json, os, platform, subprocess, sys, tempfile, zipfile
from pathlib import Path

def check(ok, label):
    if not ok: raise ValueError(label)
def sha(data): return hashlib.sha256(data).hexdigest()
def main():
    root=Path(__file__).resolve().parent
    check(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,'Use -ISB')
    check(platform.machine()=='x86_64' and sys.platform=='linux','Linux x86_64 only')
    binary=root/'python/bin/python3.12'
    check(Path('/proc/self/exe').resolve()==binary,'Wrong interpreter path')
    b=(root/'MANIFEST.json').read_bytes()
    check(len(sys.argv)==2 and sys.argv[1]==sha(b),'Supply independent manifest SHA-256')
    m=json.loads(b)
    check(m['source']=='f1451c5747db481977bc0b1bf2aac89130108ad7' and m['tree']=='aec0f1238818588b9dffd60c5611fb7d378798bd','Wrong original')
    check(m['activation'] is False and m['authority'] is None and m['genesis'] is None,'Unexpected authority')
    seen={}
    for p in root.rglob('*'):
        check(not p.is_symlink() and (p.is_dir() or p.is_file()),'Unexpected file type')
        if p.is_file() and p!=root/'MANIFEST.json':
            seen[str(p.relative_to(root))]=sha(p.read_bytes())
    check(seen==m['files'],'Unexpected inventory')
    check(seen['python/bin/python3.12']==m['interpreter'] and seen['candidate/runtime.json']==m['runtime'],'Wrong runtime')
    lock=json.loads((root/'candidate/runtime.json').read_bytes())
    outer_site={k:v for k,v in seen.items() if k.startswith('python/lib/python3.12/site-packages/')}
    inner_site={k[1:]:v for k,v in lock['files'].items() if k.startswith('@python/lib/python3.12/site-packages/')}
    check(outer_site==inner_site,'Compute inventory mismatch')
    if outer_site:
        check(seen.get('candidate/compute-wheel.sha256')==lock['files'].get('compute-wheel.sha256')
              and 'candidate/compute-wheel.sha256' in seen,'Wrong Compute wheel marker')
    check(seen['candidate/web/worker.js']==m['verifier'] and seen['candidate/service.py']==m['entry'],'Wrong entry')
    check(seen['candidate/web/core.zip']==m['core']=='4be250e6778d3de2a6b090a9a3cb01ad7761de5d8f8f0031f1317cd6c5f5c380','Wrong browser core')
    with zipfile.ZipFile(root/'candidate/web/core.zip') as z:
        check(len(z.namelist())==len(set(z.namelist()))==770,'Module count')
        expected_names={'candidate/baseline/'+n for n in z.namelist()}
        extras={
            'baseline/sovereign_compute/contracts/multi_asset.wat':
                '21db0acb89f69fefa8f4c1a0f80e031051b2d4bd4fae448e3b1a9d05826ecbd4',
            'baseline/sovereign_compute/community_test_lane.py':
                'df7d00d8bc1d2742e77602d451ca6920ccdf5b2cecb4a4be95b6970e42bef9e3',
        } if outer_site else {}
        for name, expected in extras.items():
            path='candidate/'+name
            check(path not in expected_names, 'Asset input overlaps original core')
            check(seen.get(path)==lock['files'].get(name)==expected, 'Asset input mismatch')
            expected_names.add(path)
        check(expected_names=={k for k in seen if k.startswith('candidate/baseline/')},'Module list')
        for p in z.namelist():
            check(sha(z.read(p))==seen['candidate/baseline/'+p],p)
    with tempfile.TemporaryDirectory() as d:
        def call(*args):
            return subprocess.run([binary,'-ISB',root/'candidate/service.py',*args],
                cwd=d,input=b'',env={'PATH':'/usr/bin:/bin'},capture_output=True,timeout=40)
        r=call(m['runtime'],'check','disabled')
        if r.returncode: raise RuntimeError(r.stderr.decode()[-900:])
        info=json.loads(r.stdout)
        check(info['runtime']==m['runtime'] and info['authority'] is False and info['loaded']>0,'Not measured')
        for args in [('0'*64,'check','disabled'),(m['runtime'],'seat-a','new'),(m['runtime'],'sponsor','new')]:
            check(call(*args).returncode!=0,'Negative test')
        if outer_site:
            probe = (
                'from pathlib import Path; import sys; root=Path(sys.argv[1]); '
                'base=root/"candidate/baseline"; site=root/"python/lib/python3.12/site-packages"; '
                'sys.path[:0]=[str(base),str(site)]; '
                'from sovereign_compute import assets,community_test_lane as lane; '
                'assert all(Path(x.__file__).resolve().is_relative_to(base) for x in (assets,lane)); '
                'assert callable(lane.prepare_asset) and assets.module()'
            )
            ready=subprocess.run([binary,'-ISB','-c',probe,root],cwd=d,input=b'',
                env={'PATH':'/usr/bin:/bin'},capture_output=True,timeout=40)
            if ready.returncode: raise RuntimeError('Bundled asset preparation failed: '+ready.stderr.decode()[-700:])
        check(not list(Path(d).iterdir()),'Unexpected state')
    print(json.dumps(dict(info,verified_files=len(seen),modules=770,activation=False,verifier=m['verifier']),sort_keys=True))
if __name__=='__main__':main()
