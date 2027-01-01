"""One bounded service line. Scenario assumptions alone, no ledger or exchange rate."""
from fractions import Fraction as F
from pathlib import Path
import sys,json
if not __debug__:raise SystemExit('assertions required')
base=Path(__file__).resolve().parent
AGI=15_000_000_000_000_000
WORLD=128_000_000_000_000
ASI=WORLD*1_000_000
GOAL=3_000_000_000
URLS=['https://ai-2027.com/','https://situational-awareness.ai/from-gpt-4-to-agi/',
      'https://github.com/MontrealAI/CRYPTOGENESIS/blob/ad3d11c4138182a0e8a56f9d31ce876d1a53f449/research/tokenogenesis_omega/frontier.md']
CASES=[('FAST',2027,2029),('DELAY',2030,2034),('SLOW',2033,2045),('ADVERSE',2027,2029),('STALL',None,None)]
PARAMS=dict(initial_free_usd=50_000,fixed_annual_usd=12_000,
   acquisition_onboarding=25,review=35,energy=5,network_service=5,human_support=20,
   retries_refunds=15,maintenance=10,capital=10,development_inference_compute=[155,95,55],
   posted_price=[380,340,270],reachable=[120,1200,12000],physical=[240,720,1800],
   authorized_uses=[160,800,2000],kwh_attempt=[30,20,10],annual_kwh=16000,
   reviews_year=900,annual_settlement_operations=5400,operations_attempt=6,accepted_percent=95,
   adverse_price_drop=130,adverse_review_limit=160,adverse_success_percent=75)
def ratio(a,b):
    z=F(a,b)
    return dict(numerator=a,denominator=b,approx=f'{float(z):.7e}')
def model(name,agi,asi):
    p=PARAMS;free=p['initial_free_usd'];rows=[];adverse=name=='ADVERSE'
    for y in range(2027,2035):
        i=2 if asi and y>=asi else 1 if agi and y>=agi else 0
        price=p['posted_price'][i]-(p['adverse_price_drop'] if adverse else 0)
        unit=p['development_inference_compute'][i]+sum(p[k] for k in
            ['acquisition_onboarding','review','energy','network_service','human_support','retries_refunds','maintenance','capital'])
        fixed=p['fixed_annual_usd'] if free>=p['fixed_annual_usd'] else 0
        cash=free-fixed
        success=p['adverse_success_percent' if adverse else 'accepted_percent']
        lim=dict(demand=p['reachable'][i],rights=p['authorized_uses'][i],physical=p['physical'][i],
            energy=p['annual_kwh']//p['kwh_attempt'][i],review=p['adverse_review_limit' if adverse else 'reviews_year'],
            settlement=p['annual_settlement_operations']//p['operations_attempt'],liquidity=cash//unit)
        # Single batch. Collect after all outlays, a conservative one-year cash cycle.
        def contribution(n):return (n*success//100)*price-unit*n
        attempts=max(range(1+min(lim.values())),key=contribution) if fixed else 0
        accepted=attempts*success//100
        fees=attempts*p['network_service'];spend=fixed+unit*attempts
        sales=accepted*price;profit=sales-spend
        assert spend<=free and profit==contribution(attempts)-fixed
        free+=profit
        # Minimal unconstrained starts for the benchmark, integer success blocks of 100.
        step=success*price-100*unit
        minimum=None
        if step>0:
            candidates=[]
            for r in range(100):
                h=max(0,-(-(GOAL+p['fixed_annual_usd']-contribution(r))//step))
                candidates.append(h*100+r)
            minimum=min(candidates)
            assert contribution(minimum)-p['fixed_annual_usd']>=GOAL
            assert all(contribution(n)-p['fixed_annual_usd']<GOAL for n in range(max(0,minimum-100),minimum))
        rows.append(dict(year=y,phase=['pre','AGI','ASI'][i],price=price,unit_cost=unit,limits=lim,
            cap=[k for k,v in lim.items() if v==min(lim.values())],attempts=attempts,accepted=accepted,
            returned=(attempts-accepted)*price,sales_collected=sales,security_service_in_cost=fees,
            complete_cost=spend,profit=profit,closing_cash=free,kwh=attempts*p['kwh_attempt'][i],
            operations=attempts*p['operations_attempt'],unconstrained_attempts_for_3B=minimum,
            annual_profit_to_ASI_reference=ratio(profit,ASI) if i==2 else None))
    net=sum(r['profit'] for r in rows if r['phase']=='AGI')
    assert free==p['initial_free_usd']+sum(r['profit'] for r in rows)
    return dict(case=name,AGI=agi,ASI=asi,years=rows,
        window_profit_to_AGI_reference=ratio(net,AGI) if any(r['phase']=='AGI' for r in rows) else None)
def main():
    cases=[model(*c) for c in CASES]
    doc=dict(scope='Conditional USD, 2027–2034. Single hypothetical enterprise evidence service. No calibration to MU, native receipts or clients.',
        sources=URLS,parameters=PARAMS,annual_earth_reference=WORLD,annual_ASI_reference=ASI,
        cumulative_AGI_reference=AGI,trailing_year_profit_benchmark=GOAL,cases=cases)
    raw=json.dumps(doc,indent=2,sort_keys=True)+'\n'
    if '--write' in sys.argv:(base/'scaling.json').write_text(raw)
    else:assert raw==(base/'scaling.json').read_text()
    for c in cases:
        last=c['years'][-1]
        print(c['case'],c['window_profit_to_AGI_reference'],last['profit'],last['cap'],last['annual_profit_to_ASI_reference'],last['unconstrained_attempts_for_3B'])
if __name__=='__main__':main()
