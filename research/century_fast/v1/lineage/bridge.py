"""Accounting decomposition in nominal model cents. Units differ by construction."""
import csv,hashlib,io,importlib.util,sys,json
from pathlib import Path

root=Path(__file__).resolve().parent
src=root/'frozen/chronos_fast_transition.py'
if hashlib.sha256(src.read_bytes()).hexdigest()!=json.loads((root/'pins.json').read_bytes())['sources'][src.name]['sha256']:
    raise ValueError('legacy source changed')
spec=importlib.util.spec_from_file_location('origin',src)
legacy=importlib.util.module_from_spec(spec)
sys.modules['origin']=legacy
spec.loader.exec_module(legacy)
before=legacy.simulate(legacy.CASES[0])['rows']
after=list(csv.DictReader((root.parent/'data/fast.csv').read_text().splitlines()))
out=io.StringIO()
w=csv.writer(out,lineterminator='\n')
w.writerow('window quantity_legacy quantity_new qualified_gross_legacy_cents collected_new_cents opex_legacy_cents opex_new_cents reinvestment_legacy_cents capex_new_cents net_legacy_cents net_new_cents price_term_cents quantity_term_cents cost_term_cents capital_term_cents net_difference_cents'.split())
for first,last in [(0,5),(6,35),(36,47),(60,71),(396,407),(0,407)]:
    q0=q1=g0=g1=op0=op1=k0=k1=price=qty=0
    for i in range(first,last+1):
        a,b=before[i],after[i]
        if a['month']!=b['date']:
            raise ValueError('calendar alignment')
        d=a['delta']
        u,v=d['recorded'],int(b['accepted'])
        p,r=a['price_cents'],int(b['price'])*100
        q0+=u
        q1+=v
        g0+=d['gross_qualified_cents']
        g1+=int(b['collections'])*100
        op0+=d['full_operating_cost_cents']
        op1+=int(b['opex'])*100
        k0+=d['reinvestment_cents']
        k1+=int(b['capex'])*100
        price+=(u+v)*(r-p)//2
        qty+=(v-u)*(p+r)//2
    n0,n1=g0-op0-k0,g1-op1-k1
    delta=n1-n0
    if delta!=price+qty+op0-op1+k0-k1:
        raise ValueError('bridge mismatch')
    w.writerow([after[first]['date']+'/'+after[last]['date'],q0,q1,g0,g1,op0,op1,k0,k1,n0,n1,price,qty,op0-op1,k0-k1,delta])
print(out.getvalue(),end='')
