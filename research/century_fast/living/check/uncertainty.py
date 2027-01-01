"""Do not assume that the solved tasks are disjoint. Conditional on the published counts."""
from math import comb
from fractions import Fraction
import json
def count(ours,other,k):
    n=ours+other-2*k
    return Fraction(min(2**n,2*sum(comb(n,x) for x in range(other-k+1))),2**n)
answers=[]
for control in (21,20):
 rows=[]
 for same in range(control+1):
    p=count(29,control,same)
    rows.append(dict(both=same,different=29+control-2*same,two_sided_exact=str(p),value=float(p)))
 answers.append(dict(total=357,reported_test=29,comparison=control,range=[min(r['value'] for r in rows),max(r['value'] for r in rows)],possibilities=rows))
assert all(r['range'][0]<.05<r['range'][1] for r in answers)
print(json.dumps(answers,indent=2))
