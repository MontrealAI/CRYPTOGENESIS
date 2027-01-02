import ast,itertools,hashlib
from itertools import combinations
from random import Random
from pathlib import Path
import sys
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
reviewers=(base/"research/operational_sovereignty/engine/reviewers.py").read_text()
monetary=(base/"research/financial_genesis_potential/convergence/history05/monetary.py").read_text()
assert hashlib.sha256(reviewers.encode()).hexdigest()=="a353be76aa408fe32c12c21f43a83d778e6a98426a8b83801119d73c4fe3c558"
assert hashlib.sha256(monetary.encode()).hexdigest()=="e27f7d18cb8d548eca2acebab15be5ac7dae030fb90287c483334faf15635cbb"
def extract(source,names):
    tree=ast.parse(source)
    items=[]
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names:items.append(node)
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in node.targets):items.append(node)
    return compile(ast.Module(body=items,type_ignores=[]),"<exact source excerpt>","exec")
class Refusal(Exception): pass
def check(x,msg):
    if not x:raise Refusal(msg)
env={"check":check};exec(extract(reviewers,{"counts"}),env)
counts=env["counts"]
cases=0
for full in range(1,33):
    for q in range(full*2//3+1,full+1):
        for loss in range(full+1):
            for excl in range(full-loss+1):
                val=counts(full,q,loss,excl)
                structural=full-loss; short=max(0,q-structural); available=structural-excl
                assert val==dict(structural=structural,shortfall=short,available=available)
                assert short<=loss and structural+short>=q
                if short: assert structural+short==q
                if short and excl: assert available+short<q
                cases+=1
print("reviewer counts valid",cases)
for args in [(4,2,2,0),(4,3,5,0),(4,3,2,3),(4,3,0,-1),(0,0,0,0)]:
    try:counts(*args)
    except Refusal:pass
    else:raise AssertionError(args)
print("reviewer invalid 5")
pairs=0; bad=0
for n,q,f in [(4,3,1),(7,5,2)]:
    ids=set(range(n))
    qs=[set(c) for k in range(q,n+1) for c in combinations(ids,k)]
    bs=[set(c) for k in range(f+1) for c in combinations(ids,k)]
    for a,b,byz in itertools.product(qs,qs,bs):
        assert len(a&b)>f
        assert (a&b)-byz
        pairs+=1
    for byz in range(1<<n):
        if byz.bit_count()>f:continue
        assert n+byz.bit_count()<2*q
        bad+=1
print("quorum subsets",pairs,"byzantine population controls",bad)
env={};exec(extract(monetary,{"ATOM","CEILING","OWNER","C","PURPOSE","Refusal","check","nat","retirement_stress"}),env)
assert env["ATOM"]==10**9 and env["CEILING"]==10**18
assert sum(env["C"].values())==env["CEILING"] and env["C"]["personal"]==52_200_000*10**9 and "personal" not in env["PURPOSE"]
rng=Random(318); cap=env["CEILING"];fn=env["retirement_stress"]
passed=0;refused=0
for i in range(10000):
    issued=rng.randrange(cap+1); retired=rng.randrange(issued+1)
    burn=rng.randrange(issued-retired+1);mint=rng.randrange(cap-issued+1)
    v=fn(issued,retired,burn,mint,cap)
    assert v["issued"]==issued+mint and v["retired"]==retired+burn
    assert v["outstanding"]+v["retired"]+v["unissued"]==cap
    assert v["unissued"]==cap-issued-mint
    passed+=1
    if issued:
        try:fn(issued,retired,burn,cap-issued+1,cap)
        except env["Refusal"]:refused+=1
        else:raise AssertionError("burn reopened")
print("retirement stress",passed,"overissuance refusals",refused)
print("source hashes",hashlib.sha256(reviewers.encode()).hexdigest(),hashlib.sha256(monetary.encode()).hexdigest())
