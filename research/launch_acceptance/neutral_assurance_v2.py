"""Neutral synthetic pricing / scheduling / cash assurance sensitivity.

No blockchain import, signing, network, external data, or deployment.
The published fixed fee is a pricing axis, not an ordering mechanism.
Compare all schedulers on identical exogenous tapes, equal service cost,
capacity, owner budget, and fee policy. A random rank is a neutral
reference (not a claim about real envelope IDs).
All money is synthetic nominal units; bookkeeping uses halves exactly.
"""
from collections import defaultdict, deque
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
from math import ceil
from statistics import mean
import json, random, sys

SEED = 'neutral-tokenogenesis-20270102-v1'
REPS = 32
HORIZON = 60
CAPACITY = 3
ACCOUNTS = 6
PRINCIPALS = (1,1,4,4,10,10)
RATES = (0,2,3,5,8)
SCHEDULERS = ('neutral_rank','fifo','rotation')
WEIGHTS = {'uniform':(1,1,1,1,1,1),'unequal':(30,25,15,10,10,10)}
# Affordability values are invented, not empirical customer preferences.
WILLING = {'uniform_fee_budget':(7,7,7,7,7,7),'small_fee_budget':(1,1,3,3,6,6)}
# First-order model: no per-request processing time heterogeneity, no strategic behavior.
READINESS_COST = 4

@dataclass(frozen=True)
class Request:
    serial: int
    account: int
    arrival: int
    subslot: int
    rank: int

def tape(rep, rate, pattern):
    digest = sha256(f'{SEED}|{rep}|{rate}|{pattern}'.encode()).digest()
    rng = random.Random(int.from_bytes(digest,'big'))
    periods=[]; i=0
    for t in range(HORIZON):
        # 12 independent opportunities, each with rate/12 probability.
        # Expected requested arrivals per period = rate.
        requests=[]
        for _ in range(12):
            if rng.randrange(12) < rate:
                account=rng.choices(range(ACCOUNTS),weights=WEIGHTS[pattern],k=1)[0]
                requests.append(Request(i,account,t,rng.randrange(1000),rng.getrandbits(64)))
                i+=1
        periods.append(tuple(sorted(requests,key=lambda q:(q.subslot,q.serial))))
    return tuple(periods)

def nearest_rank(values, p):
    vals=sorted(values)
    return vals[max(0,ceil(p*len(vals))-1)] if vals else None

