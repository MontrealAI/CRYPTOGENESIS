"""Counterexamples and isolated incentive tests, in MU except as noted."""
from itertools import combinations,product
from pathlib import Path
import gzip,json,sys
root=Path(__file__).resolve().parent

def tender(rule):
    # One optional independent review assignment with three sellers.
    # Ties by index. Outside option included in seller cost.
    def outcome(cost,bids):
        ranks=sorted(range(3),key=lambda i:(bids[i],i))
        i,j=ranks[:2]
        u=[0,0,0]
        if bids[i]>12:return u
        paid=min(12,bids[i if rule=='own' else j])
        u[i]=paid-cost[i]
        return u
    stats={}
    for n in (1,2):
        profitable=tests=changes=gain=0;example=None
        for costs in product((2,5,8,11),repeat=3):
            honest=outcome(costs,costs)
            assert min(honest)>=0
            for team in combinations(range(3),n):
                tests+=1;best=0
                for bids in product((2,5,8,11,12,13),repeat=n):
                    x=list(costs)
                    for i,z in zip(team,bids):x[i]=z
                    proposed=outcome(costs,x)
                    delta=sum(proposed[i]-honest[i] for i in team)
                    if delta>gain:
                        gain=delta;example=dict(costs=costs,coalition=team,bids=x,truth=honest,new=proposed)
                    best=max(best,delta);changes+=1
                profitable+=best>0
        stats[n]=dict(profitable=profitable,test_cases=tests,profiles=changes,best_gain=gain,witness=example)
    return stats

def stress():
    examples={}
    with gzip.open(root/'paths.ndjson.gz') as fh:
        for line in fh:
            for m in json.loads(line)['rounds']:
                if m['audit']!=90:continue
                for q in m['quotes']:
                    for i,v in zip(q['ids'],q['pay']):
                        p=m['pool'][i]
                        for name,d,extra in [('capture',30,0),('hidden_cost',90,60),('unpriced_fee',90,45)]:
                            gain=100*(p['cost']+p['outside']+6+extra)-v*d
                            if gain>examples.get(name,{'gain_hundredths':0})['gain_hundredths']:
                                examples[name]=dict(gain_hundredths=gain,worker=p,wage=v,
                                    actual_detection_percent=d,extra_avoidable_cost=extra)
    return examples

def diversion():
    # Alleged zero-effort gains before real effort and legal costs, fixed conditions.
    order=500;fee=60;subsidy=100
    def withheld(funded,independent_release):
        return order-(order if funded and independent_release else 0)
    def duplicate(known,proposed,controller_proven):
        return sum(subsidy-fee for c in proposed if (c if controller_proven else c+'-alias') not in known)
    return dict(hold_up_unsecured=withheld(False,True),hold_up_locked=withheld(True,True),
        hold_up_sole_buyer=withheld(True,False),delay_cost_1_round=2*1,circular_round_trip=(order-fee)+(-order-fee),
        duplicate_claim_with_per_use_key=duplicate({'use'},['use'],True),
        sybil_duplicate_if_controller_hidden_and_subsidy_100=duplicate({'use'},['use'],False))

def funded_choice():
    # Reconsider the full spot market at identical cash and single-order capacity.
    counts=dict(considered=0,first_only=0,first_affordable=0,minimum=0,
                minimum_spend=0,first_affordable_spend=0,minimum_resource=0,first_affordable_resource=0)
    example=None
    with gzip.open(root/'sensitivity.ndjson.gz') as stream:
        for line in stream:
            row=json.loads(line)
            if row['shift']!=200:continue
            for m in row['rounds']:
                if not m['quotes'] or not m['reviews']:continue
                ordered=sorted(m['quotes'],key=lambda q:(q['floor'],q['gross'],q['ids']))
                for j in m['jobs']:
                    if not j['rights'] or not j['funded']:continue
                    c=6+8+12+6+3+37+j['load']+4+6+2*j['lag']+18+36
                    for cash in [490,510,530,550,570,590,610]:
                        counts['considered']+=1
                        valid=[q for q in ordered if q['gross']+c+18<=cash and q['gross']+c<min(j['price'],j['value']-24)]
                        if not valid:continue
                        first=valid[0];best=min(valid,key=lambda q:(q['gross'],q['resource'],q['ids']))
                        counts['first_only']+=first==ordered[0]
                        for k,w in [('first_affordable',first),('minimum',best)]:
                            counts[k]+=1
                            counts[k+'_spend']+=w['gross']+c
                            counts[k+'_resource']+=w['resource']
                        if not example and first!=ordered[0]:
                            example=dict(seed=row['seed'],t=m['t'],inquiry=j['id'],cash=cash,
                                cost_ex_wages=c,held_for_retry=18,first=ordered[0],fallback=first)
    assert counts['minimum']==counts['first_affordable'] and counts['minimum_spend']<=counts['first_affordable_spend']
    return dict(grid=counts,witness=example)

def main():
    # Flat fee is paid only for a documented review, irrespective of verdict.
    # Dishonest omission loses that fee when detected, no fine.
    review=[dict(audit_pct=a,side_payment=b,honest=400,
                 omission_gain_hundredths=18*(100-a)+100*b-400) for a,b in product([90,30],[0,6])]
    docs=dict(review=review,pay_bid=tender('own'),critical=tender('critical'),
              mispriced_order=stress(),
              challenge=[dict(audit_pct=a,truthful_gain=8*a-500,
                       false_gain=8*(100-a)-500) for a in [90,30]],
              diversion=diversion(),cash_grid=funded_choice())
    assert docs['critical'][1]['profitable']==0<docs['critical'][2]['profitable']
    assert len(docs['mispriced_order'])==3
    raw=json.dumps(docs,sort_keys=True,indent=2)+'\n'
    if '--write' in sys.argv:(root/'deviations.json').write_text(raw)
    else:assert (root/'deviations.json').read_text()==raw
    print(raw)
if __name__=='__main__':main()
