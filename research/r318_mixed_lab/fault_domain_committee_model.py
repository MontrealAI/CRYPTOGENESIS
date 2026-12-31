"""Research-only committee exposure to common ownership and group bribery.
Uniform identities vs one authenticated independent group per seat are hypotheses.
"""
import math,random,json,collections
N=1_000_000
SAMPLES=12000
def threshold(n):q=2*n//3+1;return q,2*q-n,n-q+1
def minimal_owners(counts,target):
    k=0;s=0
    for amount in sorted(counts,reverse=True):
        k+=1;s+=amount
        if s>=target:return k
    raise ValueError('unreachable')
def exact_collision(group_count,n):
    size=N//group_count
    if n>group_count:return 1.0
    # P(all distinct groups), exact rational product approximated using logs.
    ln=math.fsum(math.log1p(-i*size/N)-math.log1p(-i/N) for i in range(n))
    return -math.expm1(ln)
def expected_unique(group_count,n):
    size=N//group_count
    log_no=math.fsum(math.log1p(-size/(N-i)) for i in range(n))
    return group_count*(-math.expm1(log_no))
def trial(groups,n,seed):
    assert N%groups==0
    rng=random.Random(seed);size=N//groups;q,s,l=threshold(n);u=0;coll=0;hit=collections.Counter();owners_s=0;owners_l=0
    for _ in range(SAMPLES):
        c=collections.Counter(i//size for i in rng.sample(range(N),n));vals=list(c.values())
        u+=len(c);coll+=len(c)<n
        a=minimal_owners(vals,s);b=minimal_owners(vals,l);owners_s+=a;owners_l+=b
        for budget in (1,2,3,5,10,20):
            hit['s'+str(budget)]+=a<=budget;hit['l'+str(budget)]+=b<=budget
    prob=exact_collision(groups,n);expected=expected_unique(groups,n)
    # Statistical checks on collision and unique counts (identity sampling only).
    assert abs(coll/SAMPLES-prob)<6*math.sqrt(max(prob*(1-prob),1/SAMPLES)/SAMPLES)+2/SAMPLES
    assert abs(u/SAMPLES-expected)<max(.03,6*n/math.sqrt(SAMPLES))
    return dict(groups=groups,identities_per_group=size,committee=n,quorum=q,safety_overlap=s,withhold_block=l,exact_group_collision_probability=prob,exact_expected_distinct_groups=expected,observed_distinct_groups=u/SAMPLES,mean_min_owners_conflict_exposure=owners_s/SAMPLES,mean_min_owners_block=owners_l/SAMPLES,attack_budget_model_probabilities={k:v/SAMPLES for k,v in sorted(hit.items())},one_group_per_seat_feasible=groups>=n,diverse_conflict_owner_threshold=s if groups>=n else None,diverse_block_owner_threshold=l if groups>=n else None)
def main():
    rows=[]
    for groups in (1_000_000,100_000,10_000,1000,100):
        for n in (20,64,128):
            r=trial(groups,n,groups*1000+n)
            rows.append(r)
    # Exact small example: all possible 3-of-8 node subsets across four 2-node groups.
    from itertools import combinations
    def brute():
        rows=[len({i//2 for i in s}) for s in combinations(range(8),3)]
        assert len(rows)==56 and sum(x<3 for x in rows)==24
        from fractions import Fraction
        assert 1-Fraction(8*6*4,8*7*6)==Fraction(24,56)
    brute()
    print(json.dumps(dict(scope='hypothetical static equal-size common-control groups; observable post-selection corruption-cost model; no claim of independent operator verification or real attack probabilities',population=N,matched_configurations=len(rows),draws=sum(SAMPLES for _ in rows),per_configuration=SAMPLES,model_assumptions='one equal modeled cost buys all identities within one selected group; no preexisting malicious identities; known group labels; no attack success asserted; MC standard error not a tail certificate',rows=rows),indent=2))
if __name__=='__main__':main()
