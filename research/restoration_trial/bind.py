"""Read only local review material. Produce data commitments, never document bytes."""
import csv, hashlib, io, json, re, sys, zipfile
from pathlib import Path
def sha(b): return hashlib.sha256(b).hexdigest()
def pair(b): return hashlib.sha384(b).hexdigest()+':'+hashlib.sha3_384(b).hexdigest()
def bind(package,expected):
    raw=package.read_bytes()
    if sha(raw)!=expected: raise ValueError('package')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        manifest={n:h for h,n in (line.split('  ',1) for line in z.read('SHA256SUMS.txt').decode().splitlines())}
        if sorted(z.namelist())!=sorted([*manifest,'SHA256SUMS.txt']) or len(manifest)!=14: raise ValueError('inventory')
        for n,h in manifest.items():
            if sha(z.read(n))!=h: raise ValueError(n)
        def src(prefix):return z.read(next(n for n in manifest if n.startswith('source/'+prefix)))
        sources={k:src(k) for k in ('01','02','03','supplement')}
        for row in csv.DictReader(io.StringIO(src('R3-clause').decode())):
            s=sources[row['source']].decode()
            m=re.search(r'^#{2,3} '+re.escape(row['clause'])+r'\s[^\n]*\n(.*?)(?=^##|\Z)',s,re.M|re.S)
            if not m or sha(m[1].split('| Case |')[0].strip().encode())!=row['body_sha256']: raise ValueError(row['clause'])
        return dict(package=expected,pdf=manifest['Constitution-Omega-v8.8.8-R3.1.pdf'],
                    constitution=pair(sources['01']),charter=pair(sources['02']),assurance=pair(sources['03']),
                    supplement=sha(sources['supplement']),register=sha(src('R3-clause')),
                    scope=sha(src('R3.1-scope')),cases=sha(src('R3-additional')),minimum=sha(src('R2-minimum')))
if __name__=='__main__':
    print(json.dumps(bind(Path(sys.argv[1]),sys.argv[2]),indent=2,sort_keys=True))
