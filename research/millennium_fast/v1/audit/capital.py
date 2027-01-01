"""Closed-form integer audit of the six prospective plant order streams."""
from collections import Counter,defaultdict
import csv,gzip,json,sys
from pathlib import Path
D=Path(__file__).resolve().parent.parent/'research/data'

def run():
    seen=defaultdict(list)
    totals=defaultdict(Counter)
    with gzip.open(D/'capital-evidence.csv.gz','rt') as f:
        for row in csv.DictReader(f):
            key=row.pop('world'),row.pop('rule')
            p={k:int(v) for k,v in row.items()}
            j=seen[key]
            assert p['t']==1200+len(j)
            def amount(name):return min(z[name] for z in (j[-2:]+[p] if key[1]=='trailing' else [p]))
            assert p['cost']==150000
            future=amount('margin_floor')*p['life']
            need=p['cost']//future+1 if future>0 else 11
            gap=min(amount(k) for k in ['orders','compute','energy'])-p['slots']
            available=min(p['earned'],p['cash']-p['protected'])
            cap=0 if need>10 or p['stop'] or not p['sites'] else max(0,min(
                1+(gap-need)//10,p['quote'],p['staff'],p['materials'],available//p['cost']))
            assert 0<=p['ordered']<=cap==p['allowed'],(key,p,cap)
            j.append(p)
            totals[key].update(screened=p['quote'],allowed=cap,ordered=p['ordered'],months=int(p['ordered']>0))
    assert len(seen)==6 and all(len(h)==10800 for h in seen.values())
    with (D/'capital.csv').open() as stream:cache={(r['world'],r['rule']):r for r in csv.DictReader(stream)}
    for (world,k),counts in totals.items():
        row=cache[world,k]
        assert all(int(row[c])==v for c,v in counts.items())
        assert int(row['net'])<int(cache[world,'original']['net'])
    assert len(cache)==9
    print('PASS closed-form maxima for 64,800 months, 6 matched procurement paths')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    run()
