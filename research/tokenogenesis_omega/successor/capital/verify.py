"""Separate backward schedule and online performance checks. No producer imports."""
from pathlib import Path
from hashlib import sha256
from decimal import Decimal as D, getcontext
from collections import Counter
from itertools import product
import json,sys

getcontext().prec=60
HERE=Path(__file__).resolve().parent
def sha(p):
    return sha256(p.read_bytes()).hexdigest()
def load(n):
    return json.loads((HERE/n).read_bytes())
def prior(old):
    assert sha(old/'frontier.json')=='6e3ac5f233981476d29e25aa19c71ef406b36f90c4b7eb2609b57d816d8fc6ba'
    assert sha(old/'frontier-v3.json')=='8d39837d98e01eb9ecd3102f8541e82f610f1d8933be179b9b6fc1dfbbbc78d9'
    j=json.loads((old/'frontier.json').read_bytes())
    p=json.loads((old/'frontier-v3.json').read_bytes())
    x=j['scenarios']['fast']['policies']['screen']['years'][-1]
    out=j['scenarios']['adverse']['policies']
    assert [x[k] for k in ('demand','attempted','accepted')]==[10000000,700,686]
    assert out['static']['pv']>0>out['expand']['pv']
    losses=[]
    w=D(j['v3']['net_cents']['weightFirstDecimal'])
    for case in p['challenge']:
        v=list(map(D,case['net_cents']))
        r=[(max(v)-x)/(max(v)-min(v) or D(1)) for x in v]
        losses.append((r[5],w*r[5]+(1-w)*r[23]))
    sizes=[round(float(max(k)),6) for k in zip(*losses)]
    assert sizes==[0.052087,0.52161]
    return sizes

def verify_path(p):
    tape=p['tape']
    assert len(tape)==8
    for z in tape:
        assert sum(z[k] for k in ('wage','materials_unit','power_unit','qa','remedy','fee'))==z['cost']
        assert z['royalty']==z['price']//10
        if z['orders']:
            assert z['rights'] and z['independent'] and z['customer']-z['price']>z['alternative']
            assert z['demand']>=z['orders']
    def traverse(t,orders,builds,mask,trace=None):
        if t==8:
            net=sum(o['collected']-o['license']-o['out']-o['investment']-60 for o in orders)
            if trace is not None:
                u=p['outcomes'][trace]
                assert u['net']==net and u['builds']==len(builds)
                for name,field in [('capex','investment'),('collections','collected'),('costs','out'),
                                   ('attempted','tried'),('passed','passed'),('settled','paid'),
                                   ('customer_gain','benefit'),('royalty','license'),('review','review'),('service','fee')]:
                    assert sum(o[field] for o in orders)==u[name]
            return net,-mask
        z=tape[t]
        liquid=1600+sum(o['collected']-o['license'] for o in orders if o['due']<=t)
        spent=60*(t+1)+sum(o['out']+o['investment'] for o in orders)
        locked=60*(7-t)
        available=liquid-spent-locked
        assert available>=0
        installed=10*(1+sum(when<=t for when in builds))
        booked=10*(len(builds)+1)
        cap=min(installed,z['compute'],z['energy'],z['orders'])
        unit=z['cost']
        cash=liquid-spent
        prof=((z['price']-z['royalty'])*(100-z['contest'])*z['quality']-10000*unit)//10000
        n=0
        if prof>0 and z['lag']<=7-t:
            n=max(i for i in range(cap+1) if i*unit<=available)
        passed=n*z['quality']//100
        paid=passed*(100-z['contest'])//100
        cash-=n*unit
        incoming=sum(o['collected']-o['license'] for o in orders if o['due']==t)
        eligible=(min(z['energy'],z['compute'],z['orders'])>booked and
                  z['sites']>len(builds) and z['staff'] and z['materials'] and
                  t+z['lead']+z['lag']<8 and prof>=1 and cash-z['build']>=max(1600,locked))
        possibilities=[False,True] if eligible else [False]
        gross=incoming-60-n*unit
        margins=orders[-2:] if trace=='trailing' else []
        conservative=min([prof]+[o['profit'] for o in margins])
        units=min([10]+[min(x[k] for k in ('compute','energy','orders'))-booked
                           for x in tape[t-len(margins):t+1]])
        rule={'static':False,'fixed90':gross*9//10>=z['build'],'fixed100':gross>=z['build'],
              'capacity':gross>=z['build'] and n==installed and cash-z['build']-locked>=60+n*unit,
              'payback':(8-t-z['lag']-z['lead'])*units*prof>z['build'],
              'trailing':(8-t-z['lag']-z['lead'])*max(0,units)*conservative>z['build'],
              'oracle':bool(p['bestMask']>>t&1)}
        scores=[]
        for purchase in possibilities:
            if trace is not None and purchase!=bool(rule[trace] and eligible):continue
            cost=z['build']*purchase
            assert cash-cost>=locked
            if trace is not None:
                assert p['outcomes'][trace]['log'][t]==[installed,n,passed,paid,incoming,n*unit,cost,cash-cost,locked]
            receipt=dict(tried=n,passed=passed,paid=paid,due=t+z['lag'],profit=prof,
                         fee=n*z['fee']+60,review=n*z['qa'],collected=paid*z['price'],
                         out=unit*n,investment=cost,license=paid*z['royalty'],
                         benefit=paid*(z['customer']-z['price']-z['alternative']))
            scores.append(traverse(t+1,orders+[receipt],builds+([t+z['lead']] if purchase else []),mask+purchase*2**t,trace))
        return max(scores)
    exact=traverse(0,[],[],0)
    assert exact==(p['outcomes']['oracle']['net'],-p['bestMask'])
    for name in p['outcomes']:assert traverse(0,[],[],0,name)[0]<=exact[0]