def simulate(periods, scheduler, fee, variable_cost, initial_liquid, share_halves, lag,
             willingness):
    # initial_liquid excludes earned claims and protected recovery funding.
    # Prior 40 nominal and protected reserve 40 nominal are NEVER debited.
    balance=2*initial_liquid
    operating_cost=fee_income=total_paid=0
    credit_due=defaultdict(int)
    queue=[deque() for _ in range(ACCOUNTS)]
    requested=[0]*ACCOUNTS; denied=[0]*ACCOUNTS; served=[0]*ACCOUNTS
    waits=[]; readiness=0; stopped=False; first_stop=None; pointer=0
    min_balance=balance
    for t, arrivals in enumerate(periods):
        balance+=credit_due.pop(t,0)
        for r in arrivals:
            requested[r.account]+=1
            if willingness[r.account] < fee:
                denied[r.account]+=1
            else:
                queue[r.account].append(r)
        if stopped:
            continue
        if balance < 2*READINESS_COST:
            stopped=True;first_stop=t
            continue
        readiness+=1
        balance-=2*READINESS_COST;operating_cost+=2*READINESS_COST
        for _ in range(min(CAPACITY,balance//(2*variable_cost))):
            candidates=[r for q in queue for r in q]
            if not candidates: break
            if scheduler=='fifo':
                r=min(candidates,key=lambda q:(q.arrival,q.subslot,q.serial))
            elif scheduler=='neutral_rank':
                r=min(candidates,key=lambda q:(q.rank,q.serial))
            else:
                for distance in range(ACCOUNTS):
                    account=(pointer+distance)%ACCOUNTS
                    if queue[account]:
                        r=queue[account][0];pointer=(account+1)%ACCOUNTS
                        break
            queue[r.account].remove(r)
            served[r.account]+=1;waits.append(t-r.arrival)
            balance-=2*variable_cost;operating_cost+=2*variable_cost
            total_paid+=2*fee
            # Fees only credited AFTER contemporaneous service (next slot for lag=0).
            receipt=fee*share_halves
            fee_income+=receipt
            credit_due[t+1+lag]+=receipt
            assert balance>=0
        min_balance=min(min_balance,balance)
    eligible=[a-b for a,b in zip(requested,denied)]
    rates=[s/e for s,e in zip(served,eligible) if e]
    pending=sum(credit_due.values())
    backlog_ages=[HORIZON-1-r.arrival for q in queue for r in q]
    # Exact cash identity. Forecast or uncollected fees are not operating cash.
    assert balance == 2*initial_liquid + fee_income - pending - operating_cost
    assert sum(len(q) for q in queue)==sum(eligible)-sum(served)
    assert all(s<=e for s,e in zip(served,eligible))
    return dict(requested=sum(requested),eligible=sum(eligible),served=sum(served),
                denied=sum(denied),backlog=sum(len(q) for q in queue),
                readiness=readiness,full=readiness==HORIZON,
                stopped_at=first_stop,mean_wait=mean(waits) if waits else None,
                p95_wait=nearest_rank(waits,.95),
                backlog_mean_age=mean(backlog_ages) if backlog_ages else None,
                backlog_p95_age=nearest_rank(backlog_ages,.95),
                backlog_max_age=max(backlog_ages) if backlog_ages else None,
                service_gap=max(rates)-min(rates) if rates else None,
                jain=(sum(rates)**2/(len(rates)*sum(x*x for x in rates)) if rates and any(rates) else None),
                min_rate=min(rates) if rates else None,
                rates=[s/e if e else None for s,e in zip(served,eligible)],
                groups_requested=[sum(requested[i:i+2]) for i in (0,2,4)],
                groups_denied=[sum(denied[i:i+2]) for i in (0,2,4)],
                groups_served=[sum(served[i:i+2]) for i in (0,2,4)],
                closing_available=balance/2,unavailable_collections=pending/2,
                realized_service_cost=operating_cost/2,fee_income_expected_receivable=fee_income/2,
                fee_income_collected=(fee_income-pending)/2,payer_fees=total_paid/2,
                minimum_available=min_balance/2)

def aggregate(rows):
    def avg(k):
        v=[r[k] for r in rows if r[k] is not None]
        return round(mean(v),5) if v else None
    def total(k):return sum(r[k] for r in rows)
    def combine(k):return [sum(r[k][i] for r in rows) for i in range(3)]
    requested=total('requested');eligible=total('eligible');served=total('served')
    return dict(runs=len(rows),requested=requested,eligible=eligible,served=served,denied=total('denied'),
                served_of_requested=round(served/requested,6) if requested else None,
                served_of_eligible=round(served/eligible,6) if eligible else None,
                full_service_paths=sum(r['full'] for r in rows),mean_ready_periods=avg('readiness'),
                mean_backlog=avg('backlog'),mean_wait_served=avg('mean_wait'),mean_path_p95_wait=avg('p95_wait'),
                mean_backlog_age=avg('backlog_mean_age'),mean_path_p95_backlog_age=avg('backlog_p95_age'),
                mean_path_max_backlog_age=avg('backlog_max_age'),
                mean_normalized_service_rate_gap=avg('service_gap'),mean_jain_on_rates=avg('jain'),
                mean_min_service_rate=avg('min_rate'),groups_requested=combine('groups_requested'),
                groups_denied=combine('groups_denied'),groups_served=combine('groups_served'),
                mean_closing_available=avg('closing_available'),mean_pending_collections=avg('unavailable_collections'),
                mean_service_cost=avg('realized_service_cost'),mean_collected_fee_income=avg('fee_income_collected'),
                mean_total_payer_fees=avg('payer_fees'))

def main():
    tapes={(r,d,p):tape(r,d,p) for r,d,p in product(range(REPS),RATES,WEIGHTS)}
    result={'scope':'Pure synthetic conditional arithmetic; no adoption, real money, network, demand inference, or actual security costs.',
            'seed':SEED,'reps':REPS,'horizon':HORIZON,'capacity':CAPACITY,
            'principals':PRINCIPALS,'patterns':WEIGHTS,'fee_budgets':WILLING,
            'readiness_cost':READINESS_COST,'protected_earned_claims':40,
            'protected_recovery_reserve':40,'fairness_initial_liquid':10000,
            'funded_initial_liquid':80,'cohorts':{}}
    # Fairness cohort isolates scheduling, because all paths can fund service.
    configs=[]
    for d,p,policy in product(RATES,WEIGHTS,SCHEDULERS):
        configs.append(('fairness',d,p,policy,3,2,10000,2,0,'uniform_fee_budget'))
    # Cash cohort varies neutral demand, tariff, unit cost, affordability and collections lag/share.
    for d,p,policy,fee,c,share,lag,w in product(RATES,WEIGHTS,SCHEDULERS,(1,3,4),(1,2,4),(1,2),(0,2),WILLING):
        configs.append(('cash',d,p,policy,fee,c,80,share,lag,w))
    for label,d,p,policy,fee,c,liquid,share,lag,w in configs:
        rows=[simulate(tapes[(r,d,p)],policy,fee,c,liquid,share,lag,WILLING[w]) for r in range(REPS)]
        result['cohorts']['|'.join(map(str,(label,d,p,policy,fee,c,liquid,share,lag,w)))]=aggregate(rows)
    result['configurations']=len(configs);result['runs']=len(configs)*REPS
    # Paired schedules are evaluated against identical demand and fixed tariff eligibility.
    for key,value in result['cohorts'].items():
        for policy in SCHEDULERS:
            other=result['cohorts'][key.replace('|'+key.split('|')[3]+'|','|'+policy+'|',1)]
            assert (value['requested'],value['eligible'],value['denied'])==(other['requested'],other['eligible'],other['denied'])
    print(json.dumps(result,indent=2,sort_keys=True))

if __name__=='__main__': main()
