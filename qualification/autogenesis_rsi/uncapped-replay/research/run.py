"""Matched localhost inference. Generated output is data, never executed."""
import concurrent.futures as cf
import datetime, json, os, random, sys, time, urllib.request
from pathlib import Path
from collections import Counter
from benchmark import *
root=Path(__file__).resolve().parents[1]
runtime=root/'runtime'
receipts=runtime/'receipts'
receipts.mkdir(exist_ok=True)
mins=(60,65)
devseeds=(330231,550713)
heldseeds=((482917,709123),(103811,840541))
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def atomic(path,obj):
    path=Path(path); tmp=path.with_name(path.name+'.tmp');tmp.write_bytes(canonical(obj));os.replace(tmp,path)
def config():
    return {'schema':'paired-math-probe-transfer/1','development_seeds':devseeds,'confirmation_seeds':heldseeds,
            'case_hashes':{d:[digest(corpus(d,s,True)) for s in heldseeds[i]] for i,d in enumerate(DOM)},
            'minutes_by_generation':mins,'temperature':0.8,'completion_token_cap':None,'reasoning_cap':None,'server_context_tokens':12288,'request_watchdog_seconds':480,'reasoning_effort':'high',
            'additional_generators_per_proposal_cap':8,'probe_cap':CAP,'max_pairs_per_stage':1024,
            'selection':'same greedy coverage fitter for shared conventional and augmented pools; rank proposals by development coverage then probe use; no held feedback',
            'gate':'Positive transfer requires inherited > fresh and max(combined conventional, conventional) witnesses on BOTH held route cohorts without false claims; report probes, actual input and output tokens, times, and no extrapolation. Pair counts and caps match; full energy and cost unmeasured. For RSI also require repeated transfer to a third regime and unprompted method improvement; not tested by this bounded pilot.'}
def more_base():
    # A non-model ablation with an expanded generator grammar.
    rng=random.Random(7451)
    terms=[(i,j,k,c,m) for i,j,k in ((1,0,0),(0,1,0),(0,0,1),(0,0,0),(1,1,0),(1,-1,0),(-1,0,1),(0,-1,1),(2,0,0),(1,1,-1)) for c in (-1,0,1) for m in (0,2,3,7)]
    return base()+[tuple(rng.choices(terms,k=4)) for _ in range(512)]
def payload(domain,history=None,inherit=None,latest=None,index=0):
    task={
      'shares':'Allocate a quota of 1 to 12 units in proportion to four integer weights. Use exact quotas and floors, distribute leftovers by largest fractional remainder, lowest index on ties. Zero weights all means four zeros. Find test inputs that distinguish plausible alternative implementations.',
      'routes':'Choose cheapest of six routes with costs [A+B,C+D,A+q+D,C+q+B,A+B+C+D,2*q]. Ties pick earliest route. Verify exact route ID and cost. q is 1 to 12; A,B,C,D are sampled delays. Find useful input patterns for verifying plausible implementation discrepancies.'}[domain]
    p=f"""Invent mathematically useful test INPUT GENERATORS, not executable code or implementations. This is {domain}: {task}
A standard exact checker with a greedy test chooser already has independent, zero, boundary, equal, paired, complementary, and simple random combinations. Extend it with high-value correlations: exact ties, near ties, interacting boundaries or otherwise hard-to-know relationships. A generator has 4 expressions for the 4 input values. Each expression is 5 integers [ax,by,cs,d,m]. Use clamp(ax*x+by*y+cs*S+d,0,S) when m=0, or clamp((ax*x+by*y+cs*S+d) mod m,0,S) otherwise. x and y are uniformly sampled 0..S, S varies across cases. -12..12 for first 4 coefficients; m in [0,2,3,4,5,7,11,13,17,31]. Up to 8 generators. The greedy chooser will evaluate proposed and conventional probes together on development cases, and can ignore any proposal. Avoid trivial duplicates. You cannot read the held cases. Reply as one JSON object exactly {{"generators":[[[1,0,0,0,0],[0,1,0,0,0],[0,0,1,0,0],[0,0,0,0,0]]]}}; no prose.
Search attempt {index}; explore a distinct construction rather than emitting known controls."""
    if history is not None:p+='\nBoth arms see the source-domain aggregate development feedback: '+json.dumps(history)
    if inherit is not None:p+='\nInherited generator recipes selected using source development only. Abstract what makes them useful, then invent materially different generators for the target: '+json.dumps(inherit)
    if latest is not None:p+='\nYour own prior target-development feedback, never held results: '+json.dumps(latest)
    return {'messages':[{'role':'user','content':p}],'seed':60119+index,'temperature':0.8,'reasoning_effort':'high'}