def verify_games(series,ref):
    weights=[D(1)]*27
    history=[]
    mix=D(834288608380904928587121732536)/D(2043879107121616840654949814637)
    mix2=D(2357288667783546596442121680650)/D(8403194488513327568456559280457)
    totals=Counter()
    for t,episode in enumerate(series):
        scores=[]
        for net,build,after,unpaid,digest in episode['outcomes']:
            assert after==net-build and min(build,unpaid)>=0 and len(digest)==64
            scores.append(after-unpaid)
        regret=[D(max(scores)-x)/D(max(scores)-min(scores) or 1) for x in scores]
        v={f'fixedExpert{i}':x for i,x in enumerate(regret)}
        v['netMix']=mix*regret[5]+(1-mix)*regret[23]
        v['afterMix']=mix2*regret[5]+(1-mix2)*regret[23]
        v['update']=sum(x*y for x,y in zip(weights,regret))/sum(weights)
        v['yesterday']=regret[history[-1].index(min(history[-1])) if history else 5]
        for k,x in v.items():
            assert round(float(x),8)==ref['summary'][k]['losses'][t]
            totals[k]+=x
        weights=[x*(D(2)-y) for x,y in zip(weights,regret)]
        history.append(regret)
    for k,x in totals.items():assert round(float(x),8)==ref['summary'][k]['total']
    assert ref['bestFixed']==min(range(27),key=lambda i:totals[f'fixedExpert{i}'])
    assert all(abs(max(v['losses'])-v['max'])<1e-7 for v in ref['summary'].values())

def main():
    for f in ('freeze.sha256','extension.sha256'):
        for row in (HERE/f).read_text().splitlines():
            h,n=row.split()
            assert sha(HERE/n)==h
    j=load('results.json')
    v=load('v3.json')['rows']
    assert len(v)==24 and all(len(e['outcomes'])==27 for e in v)
    verify_games(v,j['originalOrder'])
    verify_games(v[::-1],j['reverseOrder'])
    assert j['overheadShortfalls']==sum(cell[3]>0 for x in v for cell in x['outcomes'])
    decisive=[]
    for label,cohort in [('physical',load('market.json')['rows']),('extension',load('extension.json'))]:
        assert len(cohort)==96
        for p in cohort:verify_path(p)
        for name in cohort[0]['outcomes']:
            ys=[p['outcomes'][name] for p in cohort]
            summary=j[label][name]
            assert summary['total']==sum(y['net'] for y in ys)
            assert summary['hits']==sum(x['outcomes']['oracle']['net']==y['net'] for x,y in zip(cohort,ys))
            assert summary['worstGap']==max(x['outcomes']['oracle']['net']-y['net'] for x,y in zip(cohort,ys))
        for p in cohort:
            y=p['outcomes']
            if y['fixed90']['net']!=y['payback']['net']:
                decisive.append([label,p['index'],p['regime'],y['fixed90']['net'],y['payback']['net'],y['oracle']['net']])
    return dict(markets=192,selected_traces=192*7,decision_masks=192*256,transfer_cells=24*27,
                transfer_orders=2,contrasts=decisive,claims='independent algorithms, one administration, no operation')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv)==2:prior(Path(sys.argv[1]))
    print(json.dumps(main(),indent=2))
