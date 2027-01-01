"""Independent cash and authorization-condition replay of the frozen quote tapes.
Run python -B confirmation_check.py slates.jsonl new.jsonl. No imports from the producer.
"""
import json,sys
from pathlib import Path
from collections import Counter
from hashlib import sha256
from itertools import product

BASE=Path(__file__).resolve().parent
PINS={'original':'4111258268db5524ba527dc1706ed7fddb640b9de4da9fe9c1600e5c9dea239c',
      'fresh':'55671c24e4b451d1165ced5411d7c0e818ad76551d6155bd77607688608c2366'}

def parse(file,name):
    raw=Path(file).read_bytes()
    assert sha256(raw).hexdigest()==PINS[name]
    books={}
    for line in raw.splitlines():
        row=json.loads(line)
        key=(row['seed'],row['index'])
        path=books.setdefault(key,[])
        m=row['m']
        assert m['t']==len(path) and m['power'] in (50,100)
        providers=[p for p in m['providers'] if p['online'] and p['capital']>=p['cost']+6]
        options=[]
        for q in row['slates']:
            pp=[m['providers'][i] for i in q['ids']]
            assert all(p in providers for p in pp)
            assert len(pp)==len(set(p['owner'] for p in pp))==len(set(p['zone'] for p in pp))==4
            assert sum(q['pay'])==q['total'] and sum(q['floors'])==q['floor']
            assert sum(p['cost']+p['outside'] for p in pp)==q['cost']
            if m['value']*(100//m['power'])>sum(q['pay'])+60:
                options.append((q['total']+24,q['cost'],q['key'],q['floor'],q['ids']==row['fixed']))
        path.append((m['income'],m['value'],100//m['power'],sorted(options)))
    assert all(len(y)==12 for y in books.values())
    return list(books.values())

def headroom(path):
    # Each order buys identical network receipts, so choosing a higher quote cannot
    # improve future affordability. Enumerate both decisions at every funded prefix.
    def explore(i,cash,debits,gross,n):
        if i==12 or 120+60*n-debits<60:return (i,n)
        inc,_,unit,bids=path[i]
        cash+=inc
        a=explore(i+1,cash,debits+10*unit,gross,n)
        if not bids or cash-gross<bids[0][0] or 120+60*n-debits<62:return a
        return max(a,explore(i+1,cash,debits+11*unit,gross+bids[0][0],n+1))
    return explore(0,800,0,0,0)

def cash(paths,rule='choice',amount=120,delay=0,usable=100,buffer=40,review=144,through=12,whole=False):
    result=Counter({k:0 for k in 'periods orders full all_orders ready_no_orders retained sponsor review fees uncollected minimum_buffer insolvencies absent liquid_end'.split()})
    for path in paths:
        if whole and amount<buffer+264:
            result['liquid_end']+=amount
            continue
        dues=[]
        paid=rerouted=buyer=orders=ready=served=out=0
        for i,(inc,value,fx,offers) in enumerate(path):
            buyer+=inc
            served=sum(d<=i for d in dues)
            free=amount+served*(60*usable//100)-buffer-out
            if i>=through:
                result['absent']+=1
                break
            if free<20:break
            job=None
            if free>=22 and 12*(orders+1)<=review:
                feasible=[q for q in offers if q[0]+paid<=800+buyer and (rule!='fixed' or q[4])]
                if feasible:
                    job=min(feasible,key=lambda q:(q[3],*q[:3])) if rule=='first' else min(feasible)
            if job:
                paid+=job[0]
                orders+=1
                dues.append(i+1+delay)
                rerouted+=value-job[1]-1
            out+=fx*(10+int(job is not None))
            ready+=1
            assert out+buffer<=amount+served*(60*usable//100)
            assert paid<=800+buyer and 12*orders<=review
        result.update(periods=ready,orders=orders,full=int(ready==12),all_orders=int(orders==12),
                      ready_no_orders=int(ready==12 and not orders),retained=rerouted-10*ready,sponsor=paid,
                      review=12*orders,fees=60*orders,uncollected=(orders-served)*(60*usable//100),
                      minimum_buffer=buffer*int(ready>0),liquid_end=amount+served*(60*usable//100)-out)
    return dict(result)

def verify():
    ref=json.loads((BASE/'windows.json').read_bytes())
    output={}
    for name,file in zip(('original','fresh'),sys.argv[1:],strict=True):
        paths=parse(file,name)
        r=ref[name]
        assert len(paths)==r['markets']==(384 if name=='original' else 96)
        best=[headroom(path) for path in paths]
        cap=dict(periods=sum(i for i,n in best),orders=sum(n for i,n in best),full=sum(i==12 for i,n in best))
        assert cap==r['oracle']
        primary={rule:cash(paths,rule) for rule in ('choice','first','fixed')}
        assert primary==r['primary']
        assert cash(paths,review=2)==r['no_review'] and cash(paths,through=3)==r['exit']
        for support in (120,280,303,304):
            assert r['full'][str(support)]==cash(paths,amount=support,whole=True)
        assert len(r['cases'])==120
        for code,x in r['cases'].items():
            a,b,c,d=code.split('/')
            if b=='None':
                assert x['unbounded_refusals']==len(paths) and sum(x.values())==len(paths)
            else:
                assert x==cash(paths,amount=int(a),delay=int(d),usable=int(c),buffer=20*int(b)),code
        output[name]=dict(sha256=PINS[name],markets=len(paths),ceilings=cap,primary=primary,
                          cells=120,term_cases=4,additional_controls=2)
    return output
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(verify(),indent=2,sort_keys=True))
