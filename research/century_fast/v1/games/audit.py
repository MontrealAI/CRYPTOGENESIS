"""Deterministic finite games and an independent integer audit of policy.js.
Run with ordinary Python 3.11+ (assertions on) and Node 18+. No network.
"""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product, combinations
from math import comb, isclose
from pathlib import Path
import argparse, csv, io, json, subprocess

HERE = Path(__file__).resolve().parent
LIMIT = F(1, 10**6)
SHOCK = [F(0), F(1,10**10), F(1,10**6)]
S = 400  # one score unit contains 400 ticks
MODES = ('adaptive', 'fixed49', 'all')
TRAIN = [(100,1,0,2,0),(90,2,1,3,0),(75,3,2,3,0)]
HOLDOUT = list(product((40,65,85,95),(1,4,7),(0,1,3),(1,3,5),(0,1)))
DESIGNS = list(product((1,2,3),range(5),range(3,11),range(4)))

@lru_cache(maxsize=40000)
def tail(N, K, n, a):
    # Count exact unordered samples independently of JS ratio arithmetic.
    if a<=max(0,n+K-N): return F(1)
    if a>min(K,n): return F(0)
    # Count unordered subsets, retaining integer coefficients throughout.
    hits=term=comb(K,a)*comb(N-K,n-a)
    for i in range(a,min(n,K)):
        term,rem=divmod(term*(K-i)*(n-i),(i+1)*(N-K-n+i+1))
        assert rem==0
        hits+=term
    return F(hits, comb(N,n))