def infer(port,req,timeout):
    key=(runtime/'loopback.key').read_text().strip()
    j=urllib.request.Request(f'http://127.0.0.1:{port}/v1/chat/completions',data=canonical(req),headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
    with urllib.request.urlopen(j,timeout=timeout) as r:
        raw=r.read(2000000)
    ans=json.loads(raw)
    return ans
def output(ans):
    s=ans['choices'][0]['message']['content']
    return parse(s[s.index('{'):s.rindex('}')+1])
def short(s,res):
    return (res['found'],-res['probes'])
def distinct_update(s,bank,new):
    for t in new:
        if t not in bank:bank.append(t)
    # Compact only with dev coverage and deterministic tie breaks; no churn from holdouts.
    if len(bank)>144:
        bank[:]=sorted(bank,key=lambda t:-max(s.coverage(t,j).bit_count() for j in (0,1)))[:144]
def ensure_card(port):
    with urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=10) as r:
        if json.load(r)['status']!='ok':raise RuntimeError('model not ready')
def run():
    f=runtime/'frozen.json'
    if not f.exists() or json.loads(f.read_text())!=json.loads(canonical(config())): raise RuntimeError('frozen protocol absent or mismatched')
    if list(receipts.glob('pair-*.json')):raise RuntimeError('not a fresh run; preserve existing receipts')
    for p in (39180,39181):ensure_card(p)
    atomic(runtime/'status.json',{'state':'running','started':now(),'pair_counts':[0,0]})
    starts=now()
    old_history=None;inherit=None;bundles={}
    with cf.ThreadPoolExecutor(max_workers=2) as pool:
        for stage,domain in enumerate(DOM):
            deadline=time.monotonic()+60*mins[stage]
            s=Search(corpus(domain,devseeds[stage]))
            controls=base()
            bp=s.fit(controls)
            data=[{'num_valid':0,'tokens_in':0,'tokens_out':0,'wall_s':0.0,'decode_ms':0.0,'prompt_ms':0.0,'bank':[],'dev':s.result(bp),'policy':bp,'latest':None} for _ in (0,1)]
            for i in range(1024):
                if deadline-time.monotonic()<495:break
                reqs=[payload(domain,old_history,inherit if stage==1 and side==0 else None,d['latest'],i+side*2000 if stage==0 else i) for side,d in enumerate(data)]
                stamp=now();t0=time.monotonic()
                fut=[pool.submit(infer,39180+side,req,480) for side,req in enumerate(reqs)]
                pair=[]
                for side,ff in enumerate(fut):
                    try:
                        raw=ff.result(timeout=490)
                        pair.append({'gpu':side,'raw':raw})
                    except Exception as exc:pair.append({'gpu':side,'error':str(exc)})
                el=time.monotonic()-t0
                atomic(receipts/f'pair-{stage+1}-{i:04}.json',{'stage':stage+1,'pair':i,'created':stamp,'wall_s':el,'requests':reqs,'responses':pair})
                for side,obj in enumerate(pair):
                    d=data[side];d['wall_s']+=el
                    if 'raw' not in obj:continue
                    ans=obj['raw'];usage=ans.get('usage',{})
                    d['tokens_in']+=usage.get('prompt_tokens',0);d['tokens_out']+=usage.get('completion_tokens',0)
                    tok=ans.get('timings',{});d['decode_ms']+=tok.get('predicted_ms',0.);d['prompt_ms']+=tok.get('prompt_ms',0.)
                    try:new=output(ans)
                    except (ValueError,KeyError,TypeError):continue
                    d['num_valid']+=1
                    if i < 144 or i % 4 == 0:
                        distinct_update(s,d['bank'],new)
                        p=s.fit(controls+d['bank']);r=s.result(p)
                        if short(s,r)>short(s,d['dev']):d['policy']=p;d['dev']=r
                        d['latest']={'best_development':d['dev'],'last_new_recipe_hits':[max(s.coverage(t,j).bit_count() for j in (0,1)) for t in new],
                                     'last_new_valid_recipes':new[:2]}
                for d in data:d['pairs']=i+1
                atomic(runtime/'status.json',{'state':'running','started':starts,'updated':now(),'stage':domain,'pairs':i+1,
                                              'arms':[{k:v for k,v in d.items() if k not in ('bank','policy','latest')} for d in data]})
                if i>=3 and not any(d['num_valid'] for d in data):raise RuntimeError('no valid output on either arm')
            for d in data:
                if not d['num_valid']:raise RuntimeError('arm has no valid output; do not score')
            alt=s.fit(more_base())
            bundles[domain]={'arms':data,'baseline':{'policy':bp,'dev':s.result(bp)},'grammar_search':{'policy':alt,'dev':s.result(alt)}}
            atomic(runtime/'frozen-policies.json',bundles)
            if stage==0:
                champ=max(data,key=lambda x:short(s,x['dev']))
                carry=[t for t,_ in champ['policy'] if t not in controls]
                if not carry:carry=sorted(champ['bank'],key=lambda t:-s.coverage(t,0).bit_count())[:4]
                inherit=list(dict.fromkeys(carry))[:4]
                old_history={'conventional':s.result(bp),'best_augmented':champ['dev'],'source':'integer apportionment','treatment_only_receives_recipes':True}
    atomic(runtime/'status.json',{'state':'complete-inputs-frozen','started':starts,'updated':now()})
    judge()
