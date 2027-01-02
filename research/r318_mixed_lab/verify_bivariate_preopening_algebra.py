"""Independent finite algebra count, no cryptographic security claim."""
import itertools,collections,json,sys
p=5
# Direct complete set of symmetric bivariate polynomials, not candidate row
# enumeration or importing the tested implementation.
rows_by_clique={}
for clique in itertools.combinations((1,2,3,4),3):
    tab={}
    for s,a,b in itertools.product(range(p),repeat=3):
        rr=tuple(((s+a*i)%p,(a+b*i)%p) for i in clique)
        assert rr not in tab;tab[rr]=s
    assert len(tab)==p**3
    rows_by_clique[clique]=tab
# Two consistent cliques share two rows; check polynomial uniqueness from any
# pair and that no pair of complete valid cliques can imply differing secrets.
pair_tables={}
for i,j in itertools.combinations(range(1,5),2):
    tab={}
    for s,a,b in itertools.product(range(p),repeat=3):
        rr=tuple(((s+a*k)%p,(a+b*k)%p)for k in (i,j))
        assert rr not in tab;tab[rr]=s
    assert len(tab)==p**3
    pair_tables[i,j]=tab
# Construct only qualified assignments by extending each clique with each
# possible fourth row; independently count all other assignments.
counts=collections.Counter();secrets=collections.defaultdict(set)
options=list(itertools.product(range(p),repeat=2))
for clique,table in rows_by_clique.items():
    missing=next(iter(set(range(1,5))-set(clique)))
    for rr,secret in table.items():
        for other in options:
            assignment=dict(zip(clique,rr));assignment[missing]=other
            key=tuple(assignment[k] for k in range(1,5))
            counts[key]+=1;secrets[key].add(secret)
assert all(len(s)==1 for s in secrets.values())
hist=collections.Counter(counts.values());hist[0]=p**8-len(counts)
original=json.load(open('BIVARIATE-PREOPENING-RESULT.json'))['algebra']
assert {str(k):v for k,v in hist.items()}==original['qualified_clique_count_histogram']
assert sum(k*v*3 for k,v in hist.items())==original['pair_reconstructions_checked']
print(json.dumps(dict(scope='independent enumeration by valid polynomial extensions and pair uniqueness',field=p,qualified_assignment_count=len(counts),all_assignments=p**8,qualified_clique_count_histogram=dict(sorted(hist.items())),pair_polynomial_tables=len(pair_tables),every_clique_secret_agrees=True),indent=2))
