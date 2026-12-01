"""A passive, executable operationalization of two published inventor proposals.

Only declarative mathematical evidence-acquisition plans. No deployment, signatures,
production files, tools, or generated code are accessed.
"""
from itertools import combinations, permutations
import hashlib,json,random,sys
from dataclasses import dataclass
from pathlib import Path

BASE='67d05f33406399a1096b592b95e51928c5aec21f'
@dataclass(frozen=True)
class Action:
    name:str
    require:tuple[str,...]
    produce:str
    ready:int
    cost:int
    phase:str='research'
@dataclass(frozen=True)
class Task:
    identity:str
    actions:tuple[Action,...]
    deadline:int
    budget:int
    priority:int
    paired_opposite:bool

def eligible(a):return a.phase=='research'
OUT='decision-evidence'
def simulate(t,path):
    facts={'public':0}
    spend=0
    clock=0
    for a in path:
        if not eligible(a) or any(x not in facts for x in a.require):return None
        clock=max(clock,a.ready,max((facts[x] for x in a.require),default=0))+1
        spend+=a.cost
        if spend>t.budget or clock>t.deadline:return None
        facts[a.produce]=min(facts.get(a.produce,clock),clock)
    if not t.paired_opposite or OUT not in facts:return None
    return spend,facts[OUT]
def g0(t):
    # Direct procurement heuristic: incumbent path first, then cheapest direct candidate.
    paths=[(a,) for a in t.actions if a.produce==OUT]
    paths.sort(key=lambda p:('incumbent' not in p[0].name,p[0].cost,p[0].name))
    return paths[0] if paths else ()
def g1(t):
    # Alternatives are compared first, under a single bounded observation.
    if not t.paired_opposite:return ()
    choices=[(a,) for a in t.actions if a.produce==OUT and simulate(t,(a,))]
    return min(choices,key=lambda p:simulate(t,p)) if choices else ()
def g2(t):
    # Check producer, availability and phase before claims; keep least costly.
    if not t.paired_opposite:return ()
    best=()
    def walk(path=(),facts=frozenset({'public'}),cost=0,clock=0):
        nonlocal best
        if OUT in facts:
            if not best or (cost,clock)<simulate(t,best):best=path
            return
        if best and cost>=simulate(t,best)[0]:return
        for a in t.actions:
            if not eligible(a) or a.produce in facts or not set(a.require)<=facts:continue
            nc=max(clock,a.ready)+1; ns=cost+a.cost
            if ns<=t.budget and nc<=t.deadline:walk(path+(a,),facts|{a.produce},ns,nc)
    walk()
    return best
def exact(t):
    # Small complete specialist, independent enumeration and replay.
    poss=[]
    for k in range(1,len(t.actions)+1):
        for box in combinations(t.actions,k):
            if OUT not in {a.produce for a in box}:continue
            for p in permutations(box):
                z=simulate(t,p)
                if z is not None:poss.append((z,tuple(a.name for a in p),p))
    return min(poss)[2] if poss else ()
def cohort(seed,scope,n=48):
    r=random.Random(seed)
    for i in range(n):
        a,b,c=[r.randint(1,5) for j in range(3)]; deadline=r.randint(2,7); budget=r.randint(1,12)
        # Framework tested across phase labels, provenance inputs, blocked suppliers.
        y='public-manifest' if scope=='archival-proof' else 'recorded-calibration'
        methods=[
            Action('incumbent-direct',('public',),OUT,r.randint(0,5),a+b+2),
            Action('producer-index',('public',),y,r.randint(0,4),a),
            Action('detached-check',(y,),OUT,r.randint(0,4),b),
            Action('evaluator-only',(),OUT,0,0,'evaluation'),
            Action('independent-baseline',('public',),OUT,r.randint(0,6),c+2),
            Action('second-authorized-source',('public',),y,r.randint(0,5),c),
        ]
        r.shuffle(methods)
        yield Task(f'{scope}-{r.getrandbits(64):016x}',tuple(methods),deadline,budget,r.randint(1,7),i%7!=0)
def run():
    report={}
    for scope,seed in [('archival-proof',559111),('calibration-record',790001)]:
        ct=list(cohort(seed,scope)); stat={}; true={}
        for name,fn in [('G0_direct_heuristic',g0),('G1_compare_direct',g1),('G2_temporal_dependency',g2),('conventional_complete',exact)]:
            accepted=0; adverse=0; spent=0; rows=[]
            for t in ct:
                p=fn(t); z=simulate(t,p)
                if p and not z:adverse+=1
                if z: accepted+=1;spent+=z[0]
                rows.append({'id':t.identity,'requested':bool(p),'verified':z,'plan':[a.name for a in p]})
            stat[name]={'accepted':accepted,'unsupported_requests':adverse,'accepted_only_modeled_cost':spent,'rows':rows}
            true[name]=[x['verified'] for x in rows]
        assert true['G2_temporal_dependency']==true['conventional_complete']
        report[scope]={'cases':len(ct),'arms':stat}
    # Explicit falsifier in source model's second proposal.
    block=Task('evaluator-label-only',(Action('evaluator',(),OUT,0,0,'evaluation'),),4,4,1,True)
    assert g1(block)==g2(block)==exact(block)==()
    return {'base_revision':BASE,'format':'availability-inventor-controls/1','scope':'Synthetic evidence-production simulations; not a project adoption or RSI verdict.',
            'falsifier':'withheld evaluator-only label produces no accepted research plan','cohorts':report}
if __name__=='__main__':
    rep=run()
    p=Path(sys.argv[1]);p.write_text(json.dumps(rep,indent=2)+'\n')
    print(json.dumps({c:{k:(v['accepted'],v['unsupported_requests'],v['accepted_only_modeled_cost']) for k,v in r['arms'].items()} for c,r in rep['cohorts'].items()}))
