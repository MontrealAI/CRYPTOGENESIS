"""Source-bound bounded economics, no real prices, authorization or security claims.

Robust minimum worst-case funded retainer+bonus for a declared rectangular
signal uncertainty set and bounded joint-shirking transfer. No assumed
infinite reserve, issuance, hidden future receipts or compulsory subsidy.
"""
import argparse, json, hashlib
from pathlib import Path
from itertools import product
from dataclasses import replace
from collections import Counter
from qualification.tokenogenesis.model import Case, FAMILIES, SEATS, Signal, assess, fee_credits, max_gain
from cryptogenesis.sov_constitution import _interval
from cryptogenesis.ledger import LedgerError
SCALE=100
def ceil(a,b):return -(-a//b)
def seat_opt(cost,outside,honest,shirk,margin):
    if honest<=shirk:return None
    b=ceil(SCALE*cost+margin,honest-shirk)
    r=max(0,ceil(SCALE*(cost+outside)-honest*b,SCALE))
    return r,b
def optimizer(costs,outside,honest,shirk,joint):
    """Pairwise coalition lower bound implies all larger coalitions under a
    single declared maximum extra collusive gain for any two-or-more shirkers.
    Exact minimum worst-case principal; not the general coalition game."""
    if honest<=shirk:return None
    n=len(costs);assert n>=2 and len(outside)==n
    threshold=SCALE*joint+1
    def candidate(margins):
        offers=tuple(seat_opt(c,o,honest,shirk,d) for c,o,d in zip(costs,outside,margins,strict=True))
        return sum(r+b for r,b in offers),offers
    best=candidate([max(1,ceil(threshold,2))]*n)
    for low in range(1,(threshold//2)+1):
        high=max(1,threshold-low)
        for i in range(n):
            margins=[high]*n;margins[i]=low
            x=candidate(margins)
            if x<best:best=x
    return best[1]
def utilities(costs,outside,honest,shirk,offers):
    return [dict(serve=SCALE*(r-c)+honest*b,shirk=SCALE*r+shirk*b,exit=SCALE*o)
            for c,o,(r,b) in zip(costs,outside,offers,strict=True)]
def robust_feasible(costs,outside,honest,shirk,joint,offers):
    u=utilities(costs,outside,honest,shirk,offers)
    margins=sorted(r['serve']-r['shirk'] for r in u)
    return all(r['serve']>=r['exit'] for r in u) and margins[0]>=1 and margins[0]+margins[1]>=SCALE*joint+1
def brute_small():
    # Independent exhaustive offers, two operators with tiny nonnegative integer costs.
    # Enumerate bounded values only where the analytic result fits the bound.
    checks=0
    for c0,c1,o0,o1,h,s,g in product(range(3),range(3),range(2),range(2),(50,100),(0,25),(0,1)):
        if h<=s:continue
        costs=(c0,c1);outs=(o0,o1);want=optimizer(costs,outs,h,s,g)
        bound=sum(r+b for r,b in want)
        # Exhaust all four integer payments within tight total budget; compare minimum, not merely validity.
        best=None
        for r0 in range(bound+1):
         for b0 in range(bound-r0+1):
          for r1 in range(bound-r0-b0+1):
           for b1 in range(bound-r0-b0-r1+1):
            p=((r0,b0),(r1,b1));vv=sum(r+b for r,b in p)
            u=utilities(costs,outs,h,s,p)
            if not all(x['serve']>x['shirk'] and x['serve']>=x['exit'] for x in u):continue
            if sum(x['serve']-x['shirk'] for x in u)<=SCALE*g:continue
            best=vv if best is None else min(best,vv)
        assert best==bound,(costs,outs,h,s,g,best,bound)
        checks+=1
    return checks
def assess_plan(case,kind,offers,rail,*,signal,overhead):
    if offers is None:return dict(kind=kind,status='ABSTAIN',why=['uninformative_checker'])
    u=utilities(case.costs,case.outside,signal.honest,signal.shirking,offers)
    individual,coalition,choices=max_gain(case,u)
    expense=sum(r+b for r,b in offers)+overhead+rail
    expected=sum(SCALE*r+signal.honest*b for r,b in offers)+SCALE*(overhead+rail)
    social=case.useful_value-sum(case.costs)-sum(case.outside)-overhead-rail
    why=[]
    if len({case.payer,case.checker,case.reviewer,*case.controllers})!=len(SEATS)+3:why.append('affiliation')
    if expense>case.budget:why.append('unfunded_worst_case')
    if any(x['serve']<=x['shirk'] or x['serve']<x['exit'] for x in u):why.append('incentive_or_outside_option')
    if coalition>0:why.append('profitable_bounded_deviation')
    if social<=0 or expected>SCALE*case.useful_value:why.append('complete_cost_value')
    return dict(kind=kind,status='PASS' if not why else 'FAIL',why=why,offers=[dict(seat=n,retainer=r,bonus=b) for n,(r,b) in zip(SEATS,offers,strict=True)],worst_case_expense=expense,expected_expense_hundredths=expected,surplus=social,individual_gain_hundredths=individual,coalition_gain_hundredths=coalition,strongest=list(choices),profiles=81)
def scenario(case,uncertainty,rail):
    low=max(0,case.quoted.honest-uncertainty);high=min(100,case.quoted.shirking+uncertainty)
    # Four ordinary fully settled Jobs have 5 actions each. Worker signs submit
    # and settle (6 atoms at 3/action), sponsor two and reviewer one.
    # Conservatively charge worker fees to honest service cost even if a
    # shirker incurs none; then charge remaining rail overhead exactly once.
    assert rail in (0,60)
    worker_rail=rail//len(SEATS)*2//5
    effective=replace(case,costs=tuple(c+worker_rail for c in case.costs))
    remaining_rail=rail-worker_rail*len(SEATS)
    plans=[]
    for kind,h,s,overhead in [('robust-proof',low,high,case.proof_cost+len(SEATS)*case.review_cost),('robust-conventional',100,0,case.conventional_cost+len(SEATS)*case.review_cost)]:
        o=optimizer(effective.costs,effective.outside,h,s,case.joint_shirking_gain)
        a=assess_plan(effective,kind,o,remaining_rail,signal=Signal(h,s),overhead=overhead)
        # Actual test/stress signal is never used to price or choose.
        b=assess_plan(effective,kind,o,remaining_rail,signal=case.tested if kind=='robust-proof' else Signal(100,0),overhead=overhead)
        plans.append(dict(assumed=a,confirmation=b,signal=dict(honest=h,shirking=s)))
    feasible=[i for i,x in enumerate(plans) if x['assumed']['status']=='PASS']
    selected=min(feasible,key=lambda i:(plans[i]['assumed']['worst_case_expense'],plans[i]['assumed']['kind'])) if feasible else None
    prior=[assess(case,f,stress=True,fees=fee_credits(case)) for f in FAMILIES]
    return dict(case=case.name,uncertainty=uncertainty,complete_rail=rail,worker_rail_per_seat=worker_rail,other_rail=remaining_rail,legacy=[dict(name=x['family'],status=x['status']) for x in prior],alternatives=plans,selected=None if selected is None else plans[selected]['confirmation'],abstain=selected is None)
def budget_bound():
    # Exercise exact canonical predicate, not a simulated quote for live SOV.
    checks=[]
    for n,fees,share,cost in product((4,20,81),(0,1,100,10_000),(1000,5000,10000),(0,1,10,100)):
        ids={f'v{i}' for i in range(n)}
        row={'interval':'test','gross_fee_floor_atoms':str(fees),'operators':{i:{'routine_cost_atoms':str(cost),'recovery_cost_atoms':'0','reserve_cap_atoms':'0'} for i in ids}}
        want=cost<=fees*share//(10000*n)
        try:_interval(row,ids,share,fee_only=True);actual=True
        except LedgerError:actual=False
        assert actual==want
        checks.append(dict(n=n,fee_floor=fees,share_bps=share,cost=cost,fee_only_covered=actual))
    return checks
def runway():
    # A posted finite reserve budget may bridge a shortfall if lawfully
    # authorized. Only realized receipts count. No price conversion.
    results=[]
    for name,received in [('zero-demand',[0]*8),('recovery',[0,0,15,45,60,90,90,90]),('shock',[80,80,0,0,0,5,60,90])]:
      reserve=120;cash=0;rows=[]
      for t,fees in enumerate(received):
       cash+=fees
       cost=40 # declared hypothetical complete service expenditure
       gap=max(0,cost-cash);draw=min(reserve,gap)
       if cash+draw<cost:
        rows.append(dict(t=t,received=fees,reserve=reserve,cash=cash,decision='HOLD_NEW_UNFUNDED_SERVICE'))
        continue
       reserve-=draw;cash+=draw-cost
       rows.append(dict(t=t,received=fees,reserve=reserve,cash=cash,draw=draw,decision='FUNDED_INTERVAL'))
      results.append(dict(name=name,initial_reserve=120,intervals=rows,terminal_reserve=reserve,terminal_cash=cash))
    return results
def main(output):
    q=Path(__file__).parent/'qualification/tokenogenesis'
    splits=[]
    for name in ('calibration.json','confirmation.json'):
        raw=(q/name).read_bytes();cases=[Case.read(row) for row in json.loads(raw)]
        rows=[scenario(c,u,rail) for c,u,rail in product(cases,(0,5,10,20),(0,60))]
        summary=[]
        for u,rail in product((0,5,10,20),(0,60)):
            subset=[x for x in rows if x['uncertainty']==u and x['complete_rail']==rail]
            summary.append(dict(uncertainty=u,rail=rail,passed=sum(x['selected'] is not None and x['selected']['status']=='PASS' for x in subset),failed=sum(x['selected'] is not None and x['selected']['status']=='FAIL' for x in subset),abstained=sum(x['abstain'] for x in subset)))
        splits.append(dict(name=name,sha256=hashlib.sha256(raw).hexdigest(),summary=summary,scenarios=rows))
    result=dict(scope='finite synthetic comparative economic cases; no observed price/cost or external revenue, no operational activation',exact_exhaustive_minimality_checks=brute_small(),native_budget_checks=budget_bound(),runway=runway(),splits=splits)
    assert all(robust_feasible((1,2),(0,1),h,s,g,optimizer((1,2),(0,1),h,s,g)) for h,s,g in product((75,100),(0,25),(0,1,2)))
    Path(output).write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print('CHECKS',result['exact_exhaustive_minimality_checks'],len(result['native_budget_checks']))
    for split in splits:print(split['name'],split['summary'])
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('output',type=Path);main(p.parse_args().output)
