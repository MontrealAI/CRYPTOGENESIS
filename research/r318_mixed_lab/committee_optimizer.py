"""SOVEREIGN Ω conditional committee design research, NOT admission or authority.

Exact finite-population random sampling; fault-domain independence, unpredictability
and credible economics are hypotheses, never inferred from node count.  The
probabilities are exposure to sufficient adversarial/unavailable seats, not
predicted attacks or guaranteed failure.  No protocol parameters are modified.
"""
import json, math, hashlib
from pathlib import Path
from fractions import Fraction
from math import comb
from scipy.stats import hypergeom
import numpy as np

ROOT=Path(__file__).resolve().parent
NATIVE=ROOT.parent/'runtime'/'cryptogenesis'
P=1_000_000
YEAR_DAYS=365.25
BASE_DRAW=365250 # illustrative 1000-year daily certified election schedule
MEASURED_SIG=20397 # measured actual paired native signature bytes
SAMPLE_CERT=81724 # same measured three-signer native cert in previous scale study
WIRE=2*1024*1024
NATIVE_ROSTER=13 # installed native managed dynamic roster source, not a proposed population cap
RANK_PROOF_LIMIT=128 # existing rank proof research component only

def q_native(n):return 2*n//3+1
def limits(n,q):
    assert n//2<q<=n
    return 2*q-n,n-q+1
def tail(N,K,n,k):
    if k<=0:return 1.
    if k>min(K,n):return 0.
    return float(hypergeom.sf(k-1,N,K,n))
def repeat(p,g=1,draws=1):
    return min(1.,g*draws*p)
def independent_repeat(p,g=1,draws=1):
    return 1. if p>=1 else -math.expm1((g*draws)*math.log1p(-p))

def evaluate(N,n,q,malicious,unavailable,bribes=0,grind=1,draws=1):
    s,l=limits(n,q);K=int(round(N*malicious))
    # Disjoint unavailable share among nonadversarial members, measured or scenario.
    U=int(round((N-K)*unavailable));L=min(N,K+U)
    ps=tail(N,K,n,s-bribes);pl=tail(N,L,n,l-bribes)
    return dict(n=n,q=q,safety_overlap=s,liveness_block=l,malicious=malicious,
      unavailable_honest_fraction=unavailable,additional_adaptive_corruptions=bribes,
      grinding_opportunities=grind,draws=draws,p_safety_exposure=ps,p_liveness_exposure=pl,
      horizon_union_bound=min(1.,grind*draws*(ps+pl)),
      horizon_safety_union_bound=repeat(ps,grind,draws),horizon_liveness_union_bound=repeat(pl,grind,draws),
      raw_native_signature_bytes=q*MEASURED_SIG,estimated_native_certificate_bytes=math.ceil(q*SAMPLE_CERT/3),
      installed_roster_admissible=n<=NATIVE_ROSTER,current_rank_proof_limit_compatible=n<=RANK_PROOF_LIMIT,
      certificate_alone_below_wire_estimate=math.ceil(q*SAMPLE_CERT/3)<WIRE)

def smallest(N,malicious,unavailable,bribes,grind,draws,tol,*,search_cap=20000):
    # Search every integer n, not a rounded power of two; no monotonicity assumption.
    # Cap is a finite model-analysis scope, not a network or proposed protocol cap.
    K=int(round(N*malicious));L=min(N,K+int(round((N-K)*unavailable)))
    start=4;upper=min(N,search_cap)
    while start<=upper:
        ns=np.arange(start,min(start+511,upper)+1,dtype=np.int64);qs=2*ns//3+1
        ks=2*qs-ns-bribes;kl=ns-qs+1-bribes
        ps=hypergeom.sf(ks-1,N,K,ns);pl=hypergeom.sf(kl-1,N,L,ns)
        ok=np.flatnonzero(grind*draws*(ps+pl)<=tol)
        if len(ok):
            n=int(ns[ok[0]])
            return dict(result='conditional_candidate',risk_budget=tol,**evaluate(N,n,q_native(n),malicious,unavailable,bribes,grind,draws))
        start+=len(ns)
    return dict(result='no_candidate_in_explored_range',risk_budget=tol,malicious=malicious,unavailable_honest_fraction=unavailable,
      additional_adaptive_corruptions=bribes,grinding_opportunities=grind,draws=draws,explored_max=upper)

