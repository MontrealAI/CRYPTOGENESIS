"""Rebuild pinned economics and strategic controls without modifying any frozen outputs."""
import gzip, hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
C=ROOT.parent/'research'/'century'
PINS=json.loads((ROOT/'pins.json').read_bytes())['checks']

def sha(x): return hashlib.sha256(x).hexdigest()

def replay():
    assert __debug__
    for key,digest in PINS.items():
        if '/' in key:
            assert sha((ROOT/key).read_bytes())==digest,key
    with tempfile.TemporaryDirectory() as d:
        q=Path(d)
        for script in ('selection.py','batch.py'):
            shutil.copyfile(ROOT/'tokenogenesis'/script,q/script)
        for script in ('matrix.py','chronos_fast_transition.py','sensitivity.csv'):
            shutil.copyfile(ROOT/'sensitivity'/script,q/script)
        run=lambda *cmd:subprocess.check_output(cmd,cwd=q)
        for sub,src,expected in [('sensitivity','matrix.py','sensitivity.csv'),
                                 ('tokenogenesis','batch.py','batch.json'),
                                 ('tokenogenesis','selection.py','selection.json')]:
            data=run(sys.executable,'-B',src)
            if src=='selection.py': data=(q/expected).read_bytes()
            assert data==(ROOT/sub/expected).read_bytes(),(src,sha(data))
        for name in ('model.js','games/policy.js','build.js'):
            (q/name).parent.mkdir(exist_ok=True)
            shutil.copyfile(C/name,q/name)
        run('node','build.js')
        tours=json.loads((q/'data/inputs.json').read_bytes())
        assert sha((q/'data/inputs.json').read_bytes())==PINS['../research/century/data/inputs.json']
        for name in tours['cases']:
            b=(q/'data'/(name+'.csv')).read_bytes()
            assert b.count(b'\n')==1201 and sha(b)==PINS[name],name
            assert b==gzip.decompress((C/'data'/(name+'.csv.gz')).read_bytes()),name
        assert len(tours['cases'])==29
        assert (q/'data/scorecard.csv').read_bytes()==(C/'data/scorecard.csv').read_bytes()
    v=json.loads((ROOT/'tokenogenesis/verification.json').read_bytes())
    for k,total in v['totals'].items():
        assert total==sum(r[k] for r in v['cohorts'].values())
    rows=json.loads((ROOT/'tokenogenesis/joint.json').read_bytes())
    assert len({(r['mode'],r['R'],r['H'],r['rule']) for r in rows})==len(rows)==72
    result={}
    for r in rows:
        if r['mode']=='self' and r['R']==144 and r['H']==0:
            assert r['orders']==v['totals']['fixed_filled' if r['rule']=='fixed' else 'best_filled']
            result[r['rule']]=[r[k] for k in ('orders','covered_orders','fee_only_paths')]
    assert result=={'fixed':[352,343,2],'choice':[428,426,2]}
    print('PASS 29 × 1200 monthly rows identical to Century-Fast-v1 pins, exact scorecard')
    print('PASS exact 17-way sensitivity replay, #449 batch + selection byte replays')
    print('PASS #449 funding table reconciliation (orders, covered orders, fee-only paths)',result)

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Run without -O')
    replay()