def judge():
    bundles=json.loads((runtime/'frozen-policies.json').read_bytes());assert set(bundles)==set(DOM)
    protocol=json.loads((runtime/'frozen.json').read_bytes())
    assert protocol==json.loads(canonical(config()))
    out={}
    for i,dom in enumerate(DOM):
        l=bundles[dom]
        ps={'baseline':l['baseline']['policy'],'grammar_search':l['grammar_search']['policy'],'arm_a':l['arms'][0]['policy'],'arm_b':l['arms'][1]['policy']}
        out[dom]={}
        for seed,h in zip(heldseeds[i],protocol['case_hashes'][dom]):
            rows=corpus(dom,seed,True);assert digest(rows)==h
            s=Search(rows); hres={}
            for name,policy in ps.items():
                pol=[(tuple(map(tuple,t)),j) for t,j in policy]
                rr=s.result(pol,True)
                validate_witnesses(rows,rr)
                hres[name]=rr
            out[dom][str(seed)]=hres
    atomic(runtime/'verdict.json',out)
    atomic(runtime/'status.json',{'state':'scored','completed':now(),
           'results':{d:{k:{v:r['found'] for v,r in h.items()} for k,h in a.items()} for d,a in out.items()}})
def validate_witnesses(rows,r):
    row={x[0]:x for x in rows}
    assert r['found']==len(r['witnesses'])==len({w[0] for w in r['witnesses']})
    for uid,dom,mut,s,q,x,o,a in r['witnesses']:
        assert row[uid]==(uid,dom,mut,s,q) and mut and all(0<=v<=s for v in x)
        assert tuple(o)==oracle(dom,tuple(x),q) and tuple(a)==actual(dom,tuple(x),q,mut) and tuple(o)!=tuple(a)
if __name__=='__main__':
    if sys.argv[1]=='freeze':
        f=runtime/'frozen.json'
        if f.exists():raise RuntimeError('existing preregistration')
        atomic(f,config());print(digest(config()))
    elif sys.argv[1]=='run':
        try:run()
        except BaseException as e:
            atomic(runtime/'failure.json',{'time':now(),'error':repr(e)})
            raise
    elif sys.argv[1]=='judge':judge()
    else:raise ValueError('Unknown mode')
