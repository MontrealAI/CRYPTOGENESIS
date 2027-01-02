"""Verify recorded specimens, or compare a fresh independent run with numerical records."""
from pathlib import Path
import hashlib,sys,subprocess,tempfile,json,zipfile,os
if not __debug__:raise ValueError('assertions required')
ROOT=Path(__file__).resolve().parent

def readpins():
    for line in (ROOT/'PROFILE.sha256').read_text().splitlines():
        h,name=line.split('  ')
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h,name

def verify(tmp,fresh):
    import trial
    if fresh:
        trial.generate(tmp)
    else:
        path=ROOT/'histories.zip'
        h=(ROOT/'histories.sha256').read_text().split()[0]
        assert hashlib.sha256(path.read_bytes()).hexdigest()==h
        with zipfile.ZipFile(path) as z:
            assert all(len(Path(n).parts)==2 and Path(n).parts[0] in trial.MODES and
                       Path(n).suffix=='.json' for n in z.namelist())
            assert len(set(z.namelist()))==len(z.namelist()) and z.testzip() is None
            z.extractall(tmp)
    second=json.loads(subprocess.check_output([sys.executable,'-B',str(ROOT/'detached.py'),str(tmp)]))
    out=[]
    for mode,item in zip(trial.MODES,second,strict=True):
        result=trial.trace(tmp,mode,False)
        assert result['head']==item['head'] and result['blocks']==item['blocks']
        assert result['end']==item['balances'] and result['issued']==item['issuance']
        cert=trial.screening(mode)['certificate']
        x=trial.read(tmp/mode/'index.json')
        out.append(dict(**result,comparison={k:cert[k] for k in ['lower','outsideUpper','margin','new','free','outlay','reason','offset','compared']},
                        roots=item['reconstructedRoots'],components=item['signatureComponents'],refused=x['refused']))
    assert len({r['origin'] for r in out})==len(trial.MODES)==4
    return out

def main():
    readpins()
    fresh='--fresh' in sys.argv
    with tempfile.TemporaryDirectory() as td:
        out=verify(Path(td),fresh)
    pins=ROOT/'results.json'
    if '--record' in sys.argv:
        assert not pins.exists() and not fresh
        pins.write_text(json.dumps(out,indent=2)+'\n')
    recorded=json.loads(pins.read_text())
    if fresh:
        for row,old in zip(out,recorded,strict=True):
            for k in ('head','origin'):
                assert row.pop(k)!=old.pop(k)
    assert out==recorded
    subprocess.run([sys.executable,'-B',str(ROOT/'challenge.py')],check=True)
    print('PASS bounded TEST', 'new' if fresh else 'retained',len(out),
          {k:sum(row[k] for row in out) for k in ['blocks','roots','components','refusals']})
if __name__=='__main__':main()
