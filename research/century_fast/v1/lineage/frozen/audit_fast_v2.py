"""Independent export arithmetic, not verification of scenario assumptions."""
from decimal import Decimal
from collections import defaultdict,deque
import csv,json,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
A=Decimal(15)*10**15;S=Decimal(128)*10**18;W=Decimal(118350166039396)*10**6
def pct(v,d):return max(Decimal(0),v)*100/d
def approx(actual,expected):
    assert abs(Decimal(actual)-expected)<Decimal('1e-22'),(actual,expected)
rows=list(csv.reader((root/'capture-fast-v2-en-fr.csv').open(encoding='utf-8')))[1:]
previous={}; agi=defaultdict(Decimal); rolling=defaultdict(lambda:deque(maxlen=12)); seen=set(); counts=defaultdict(int); main={}
for r in rows:
    case,month,phase=r[:3];key=(case,month)
    assert key not in seen;seen.add(key)
    year,mm=map(int,month.split('-'));period=year*12+mm
    assert period==previous.get(case,2026*12+12)+1;previous[case]=period;counts[case]+=1
    demand,attempted,recorded=map(int,r[3:6]); net=Decimal(r[6])
    assert 0<=recorded<=attempted<=demand
    assert int(r[13])==10**18
    if phase=='conditional-AGI':agi[case]+=net
    approx(r[7],pct(agi[case],A))
    if phase=='conditional-ASI':
        approx(r[8],pct(net*12,S))
        rolling[case].append(net)
        if len(rolling[case])<12:assert r[9]==r[10]==''
        else:
            approx(r[9],pct(sum(rolling[case]),S));approx(r[10],pct(sum(rolling[case]),W))
    else:
        assert r[8]==r[9]==r[10]==''
    approx(r[11],pct(Decimal(attempted),Decimal(demand)) if demand else Decimal(0))
    assert len(r[14])==64 and all(ch in '0123456789abcdef' for ch in r[14])
    if case=='FAST-TAKEOFF' and month in ['2027-12','2028-06','2028-12','2029-06','2029-12','2030-06','2030-12','2031-12','2032-12','2060-12']:
        main[month]={'phase':phase,'modeled_monthly_net_USD':r[6],'AGI_cumulative_ref_pct':r[7],'ASI_annualized_IMF_pct':r[8],'ASI_trailing_12_IMF_pct':r[9]}
assert len(rows)==5304 and set(counts.values())=={408} and len(counts)==13
report={'scope':'independent model export arithmetic only; no factual economic forecast, issuance, prices or valuation','rows':len(rows),'scenarios':len(counts),'simulated_supply_atoms_each_month':10**18,'csv_sha256':hashlib.sha256((root/'capture-fast-v2-en-fr.csv').read_bytes()).hexdigest(),'main':main}
print(json.dumps(report,indent=2))