def threshold_minimum(N,K,ns,prob):
    # isf proposes the threshold. Correct it against the actual survival
    # probability (no quantile rounding assumptions).
    # For very small tails, use a binary search over integer thresholds directly.
    lo=np.zeros_like(ns);hi=ns+1
    while np.any(hi-lo>1):
        mid=(lo+hi)//2
        valid=hypergeom.sf(mid-1,N,K,ns)<=prob
        hi=np.where(valid,mid,hi);lo=np.where(valid,lo,mid)
    return hi

def optimize_split(N,f,outage,bribes,grind,draws,safety_budget,liveness_budget,search_cap=20000):
    K=round(N*f); L=K+round((N-K)*outage)
    for start in range(4,min(N,search_cap)+1,512):
        ns=np.arange(start,min(start+511,N,search_cap)+1,dtype=np.int64)
        min_s=threshold_minimum(N,K,ns,safety_budget/(grind*draws))+bribes
        min_l=threshold_minimum(N,L,ns,liveness_budget/(grind*draws))+bribes
        lower=np.maximum(ns//2+1,(ns+min_s+1)//2);upper=np.minimum(ns,ns+1-min_l)
        ok=np.flatnonzero(lower<=upper)
        if len(ok):
            i=int(ok[0]);n=int(ns[i]);q=int(lower[i])
            row=evaluate(N,n,q,f,outage,bribes,grind,draws)
            assert row['horizon_safety_union_bound']<=safety_budget and row['horizon_liveness_union_bound']<=liveness_budget
            return dict(result='conditional_investigational_quorum',safety_budget=safety_budget,liveness_budget=liveness_budget,
                is_native_quorum=q==q_native(n),upper_feasible_q=int(upper[i]),**row)
    return dict(result='no_candidate_in_explored_range',malicious=f,unavailable_honest_fraction=outage,
                safety_budget=safety_budget,liveness_budget=liveness_budget,explored_max=search_cap)

def game(N,n,q,malicious,ratio):
    # Defender's hypothetical credible per-new-operator corruption cost = 1.
    # Attacker observes the selected committee and chooses whether to corrupt the minimum
    # extra independent operators necessary to reach each exposure. Ratio is V/C;
    # costly attempts are optional, a malicious insider's sunk cost is zero.
    K=round(N*malicious);s,l=limits(n,q);xs=np.arange(n+1,dtype=np.int64)
    pm=hypergeom.pmf(xs,N,K,n)
    def payoff(t):
        cost=np.maximum(0,t-xs)
        if ratio<=0:return dict(profitable_opportunity_probability=0.,expected_positive_payoff_fraction_of_attack_value=0.)
        return dict(profitable_opportunity_probability=float(np.sum(pm[cost<ratio])),
          expected_positive_payoff_fraction_of_attack_value=float(np.sum(pm*np.maximum(0,1-cost/ratio))))
    return dict(n=n,q=q,malicious=malicious,attack_value_to_credible_cost_ratio=ratio,
       conflicting_quorum_exposure=payoff(s),blocking_exposure=payoff(l))

def joint_tail(N,K,n1,n2,k1,k2):
    """Two disjoint, uniformly sampled rosters, fixed population/adversarial set."""
    lo=max(0,n1-(N-K),k1);hi=min(K,n1)
    if lo>hi:return 0.
    xs=np.arange(lo,hi+1)
    return float(np.sum(hypergeom.pmf(xs,N,K,n1)*hypergeom.sf(k2-1,N-n1,K-xs,n2))) if k2>0 else tail(N,K,n1,k1)

def dual_certificate(N,n1,n2,f,outage,draws):
    # Both certificates would be mandatory BEFORE finality, not unilateral override.
    # Hypothetical design. Does not justify reducing quorum unless protocol qualified.
    q1,q2=q_native(n1),q_native(n2);s1,l1=limits(n1,q1);s2,l2=limits(n2,q2)
    K=round(N*f);L=K+round((N-K)*outage)
    ps=joint_tail(N,K,n1,n2,s1,s2)
    pl=tail(N,L,n1,l1)+tail(N,L,n2,l2)-joint_tail(N,L,n1,n2,l1,l2)
    # Common-cause alternate without claiming independence: joint exposure <= min(single exposures).
    return dict(n1=n1,n2=n2,q1=q1,q2=q2,malicious=f,unavailable_honest_fraction=outage,
       exact_disjoint_roster_joint_safety_exposure=ps,exact_disjoint_roster_either_blocking_exposure=pl,
       common_cause_safety_upper_bound=min(tail(N,K,n1,s1),tail(N,K,n2,s2)),
       horizon_safety_union_bound=repeat(ps,1,draws),horizon_liveness_union_bound=repeat(pl,1,draws),
       raw_native_signature_bytes=(q1+q2)*MEASURED_SIG,
       estimated_native_certificate_bytes=math.ceil((q1+q2)*SAMPLE_CERT/3))

def q_maximin(n):
    rows=[(min(limits(n,q)),q) for q in range(n//2+1,n+1)]
    best=max(t for t,q in rows)
    return dict(n=n,maximin_threshold=best,optimal_q=[q for t,q in rows if t==best],native_q=q_native(n),
      native_min_threshold=min(limits(n,q_native(n))))

def selftest():
    tests=0
    # Exact combinatorial enumeration independently validates finite hypergeometric tail.
    for N in range(4,23):
      for K in range(N+1):
       for n in range(1,N+1):
        for k in (0,1,n//3+1,n,n+1):
         exact=Fraction(sum(comb(K,x)*comb(N-K,n-x) for x in range(max(k,0,n-(N-K)),min(K,n)+1)),comb(N,n))
         got=tail(N,K,n,k)
         assert math.isclose(got,float(exact),rel_tol=2e-11,abs_tol=2e-14),(N,K,n,k,got,exact)
         tests+=1
    for n in range(4,257):
        r=q_maximin(n); assert r['native_min_threshold']==r['maximin_threshold'];tests+=1
    assert tail(P,100000,20,7)>0.00238 and tail(P,100000,20,7)<0.00240
    assert evaluate(P,20,14,.1,0,0,100,365)['horizon_union_bound']>=evaluate(P,20,14,.1,0,0,1,365)['horizon_union_bound']
    assert game(P,20,14,.1,8)['conflicting_quorum_exposure']['profitable_opportunity_probability']>=game(P,20,14,.1,1)['conflicting_quorum_exposure']['profitable_opportunity_probability']
    tests+=3
    # Independent direct probability recurrence for sample tails, not SciPy CDF.
    for N in (P,10*P):
      for n in (13,20,64,128,256):
       for f in (.01,.05,.1,.2):
        K=int(N*f);p0=math.exp(sum(math.log1p(-K/(N-j)) for j in range(n)))
        p=[p0]
        for x in range(n):
            p.append(p[-1]*(K-x)*(n-x)/((x+1)*(N-K-n+x+1)))
        for k in limits(n,q_native(n)):
            assert math.isclose(math.fsum(p[k:]),tail(N,K,n,k),rel_tol=5e-8,abs_tol=1e-100),(N,n,f,k)
            tests+=1
    # Exact two-roster sample comparison against brute subset enumeration.
    import itertools
    pop=set(range(8));bad=set(range(3));n1=n2=3
    for a in range(1,4):
      for b in range(1,4):
       count=total=0
       for x in itertools.combinations(pop,n1):
        for y in itertools.combinations(pop-set(x),n2):
         total+=1;count+=len(set(x)&bad)>=a and len(set(y)&bad)>=b
       assert math.isclose(joint_tail(8,3,n1,n2,a,b),count/total,rel_tol=1e-12,abs_tol=1e-14);tests+=1
    # Independently enumerate alternative q optimizers in small feasible populations.
    for f in (.05,.15,.25):
     for safety,liveness in ((.01,.1),(.1,.01),(.05,.05)):
      r=optimize_split(30,f,0,0,1,1,safety,liveness,search_cap=30)
      feasible=[]
      for n in range(4,31):
       for q in range(n//2+1,n+1):
        a=evaluate(30,n,q,f,0)
        if a['horizon_safety_union_bound']<=safety and a['horizon_liveness_union_bound']<=liveness:feasible.append((n,q))
      assert (r['n'],r['q'])==min(feasible) if feasible else r['result']=='no_candidate_in_explored_range'
      tests+=1
    return tests

def main():
    tests=selftest()
    # Use explicit source binding for the genuine current ceilings; failures stop.
    assert 'SOV_DYNAMIC_ROSTER_LIMIT = 13' in (NATIVE/'ledger.py').read_text()
    assert 'MAX_COMMITTEE_SIZE = 128' in (NATIVE/'validator_registry.py').read_text()
    assert 'MAX_BYTES = 2 * 1024 * 1024' in (NATIVE/'codec.py').read_text()
    cases=[]
    for N in (P,10*P):
      for f in (.01,.05,.1,.2):
       for n in (13,20,32,64,128,256,512):
        cases.append(dict(population=N,**evaluate(N,n,q_native(n),f,0,0,1,BASE_DRAW)))
    opt=[]
    for f in (.01,.05,.10,.20,.30):
      for outage in (0,.02):
       for tolerance in (1e-3,1e-6,1e-9):
        opt.append(dict(population=P,**smallest(P,f,outage,0,1,BASE_DRAW,tolerance)))
    stress=[]
    for f in (.05,.1,.2):
      for bribes in (0,3,7,15):
       for grind in (1,100,10000):
        stress.append(dict(population=P,**smallest(P,f,.02,bribes,grind,BASE_DRAW,1e-6)))
    splits=[dict(population=P,**optimize_split(P,f,.02,0,1,BASE_DRAW,1e-6,lb)) for f in (.01,.05,.1,.2) for lb in (1e-3,1e-6,1e-9)]
    # Single-common-domain concentration diagnostic; actual selected-domain validation
    # depends on lawful independently verified domain identities and all domains.
    concentration=[]
    for n in (13,20,64,128,256):
      for weight in (.05,.1,.2,.3,.4):
        q=q_native(n);budget=(n-1)//3
        concentration.append(dict(n=n,q=q,single_domain_seat_fraction=weight,maximum_allowed_seats=budget,
          probability_draw_must_be_refused_for_this_domain=tail(P,round(P*weight),n,budget+1)))
    games=[game(P,n,q_native(n),f,v) for n in (20,64,128,256) for f in (.05,.1,.2) for v in (1,4,8,16,32)]
    # Rotation sensitivity: changing election frequency changes exposures, not per-block transaction throughput.
    rotation=[dict(population=P,**smallest(P,.1,.02,0,1,draws,1e-6)) for draws in (1000,12000,BASE_DRAW,BASE_DRAW*24)]
    report=dict(scope='conditional exact finite-population committee exposure and rational adaptive corruption model; not validated operational risk, bribery price or economic guarantee',
      current_native_managed_roster_ceiling=NATIVE_ROSTER,current_rank_proof_research_ceiling=RANK_PROOF_LIMIT,wire_limit_bytes=WIRE,
      observed_native_signature_pair_bytes=MEASURED_SIG,observed_three_signer_certificate_bytes=SAMPLE_CERT,tests_passed=tests,
      maximin_examples=[q_maximin(n) for n in (4,7,13,20,32,64,128,256)],sample_cases=cases,conditional_optima=opt,adversarial_stress=stress,adaptive_gaming=games,rotation_sensitivity=rotation,asymmetric_quorum_research=splits,domain_concentration_diagnostics=concentration,two_certificate_research=[dual_certificate(P,n1,n2,f,.02,BASE_DRAW) for n1,n2 in ((20,20),(20,64),(64,64),(20,128)) for f in (.05,.1,.2)],
      limitations=['Uniform sampling without replacement of distinct independently controlled seats; a node count is not a verified independence assumption.',
      'Adversarial and unavailable population fractions, bribe cost and loss value supplied as scenarios, not measured.',
      'Grinding factor and horizon union bound; no independent redraw assumed by bound.',
      'Conflicting quorum intersection and blocking thresholds are necessary exposure conditions, not predictions that an attack succeeds.',
      'The native seed commitment currently prevents redraw after certification; seed unpredictability before certification is a separate property requiring qualification.',
      'Court/lawful compensation or penalties cannot be inferred from the model. No SOV funds committed. Proof cost excludes transaction body, selection/transport and verification expenses.',
      'Actual managed committee enrollment ceiling is 13 at pinned source; 128 rank proof is not a deployable signing quorum. Any extension needs separately qualified native wire, safe handoff and constitutional evidence.'])
    (ROOT/'COMMITTEE-OPTIMIZATION-RESULT.json').write_text(json.dumps(report,indent=2)+'\n')
    print('TESTS',tests,'OPTIMA',len(opt),'STRESS',len(stress),'GAMES',len(games))
    for r in opt:
      if r['unavailable_honest_fraction']==0 and r['risk_budget']==1e-6:
        print(r['malicious'],r.get('n'),r.get('q'),r.get('horizon_union_bound'))
    print('rotation',[(r.get('draws'),r.get('n'),r.get('horizon_union_bound')) for r in rotation])
if __name__=='__main__':main()
