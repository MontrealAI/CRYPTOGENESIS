"""Apply the original H25 and H26 test vectors and controls against the new TEST runtime."""
from pathlib import Path
import sys,json,hashlib,tempfile,shutil,zipfile,subprocess,concurrent.futures
if not __debug__:raise ValueError('assertions required')
here=Path(__file__).resolve().parent
src=here.parent/'base'
def patch(s,before,after):
    if s.count(before)!=1:raise ValueError('original changed '+before)
    return s.replace(before,after)
def stage(tmp):
    for line in (here/'regression-sources.sha256').read_text().splitlines():
        h,f=line.split('  ')
        assert hashlib.sha256((src/'protocol'/f).read_bytes()).hexdigest()==h,f
    d=tmp/'native';d.mkdir()
    for k in ['binding.py','terms.py','basis.py','book.json','potential.py','rehearse.py','PROFILE.sha256']:
        shutil.copyfile(here/k,d/k)
    shutil.copytree(src/'main',tmp/'base/main')
    for name in ['economics/menu.json','constitution/changes.json']:
        f=tmp/'base'/name;f.parent.mkdir()
        shutil.copyfile(src/name,f)
    baseline=src/'protocol'
    shutil.copyfile(baseline/'holdout-seed.txt',d/'holdout-seed.txt')
    with (d/'rehearse.py').open('a') as out:
        original=(baseline/'rehearse.py').read_text()
        out.write(original[original.index('def traditional('):])
    s=patch((baseline/'qualify.py').read_text(),'FREEZE.sha256','PROFILE.sha256')
    (d/'qualify.py').write_text(s)
    s=(baseline/'detached.py').read_text()
    s=patch(s,'isolated-test/v1/','isolated-test/v2/')
    s=patch(s,"m=dict(phase='B'", "m=dict(market='common',standDown=None,phase='B'")
    s=s.replace("ROOT.parent/'","ROOT.parent/'base/")
    (d/'detached.py').write_text(s)
    s=(baseline/'boundary.py').read_text()
    s=patch(s,'def profile():',"def profile(mode='common'):")
    s=patch(s,"'rehearse.py','boundary.py'","'rehearse.py','boundary.py','basis.py','book.json'")
    s=s.replace('HERE.parent/',"HERE.parent/'base'/").replace("base/'main'","base/'base/main'").replace("base/'constitution","base/'base/constitution")
    (d/'boundary.py').write_text(s)
    return d
def full(tmp,generate):
    d=stage(tmp)
    archive=tmp/'evidence'
    path=here/'regression.zip'
    if generate:
        archive.mkdir()
    else:
        assert hashlib.sha256(path.read_bytes()).hexdigest()==(here/'regression.sha256').read_text().split()[0]
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None and all(archive in (archive/n).resolve().parents for n in z.namelist())
            z.extractall(archive)
    def run(script,*args):
        return subprocess.check_output([sys.executable,'-B',str(d/script),*map(str,args)],cwd=d)
    def ordinary():
        primary=archive/'primary'
        if generate:run('rehearse.py',primary)
        a=json.loads(run('qualify.py',primary))
        b=json.loads(run('detached.py',primary))
        assert a['head']==b['head'] and a['refusalCount']==89 and b['blocks']==25
        assert b['signatureComponents']==560 and b['reconstructedRoots']==26
        assert b['balances']['Owner']==52200000000000000
        return dict(primary=a,detached=b)
    def limits():
        boundary=archive/'boundary.zip'
        c=json.loads(run('boundary.py',*(['--create'] if generate else []),boundary))
        assert c['transitionHash']==hashlib.sha256((here/'potential.py').read_bytes()).hexdigest()
        assert c['blocks']==26 and c['additionalFullySignedRefusals']==12 and c['cumulative']==10**18
        assert c['afterRetirement']==10**18-1 and not any(c['available'].values())
        return c
    with concurrent.futures.ThreadPoolExecutor(2) as workers:
        a=workers.submit(ordinary);b=workers.submit(limits)
        result=dict(**a.result(),limits=b.result())
    assert result['primary']['head']!=result['limits']['head']
    return result
if __name__=='__main__':
    record='--record' in sys.argv
    generate=record or '--fresh' in sys.argv
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        observed=full(tmp,generate)
        summary=here/'regression.json'
        if record:
            assert not summary.exists()
            archive=here/'regression.zip'
            with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
                for f in sorted((tmp/'evidence').rglob('*')):
                    if f.is_file():z.write(f,f.relative_to(tmp/'evidence'))
            (here/'regression.sha256').write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+'  regression.zip\n')
            summary.write_text(json.dumps(observed,indent=2)+'\n')
        prior=json.loads(summary.read_bytes())
        if generate and not record:
            for group in observed:
                for key in ('head','origin'):
                    if key in prior[group]:assert prior[group].pop(key)!=observed[group].pop(key)
        assert observed==prior
    print('PASS new TEST implementation under original 25+26 signed block controls, 89+12 refusals, 6000 menus')
