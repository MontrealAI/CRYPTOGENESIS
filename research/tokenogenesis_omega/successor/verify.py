"""Read-only integrity and cross-report assertions. For full execution see the module guides."""
import json,csv
from collections import Counter
from hashlib import sha256
from pathlib import Path
base=Path(__file__).resolve().parent
def read(path): return json.loads((base/path).read_bytes())
def check():
    for line in (base/'SHA256SUMS').read_text().splitlines():
        pin,name=line.split('  ',1)
        path=base/name
        assert not path.is_symlink() and path.resolve().is_relative_to(base)
        assert sha256(path.read_bytes()).hexdigest()==pin,name
    with open(base/'register.csv') as f:now=list(csv.DictReader(f))
    with open(base.parent/'register.csv') as f:then=list(csv.DictReader(f))
    assert len(now)==len({r['id'] for r in now})==32
    for r,v in zip(then,now,strict=True):
        assert all(v[k]==val for k,val in r.items())
        assert v['formal']=='HOLD' and (base/v['check']).exists()
    assert Counter(x['status'] for x in then)=={'PASS':12,'HOLD':11,'FAIL':7,'NOT RUN':2}
    assert Counter(x['successor'] for x in now)=={'PASS':22,'HOLD':10}
    a,b=read('cover/windows.json'),read('cover/checked.json')
    for cohort,qty,active,orig in [('original',328,82,269),('fresh',103,25,84)]:
        r=a[cohort]
        assert r['primary']==b[cohort]['primary']
        assert len(r['cases'])==120
        assert r['primary']['fixed']['orders']==orig
        for rule in ('choice','first'):
            u=r['primary'][rule]
            assert u['orders']==qty and u['full']==active
            assert u['periods']==r['oracle']['periods']
        assert all(not m['insolvencies'] for m in r['cases'].values())
        assert r['oracle']['orders']==qty+1
    assert read('cover/boundaries.json')['H37']==[26,10]
    assert read('cover/duties.json')['grid']==[972,273]
    x=read('claims/verified.json')
    assert x['height']==x['reconciled']==45 and x['held']==400 and x['fees']==116
    assert x['quorums']==4 and x['checkpoint_pairs']==3
    assert [v[3] for v in x['actions']]==[1000,700]
    assert x['unused'][0]['committed']==327
    y=read('settle/meter-complete.json')
    assert y['complete'] and y['height']==8 and y['gross']-y['charged']==99996
    assert sorted(y['payer_totals'].values())==[2,12]
    assert read('settle/meter-prefix.json')['complete'] is False
    assert read('installed.json')['proof']['height']==21
    assert len(read('interface.json')['panels'])==28
    assert len(read('print.json')['study'])==22 and len(read('print.json')['decision'])==6
    assert all(row['space']>0 for series in read('print.json').values() for row in series)
    print('PASS | 32 paired decisions | 240 rolling comparisons | preserved H37 | 45-block draft | 8-block meter | offline rendering')
if __name__=='__main__':
    if not __debug__: raise RuntimeError('enable assertions')
    check()
