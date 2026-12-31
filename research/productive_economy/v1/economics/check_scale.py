"""Independent arithmetic check of each hypothetical annual resource bound."""
from pathlib import Path
import json
from math import gcd
if not __debug__:raise SystemExit('assertions required')
doc=json.loads((Path(__file__).parent/'scaling.json').read_bytes())
assert (doc['annual_ASI_reference'],doc['cumulative_AGI_reference'])==(128*10**18,15*10**15)
for case in doc['cases']:
    cash=50000;agi=[]
    adverse=case['case']=='ADVERSE'
    for y in case['years']:
        status=y['phase']
        z=['pre','AGI','ASI'].index(status)
        price=[380,340,270][z]-130*adverse
        unit=[280,220,180][z]
        fixed=12000*(cash>=12000)
        numerator=75 if adverse else 95
        assert y['limits']==dict(demand=[120,1200,12000][z],rights=[160,800,2000][z],
            physical=[240,720,1800][z],energy=16000//[30,20,10][z],review=160 if adverse else 900,
            settlement=900,liquidity=(cash-fixed)//unit)
        limit=min(y['limits'].values()) if fixed else 0
        # Search by target completions, then find minimum starts for each target.
        def attempts(k):return (100*k+numerator-1)//numerator
        best,minus=max((k*price-unit*attempts(k),-attempts(k)) for k in range(1+limit*numerator//100))
        assert -minus==y['attempts'] and y['accepted']==-minus*numerator//100
        assert y['complete_cost']==fixed-minus*unit<=cash and y['profit']==best-fixed
        assert y['security_service_in_cost']==-5*minus
        cash+=y['profit']
        assert cash==y['closing_cash']
        if status=='AGI':agi.append(y['profit'])
        if status=='ASI':
            q=y['annual_profit_to_ASI_reference'];assert q['numerator']==y['profit'] and q['denominator']==128*10**18
        else:assert y['annual_profit_to_ASI_reference'] is None
        # Bound the search below by continuous fractional completions.
        margin=numerator*price-100*unit
        required=None
        if margin>0:
            low=(100*(3_000_000_000+12000)+margin-1)//margin
            n=low
            while (n*numerator//100)*price-n*unit-12000<3_000_000_000:
                n+=1
                assert n-low<100
            required=n
        assert required==y['unconstrained_attempts_for_3B']
    q=case['window_profit_to_AGI_reference']
    if agi:assert q['numerator']==sum(agi) and q['denominator']==15*10**15
    else:assert q is None
print('PASS · five paths × eight years · volume, liquidity, profit, fee, units and minimum benchmark')