def probs(N, stress, n, bribes=0):
    q=n*2//3+1
    bad=max(1,N//10)
    total=min(N,bad+N//50+(N//20 if stress else 0))
    assert 2*q-n>=n-q+1
    intersection=tail(N,bad,n,2*q-n-bribes)
    blocking=tail(N,total,n,n-q+1-bribes)
    assert intersection<=blocking
    return intersection,blocking

def union(N,stress,n,bribes=0,attempts=1,draws=1200):
    return min(F(1),draws*(SHOCK[stress]+attempts*probs(N,stress,n,bribes)[1]))

def ref(N,s,mode):
    if N<4 or SHOCK[s]*1200>LIMIT: return (0,0,F(1),False)
    sizes=range(4,N+1) if mode=='adaptive' else [N if mode=='all' else min(49,N)]
    for n in sizes:
        risk=union(N,s,n)
        if mode!='adaptive' or risk<=LIMIT: return n,n*2//3+1,risk,risk<=LIMIT
    return (0,0,F(1),False)

def compare(cases):
    js="""const {centuryPolicy:f}=require('./policy.js');
const cases=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(cases.map(x=>f(...x))));"""
    raw=subprocess.run(['node','-e',js],cwd=HERE,input=json.dumps(cases),text=True,
                       check=True,capture_output=True).stdout
    decisions=json.loads(raw)
    assert len(decisions)==len(cases)
    for row, (N,s,mode) in zip(decisions,cases):
        n,q,risk,safe=ref(N,s,mode)
        assert (row['n'],row['q'],row['safe'])==(n,q,safe), (row,N,s,mode)
        assert row['draws']==1200 and row['eligible']==N and row['selection']==mode
        assert row['limit']==float(LIMIT) and isclose(row['risk'],float(risk),rel_tol=2e-12)
    return len(cases)

def committee():
    anchor=[200,500,1000,2000,10000,100000,10**6,10**7,10**9]
    ns=list(range(0,161))+anchor
    count=compare(list(product(ns,range(3),MODES)))
    # Verify q maximizes the smaller necessary exposure count.
    for n in range(4,513):
        level=lambda q:min(2*q-n,n-q+1)
        assert level(2*n//3+1)==max(level(q) for q in range(n//2+1,n+1))
    N=10**6
    selected=[]
    for owners in [4,20,49,100,200,1000,10000,N,10**9]:
        for s in range(2):
            n,q,r,_=ref(owners,s,'adaptive')
            overlap,_=probs(owners,s,n)
            selected.append([owners,s,n,q,float(r),float(1200*overlap),float(ref(owners,s,'fixed49')[2])])
    sensitivity=[]
    nominal=ref(N,0,'adaptive')[0]
    for s,b,h,f in ((0,0,1,1200),(0,0,1,36525),(0,0,100,1200),(0,1,1,1200),
                    (0,3,1,1200),(0,8,1,1200),(1,0,1,1200),(2,0,1,1200)):
        cost=lambda n:union(N,s,n,b,h,f)
        new=None if SHOCK[s]*f>LIMIT else next(n for n in range(4,N+1) if cost(n)<=LIMIT)
        sensitivity.append([s,b,h,f,float(cost(nominal)),new, float(cost(new)) if new else None])
    frontier=[]
    lowest=None
    for n in range(4,257):
        r=union(N,0,n)
        if lowest is None or r<lowest:
            frontier.append([n,2*n//3+1,float(r)])
            lowest=r
    grid_best=next(n for n in (4,8,16,32,64,128,256) if union(N,0,n)<=LIMIT)
    assert nominal<=grid_best and any(t[0]==nominal for t in frontier)
    # Naked non-uniform control. One actor registers 12% of identities vs one seat per group.
    k=(nominal+2)//3
    split=tail(N,120000,nominal,k)
    assert tail(N,1,nominal,k)==0
    # A single unobserved controlling actor owns a third of a selected roster.
    # Bribe value and costs conditional on observed roster, with no slash assumed.
    bribes=[]
    for label,loads in [('distinct',[1]*nominal),('cohosted',[16,12,9,8]+[1]*(nominal-45))]:
        assert sum(loads)==nominal
        # Exact knapsack: common price 1 per controller, reach k seats.
        best=next(i for i in range(len(loads)+1) if sum(sorted(loads,reverse=True)[:i])>=k)
        bribes.append([label,k,best,max(0,8-best)])
    return dict(independent_js_cases=count,maximin_thresholds=509,selected=selected,
      selected_columns='owners stress n q century_bound safety_component_without_shock fixed49_bound',
      sensitivity=sensitivity,sensitivity_columns='stress extra_corruptions seed_choices draws bound_at_115 minimum_n resized_bound',
      frontier_to_256=frontier,frontier_columns='n q bound',least_power_of_two=grid_best,
      one_actor_120k_identities_single_draw=float(split),bribe_columns='control blocking_seats minimum_cost net_gain_at_8',
      bribery=bribes)

def terms(z):
    r,x,m,f=z
    # r primary reviews, x quarter-probability of an 8-unit recheck, two paid
    # readiness services, 2 for capital and 1 for escrow. No future revenue.
    return 40+4*r+2*x+2*m+3+f

def voluntary(z):
    cost=terms(z)
    return tuple(bid for bid,budget,competitor in [('H',70,72),('A',64,66),('E',81,82)]
                 if budget>=cost and competitor>cost)

def coalition(z,env):
    # Enumerate every nonempty active deviator subset of size <= k.
    # Quasilinear transferability within the coalition. Lawful past claims excluded.
    r,x,m,f=z
    d,b,v,k,delta=env
    actors=['I','R']+['V'+str(j+1) for j in range(r)]+['D','W','A']
    best=-10**9
    witness=None
    tested=positive=0
    for size in range(1,min(k,len(actors))+1):
        for team in combinations(actors,size):
            tested+=1
            i='I' in team; resource='R' in team
            reviewers=sum(a.startswith('V') for a in team)
            forgone=26*i+14*resource+4*reviewers
            savings=10*i+4*resource+2*reviewers
            detection=S if (i or resource) and reviewers<r else d*x
            gain=S*savings-detection*forgone
            if 'D' in team: gain+=S*(2+b)-4*d*(m+delta)
            if 'W' in team: gain+=S*(1+b-1)-4*d*(m+delta)
            if 'A' in team: gain+=S*(v-f)
            if gain>0: positive+=1
            if gain>best: best,witness=gain,'+'.join(team)
    return best,witness,tested,positive

@lru_cache(maxsize=None)
def quality(r,x,d,k):
    # Independent maximization by count of corrupted evaluators and provider type.
    audit=d*x
    values=[]
    for staff in range(min(r,k)+1):
        for size,pay,work in [(0,0,0),(1,26,10),(1,14,4),(2,40,14)]:
            if not 0<staff+size<=k: continue
            verified=400 if size and staff<r else audit
            old=(pay-work+2*staff)*400
            new=(pay+4*staff)*(400-verified)
            values.append((staff+size,new-old))
    return values

def optimize_deviation(z,env):
    # Exact alternative: sum top unconstrained returns subject to the residual
    # coalition budget after accounting for linked worker/reviewer decisions.
    r,x,m,f=z
    d,b,v,k,delta=env
    duty=4*d*(m+delta)
    gains=sorted([400*(b+2)-duty,400*b-duty,400*(v-f)],reverse=True)
    best=gains[0]
    for count,gain in [(0,0)]+quality(r,x,d,k):
        a=gain+sum(max(0,x) for x in gains[:k-count])
        if count or a>0: best=max(best,a)
    return best

def contracts():
    checks=positive=0
    trial=[]
    for z in DESIGNS:
        results=[]
        for env in TRAIN:
            val,witness,tried,profitable=coalition(z,env)
            assert val==optimize_deviation(z,env)
            results.append((val,witness))
            checks+=tried; positive+=profitable
        gain,team=max(results)
        trial.append([*z,terms(z),len(voluntary(z)),gain,team])
    admitted=[row for row in trial if row[5] and row[6]<=0]
    strict=[row for row in admitted if row[6]<0]
    rank=lambda row:(row[4],row[6],row[:4])
    decision=min(admitted,key=rank)
    selected=tuple(decision[:4])
    frontier=[]
    for z in trial:
        if not any(t[4]<=z[4] and t[6]<=z[6] and (t[4]<z[4] or t[6]<z[6]) for t in trial):
            frontier.append(z)
    held=[]
    for env in HOLDOUT:
        gain,witness,tried,profits=coalition(selected,env)
        assert gain==optimize_deviation(selected,env)
        alt=min((terms(z) for z in DESIGNS if voluntary(z) and optimize_deviation(z,env)<=0),default=None)
        held.append([*env,gain,witness,alt])
    feasible=[r for r in held if r[7] is not None]
    feasible_here=[r for r in held if r[5]<=0]
    regrets=[terms(selected)-r[7] for r in feasible_here]
    assert min(regrets)>=0
    aggregate=dict(policy=selected,quote=terms(selected),buyers=voluntary(selected),designed=len(trial),
       robust=len(admitted),strict=len(strict),cheapest_strict=min(strict,key=rank),
       train_coalitions=checks,train_positive=positive,frontier=frontier,heldout=len(held),
       feasible_elsewhere=len(feasible),feasible_selected=len(feasible_here),
       positive_regret_cases=sum(r>0 for r in regrets), max_price_regret=max(regrets),
       heldout_worst=max(held,key=lambda row:row[5]),
       worst_positive_deviation_ticks=max(r[5] for r in held),ticks_per_unit=S)
    return aggregate,trial,held

def encode(header,rows):
    s=io.StringIO()
    w=csv.writer(s,lineterminator='\n')
    w.writerow(header.split())
    w.writerows(rows)
    return s.getvalue()

def side_games():
    """Limited counterexamples. These payoffs confer no rights or authority."""
    # A coalition sends a circular transfer of face 10 up to four times,
    # or presents fresh aliases to reclaim an already exhausted entitlement.
    # Subsidy 4, fee 2. Realized external value is zero for the full cycle.
    claims = {}
    for rule in ('per_identity','per_receipt','verified_external'):
        for kind in ('same_receipt','new_circular'):
            options=[]
            for n in range(5):
                repeats=(kind=='same_receipt' and rule=='per_receipt')
                payable=n if not repeats and rule!='verified_external' else 0
                options.append([payable*4-2*n,n])
            claims[rule+'_'+kind]=max(options,key=lambda x:(x[0],-x[1]))
    assert claims['per_receipt_new_circular']==[8,4]
    assert claims['verified_external_new_circular']==[0,0]
    # A discretionary sponsor can withhold its final release after sunk work.
    # The buyer accepts a demand only when strictly better off than withdrawal.
    sponsor={}
    for ring_fenced in (False,True):
        quotes=[]
        for add in range(16):
            if ring_fenced and add: continue
            proceed=add<12
            # Buyer sunk preparation=6, residual gross benefit=12, escrow cost=1.
            quotes.append([add if proceed else 0,-6+int(proceed)*(12-add)-int(ring_fenced),add])
        result=max(quotes,key=lambda z:(z[0],z[1],-z[2]))
        sponsor['funded' if ring_fenced else 'revocable']={
          'best_extra_receipt':result[0],'buyer_net_if_started':result[1],
          'buyer_starts':result[1]>0}
    assert sponsor['revocable']['best_extra_receipt']==11 and not sponsor['revocable']['buyer_starts']
    # Compare a blanket discretionary approval to autonomous routine service.
    # A Founder or Governor gate costs its holder 1 in time and the work 2 in delay.
    # The underlying required decisions are identical and outside the comparison.
    friction=[]
    for founder,governor,piece in product((0,1),(0,1),(0,2)):
        n=founder+governor
        friction.append([founder,governor,piece,n*(piece-1),10-3*n])
    assert max(row[3] for row in friction if row[2]==2)==2
    assert max(row[3] for row in friction if row[2]==0)==0
    return dict(claims=claims,claim_fields='maximum_net_gain number_of_cycles',
       sponsor=sponsor,routine=friction,
       routine_columns='founder_gate governor_gate per_action_reward private_joint_gain social_net')

def run():
    c,trial,held=contracts()
    scores=dict(committee=committee(),contracts=c,side_games=side_games())
    return {'scores.json':json.dumps(scores,sort_keys=True,indent=2)+'\n',
            'design.csv':encode('reviewers recheck_quarters duty_pay fee quote willing_buyers worst_gain_ticks witness',trial),
            'holdout.csv':encode('evidence_pct side_benefit diversion_gain coalition_size continuation_credit selected_gain_ticks witness least_feasible_quote',held)}

if __name__=='__main__':
    if not __debug__: raise RuntimeError('assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--emit',type=Path,help='Write reproductions to a new empty directory')
    opts=parser.parse_args()
    if opts.emit: opts.emit.mkdir(parents=True,exist_ok=False)
    for name,data in run().items():
        if opts.emit: (opts.emit/name).write_bytes(data.encode())
        else: assert (HERE/name).read_bytes()==data.encode(), name
    print('Reproductions written.' if opts.emit else 'PASS | exact committee cross-checks and finite games reproduced.')
