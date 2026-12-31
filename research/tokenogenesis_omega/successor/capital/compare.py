"""Generate audited comparison summaries from immutable raw observations."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
from policy import recognize,plan,distribution,AFTER,NET
from market import seed,episodes,markets,RULES

HERE=Path(__file__).resolve().parent
def impact():
    valid=dict(id='job1',buyer='A',worker='B',reviewer='C',reproducer='D',rights=True,accepted=True,
               final=True,unrelated=True,counterfactual=True,criteria_frozen=True,undisputed=True,
               gross=80,costs=30,exposure=10,customer_value=115,alternative_net=20)
    base=recognize(valid,set())
    assert base==dict(eligible=True,incremental=15,retained=40,reasons=[])
    no=[]
    for flags in product((False,True),repeat=7):
        rec=dict(valid)
        rec.update(zip(('rights','accepted','final','unrelated','counterfactual','criteria_frozen','undisputed'),flags))
        if not all(flags):no.append((rec,set()))
    for k in valid:
        no.append(({kk:v for kk,v in valid.items() if k!=kk},set()))
    for left,right in [('buyer','worker'),('buyer','reviewer'),('buyer','reproducer'),('worker','reviewer'),
                       ('worker','reproducer'),('reviewer','reproducer')]:
        no.append((dict(valid,**{left:valid[right]}),set()))
    for k in ('gross','costs','exposure','customer_value','alternative_net'):
        for x in (-1,1.5,True,None):no.append((dict(valid,**{k:x}),set()))
    no.extend([(valid,{'job1'}),(valid,None),(dict(valid,costs=70),set()),
               (dict(valid,customer_value=100),set()),(dict(valid,alternative_net=36),set())])
    for rec,seen in no:
        a=recognize(rec,seen)
        assert not a['eligible'] and a['retained']==a['incremental']==0
    count=0
    for cash,earned,held,high,units,stop in product([24,25,50],[24,25],[0,26],[0,1],range(12),(True,False)):
        args=dict(cash=cash,earned=earned,protected=held,cost=25,materials=high,staff=1,sites=1,energy=20,
                  compute=20,orders=units+10,slots=10,margin_floor=3,life=1,stop=stop)
        result=plan(**args)
        assert result==bool(cash-held>=25 and earned>=25 and high and units>=9 and not stop)
        count+=1
    return dict(example=valid,expected=base,negative=len(no),plan_grid=count)

def finance(rows):
    outcome={}
    mixes={'originalMix':NET,'afterMix':AFTER}
    values=[]
    for p in rows:
        y={k:v['net'] for k,v in p['outcomes'].items()}
        for k,w in mixes.items():y[k]=w*y['fixed90']+(1-w)*y['capacity']
        values.append(y)
    for k in values[0]:
        v=[a[k] for a in values]
        regret=[a['oracle']-a[k] for a in values]
        diff=[a[k]-a['fixed90'] for a in values]
        summary=dict(total=round(float(sum(v)),3),worstGap=round(float(max(regret)),3),sumGap=round(float(sum(regret)),3),
                     hits=regret.count(0),wins_vs90=sum(d>0 for d in diff),losses_vs90=sum(d<0 for d in diff),
                     ties_vs90=diff.count(0),byRegime={})
        if k not in mixes:
            for c in ('builds','capex','settled','collections','costs','service','review','royalty','customer_gain'):
                summary[c]=sum(p['outcomes'][k][c] for p in rows)
        for name in sorted({p['regime'] for p in rows}):
            summary['byRegime'][name]=round(float(sum(x for x,p in zip(v,rows) if p['regime']==name)),3)
        outcome[k]=summary
    return outcome

def transfer(matrix):
    losses=[]
    values={}
    for row in matrix:
        x=[r[2]-r[3] for r in row['outcomes']]
        gap=max(x)-min(x)
        loss=[F(max(x)-n,gap or 1) for n in x]
        w=distribution(losses)
        scores={f'fixedExpert{i}':a for i,a in enumerate(loss)}
        scores['netMix']=NET*loss[5]+(1-NET)*loss[23]
        scores['afterMix']=AFTER*loss[5]+(1-AFTER)*loss[23]
        scores['yesterday']=loss[losses[-1].index(min(losses[-1])) if losses else 5]
        scores['update']=sum(a*b for a,b in zip(w,loss))
        for k,a in scores.items():values.setdefault(k,[]).append(a)
        losses.append(loss)
    best=min(range(27),key=lambda i:sum(values[f'fixedExpert{i}']))
    summary={k:dict(max=round(float(max(v)),8),total=round(float(sum(v)),8),
              losses=[round(float(x),8) for x in v]) for k,v in values.items()}
    return dict(bestFixed=best,summary=summary,
                updateExcess=round(float(sum(values['update'])-sum(values[f'fixedExpert{best}'])),8))

def run():
    v=json.loads((HERE/'v3.json').read_bytes())
    p=json.loads((HERE/'market.json').read_bytes())
    assert v['seed']==p['seed']==seed()
    assert [r['inputs'] for r in v['rows']]==list(episodes(seed()))
    assert list(markets(seed()))==[{k:r[k] for k in ('index','regime','tape')} for r in p['rows']]
    from extension import profiles
    added=json.loads((HERE/'extension.json').read_bytes())
    assert list(profiles())==[{k:r[k] for k in ('index','regime','tape')} for r in added]
    return dict(impact=impact(),physical=finance(p['rows']),extension=finance(added),
                originalOrder=transfer(v['rows']),reverseOrder=transfer(v['rows'][::-1]),
                overheadShortfalls=sum(val[3]>0 for row in v['rows'] for val in row['outcomes']))

if __name__=='__main__':
    if not __debug__:raise RuntimeError("enable assertions")
    print(json.dumps(run(),indent=2,sort_keys=True))
