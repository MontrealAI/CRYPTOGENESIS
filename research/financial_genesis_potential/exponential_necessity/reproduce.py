"""Fresh, disposable exact C1 derivative qualification; no real SOV or remote action."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import argparse,json,shutil,subprocess,sys,zipfile

HERE=Path(__file__).resolve().parent
BASE='325abc6dba7c1e9828d9f39f4f555867ce286c78028d265c66094ac62a93ecbd'
DERIVATIVE='6a46607cde8cb4699bfef3149b105b0869f8665fbf31f6e4bdb7e833dd7fd309'
OVERRIDE='1b4c453e42779427ed5dc53d8b64a652309307175f875827612ba15246de795e'

def check(ok,label):
    if not ok: raise ValueError(label)

def run(*args,cwd=None):
    return subprocess.check_output([sys.executable,*map(str,args)],cwd=cwd)

def digest(p):return sha256(p.read_bytes()).hexdigest()

def add(app, files, expected):
    manifest=app/'MANIFEST.json'; m=json.loads(manifest.read_bytes())
    for f in files:
        check(f not in m,'existing candidate member must be immutable')
        shutil.copyfile(HERE/f,app/f);m[f]=digest(app/f)
    manifest.write_text(json.dumps(dict(sorted(m.items())),indent=2)+'\n')
    check(digest(manifest)==expected,'exact derivative identity')

def verify_archive(p,expected):
    check(digest(p)==expected,'exact original C1 archive')
    with zipfile.ZipFile(p) as z:
        m=json.loads(z.read('MANIFEST.json'));check(set(z.namelist())==set(m)|{'MANIFEST.json'},'manifest inventory')
        check(all(sha256(z.read(f)).hexdigest()==h for f,h in m.items()),'C1 member digest')

def reproduce(source):
    check(__debug__,'assertions required')
    for script,record in [('qualify_policy.py','policy-results.json'),('compare_schedule.py','schedule-results.json')]:
        check(json.loads(run('-B',HERE/script))==json.loads((HERE/record).read_bytes()),'deterministic model '+script)
    checks=run('-B',HERE/'test_schedule.py').decode()
    # Native artifacts are genuinely regenerated, not copied from the earlier archive.
    with TemporaryDirectory() as tmp:
        root=Path(tmp);financial=root/'source';financial.mkdir()
        for sub in ('candidate','successor'):
            shutil.copytree(source/sub,financial/sub,ignore=shutil.ignore_patterns('base','__pycache__'))
        shutil.copyfile(source/'Potential-Review.zip',financial/'Potential-Review.zip')
        run('-B',financial/'successor/bootstrap.py')
        orig=root/'baseline.zip';run('-B',financial/'candidate/build.py',orig);verify_archive(orig,BASE)
        app=root/'app';app.mkdir()
        with zipfile.ZipFile(orig) as z:z.extractall(app)
        add(app,['prospective_policy.py','derivative.py','native_test.py'],DERIVATIVE)
        original=json.loads(run('-IB',app/'native_test.py',root/'fresh'))
        shutil.copyfile(HERE/'observer_optional.py',app/'observer_optional.py')
        replay=[json.loads(run('-IB',app/'observer_optional.py',root/'fresh'/n)) for n in ('protected-original','optional-stand-down')]
        # Reader is separate and not included in signed candidate manifest.
        add(app,['native_override.py','test_native_override.py'],OVERRIDE)
        override=json.loads(run('-IB',app/'test_native_override.py',root/'override'))
        shutil.copyfile(HERE/'observer_override.py',app/'observer_override.py')
        replay.append(json.loads(run('-IB',app/'observer_override.py',root/'override')))
        h=original['histories'];check([x['frames'] for x in h]+[override['frames']]==[11,8,12],'fresh block coverage')
        check(original['capAt5']==187,'atom ceiling')
        check(sum(len(x['refusals']) for x in h)+len(override['negative'])==17,'fresh refusal coverage')
        check([x['reconstructedRoots'] for x in replay]==[12,9,13],'independent root coverage')
        check([x['signatureComponents'] for x in replay]==[418,318,456],'independent signature coverage')
        check(all(x['balances']['Owner']==52200000000000000 for x in replay),'Founder invariant')
        check([x['issuance']['ECOSYSTEM'] for x in replay]==[3000,0,3000],'protected, refused and separately reapproved settlements')
        return {'source_archive':BASE,'derivative':DERIVATIVE,'override':OVERRIDE,'fresh_blocks':[11,8,12],
                'roots':[12,9,13],'signature_components':[418,318,456],'refusals':17,
                'cap_at_5_atoms':187,'ecosystem_issued_atoms':[3000,0,3000],'schedule_controls':checks.strip(),'scope':'separate local valueless TEST fixtures; no production or lawful adoption'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('financial_source',type=Path);a=p.parse_args()
    print(json.dumps(reproduce(a.financial_source.resolve()),indent=2,sort_keys=True))
