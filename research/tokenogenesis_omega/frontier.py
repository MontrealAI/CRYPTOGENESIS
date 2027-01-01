"""Research-only, no network, no keys. Python 3.10+. python3 frontier.py > frontier.json"""
from fractions import Fraction as F
from itertools import product
import hashlib
import json
import sys
from pathlib import Path

PIN = 'ee2d08580578eef0b6042d8393e8376df99952f6'
SOURCES = {
    'enterprise/frontier.py':'037d51b8e56d5399446b8416e983823af4692fcb84ea129f930cd2d2a686bcb4',
    'commercial/terms_exact_v2.py':'1effcefceca21356642be0db14b7f3a381f887b816c45f050ef2293503162478',
    'commercial/ledger.py':'978b69f210de19302beb702c89ac2b6aa54d12ceb83520df5f36a83da384c7e6',
    'campaign/frontier-economic-capture-20261129/capital-release/README.md':'be0e6a17ede89ded38302c66ad751966e9dfc1111ea6dc1db90eabf2d7cd9cb3',
}
EARTH = 128_000_000_000_000
STOCK = 15_000_000_000_000_000
# Ordered world output multiples, price, cost per attempt, independent quality,
# competition divisor on market reach, lead time, investment cost.
PATHS = {
    'fast': ([1,2,8,100,1000,10000,100000,1000000],
             [80,60,44,32,24,18,13,10],[24,14,9,5,3,2,2,1],
             [80,81,82,83,84,85,86,87],[1,2,4,8,16,32,64,128],2,1200),
    'slow': ([1,1,1,2,2,3,4,5],
             [80,78,74,70,66,62,58,54],[24,23,22,20,18,16,14,12],
             [80,81,82,83,84,85,86,87],[1,1,1,2,2,2,3,3],3,1200),
    'stalled': ([1]*8,[80]*8,[24]*8,[80]*8,[1,1,2,2,3,3,4,4],3,1200),
    'adverse': ([1,2,4,20,40,200,1000,3000],
                [80,32,11,7,5,4,3,2],[24,18,15,12,10,9,8,7],
                [80,72,60,45,28,24,22,20],[1,4,8,16,32,64,128,256],4,2400),
}
RULES = ('static','expand','screen')

def source_gate(hypothesis, free, stopped):
    # Projection of enterprise/frontier.py 142,155,158 on valid micro-unit inputs.
    return hypothesis > 25_000_000 and free >= 25_000_000 and not stopped

def envelope(accuracy=80, fee=4, free=29, stopped=False, rights=True, independent=True):
    if not (0 <= accuracy <= 100 and fee >= 0 and free >= 0):
        raise ValueError('invalid assumptions')
    if stopped or not rights or free < 25:
        return {'status':'HOLD','action':'skip'}
    # Regret against knowing the state. Nature may pick accuracy in [a,1] in each state.
    v = {'skip':(F(0),F(35)), 'direct':(F(25),F(0))}
    if independent and free >= 25+fee:
        for lo,hi in product((0,1),repeat=2):
            risks = []
            for truth, loss in enumerate([25,35]):
                risks.append(fee + loss*max(
                    p*abs((lo,hi)[truth]-truth)+(1-p)*abs((hi,lo)[truth]-truth)
                    for p in [F(accuracy,100), F(1)]))
            v[f'review{lo}{hi}'] = tuple(risks)
    opt = min(v, key=lambda k:max(v[k]))
    # Controller can choose either action before nature responds. Since all nontrivial
    # review options except follow are dominated, pair intersections suffice.
    best = max(v[opt])
    mix = (opt, opt, F(1))
    for i,j in product(v, repeat=2):
        a,b = v[i]; c,d = v[j]
        if a-b == c-d:
            continue
        t = (d-c)/(a-b+d-c)
        if 0 <= t <= 1 and t*a+(1-t)*c < best:
            best = t*a+(1-t)*c
            mix = (i,j,t)
    return {'status':'model only','action':opt, 'maxRegret':str(max(v[opt])),
            'stateRegrets':{k:list(map(str,r)) for k,r in v.items()},
            'mixedBound':str(best), 'mix':list(map(str,mix))}

def check_gate():
    n = 0
    for h,free,stop in product([0,24999999,25000000,25000001,30000000],
                               [0,24999999,25000000,25000001,29000000],[False, True]):
        admitted = source_gate(h,free,stop)
        assert admitted == (not stop and min(h-1,free) >= 25000000)
        n += 1
    return n

def simulate(name, rule, price_pct=100, reach_pct=100, lag=None, capex=None,
             rights=True, independent=True, outside=False):
    world,prices,costs,quality,competition,defaultlag,defaultcost = PATHS[name]
    lag = lag or defaultlag
    capex = capex or defaultcost
    opening = 3200
    cash, installed, builds, total = opening, 0, [], 0
    earned, npv, rows = 0, F(0), []
    for t in range(8):
        flow = EARTH*world[t]
        p = max(1,prices[t]*price_pct//100)
        reach = flow*reach_pct//(100*10**10*competition[t])
        orders = reach//p
        installed = sum(y <= t for y in builds)
        cap = 100*(1+installed)
        q = min(98,quality[t]+2*installed+min(4,total//250))
        cost = costs[t]
        # Pre-existing isolated support obligation. Pre-fund every remaining period.
        fixed = 150
        cash -= fixed
        available = cash - fixed*(7-t)
        assert available >= 0
        margin = q*(p-1-p//10)-100*cost
        attempts = min(cap,orders,available//cost) if (
            margin>0 and rights and independent and outside) else 0
        accepted = attempts*q//100
        gross = accepted*p
        royalties = accepted*(p//10)
        service = accepted
        operating = attempts*cost
        assert operating <= available and accepted <= attempts <= cap
        cash -= operating
        assert cash >= fixed*(7-t)
        # Matched, final simulated purchases. The service charge is used once.
        cash += gross-royalties-service
        before_build = gross-royalties-service-operating-fixed
        earned += before_build
        unserved = max(0,orders-100*(1+len(builds)))
        projected = min(100,unserved)*margin*(8-t-lag)
        policy = (rule=='expand' or (rule=='screen' and projected>100*capex)
                  or (type(rule) is int and bool(rule & (1<<t))))
        build = bool(policy and rights and independent and outside and
                     t+lag<8 and min(earned,cash-fixed*(7-t))>=capex)
        invest = capex*int(build)
        if build:
            builds.append(t+lag)
        earned -= invest
        cash -= invest
        total += accepted
        assert cash == opening+earned and cash >= fixed*(7-t)
        assert 0 <= gross <= reach <= flow
        net = before_build-invest
        npv += net * F(10,11)**(t+1)
        if t == 0:
            agiPV = F(0)
        if world[t]<10**6:
            agiPV = npv
        captured = min(F(STOCK),max(F(0),agiPV))
        rows.append(dict(year=t+1, annualFlow=str(flow), reach=reach, demand=orders,
                         price=p, capacity=cap, qualityPct=q, attempted=attempts, accepted=accepted,
                         collections=gross, operations=operating, license=royalties, security=fixed+service,
                         reinvested=invest, net=net, cash=cash, pv=round(float(npv),3),
                         annualNetShare=net/flow, annualGrossShare=gross/flow, networkServiceShare=service/flow,
                         pvShare=float(captured/STOCK), stockRemaining=str(round(STOCK-captured,3)),
                         annualRemaining=str(flow-gross)))
    return npv, rows

def compare(name, detail=False, **kw):
    def trial(policy):
        return simulate(name,policy,outside=True,**kw)
    plans = {p:trial(p) for p in RULES}
    lag = kw.get('lag',PATHS[name][-2])
    schedules = range(1 << (8-lag))
    mask, best = max(((m,trial(m)) for m in schedules),key=lambda pair:pair[1][0])
    assert all(best[0] >= v[0] for v in plans.values())
    if not detail:
        return [round(float(v[0]),3) for v in [*plans.values(),best]]
    plans['hindsight'] = best
    return {'schedules':len(schedules), 'oracleMask':mask,'policies':{
        k:dict(pv=round(float(v),3), gap=round(float(best[0]-v),3),
               **{f:sum(r[f] for r in rows) for f in [
                    'accepted','collections','operations','license','security','reinvested','net']},
               years=rows)
        for k,(v,rows) in plans.items()}}

V3_PATH = Path(__file__).with_name('frontier-v3.json')
V3_HASH = '9c5f57eaf37e8c23cc0cb5d1ecdb345dbad153561e589d9200aefc0e611a8d08'

def extract_v3(path):
    raw = Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == V3_HASH
    rows = json.loads(raw)['observations']
    policies = list(dict.fromkeys((r['policy'],r['reinvest_bps'],r['runway_months']) for r in rows))
    scenarios = list(dict.fromkeys(r['scenario'] for r in rows))
    assert (len(rows),len(policies),len(scenarios))==(270,27,10)
    compact = {}
    for k in ['net_cents','after_reinvestment_net_cents']:
        for r,(s,p) in zip(rows,product(scenarios,policies)):
            assert (s,*p)==(r['scenario'],r['policy'],r['reinvest_bps'],r['runway_months'])
            assert r['net_cents']-r['reinvested_cents']==r['after_reinvestment_net_cents']
        compact[k]=[[str(row[k]) for row in rows[i:i+27]] for i in range(0,270,27)]
    return json.dumps(dict(commit='a8fa509cda1db7a8cfad606dd8ddb9fe7c7aa367',sha256=V3_HASH,
                           scenarios=scenarios,policies=policies,challenge=holdout(Path(path).parent),**compact),separators=(',',':'))+'\n'

def certify_v3(field):
    raw = V3_PATH.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == '8d39837d98e01eb9ecd3102f8541e82f610f1d8933be179b9b6fc1dfbbbc78d9'
    table = json.loads(raw)
    regrets = []
    for row in table[field]:
        values = list(map(int,row))
        span = max(values)-min(values)
        regrets.append([F(max(values)-x,span or 1) for x in values])
    # Certificate supports proposed by exploratory optimization, then proved exactly.
    i,j = 5,23
    r,s = 8,9
    a,b = regrets[r][i],regrets[r][j]
    c,d = regrets[s][i],regrets[s][j]
    pivot = a-b-c+d
    p, q = (d-b)/pivot, (d-c)/pivot
    assert 0 <= p <= 1 and 0 <= q <= 1
    loss = [p*row[i]+(1-p)*row[j] for row in regrets]
    lower = [q*x+(1-q)*y for x,y in zip(regrets[r],regrets[s])]
    upper = max(loss)
    assert upper == min(lower) and lower[i]==lower[j] and loss[r]==loss[s]
    worst = [max(col) for col in zip(*regrets)]
    pure = min(worst)
    assert worst[j]==pure and upper < pure
    return dict(policies=[table['policies'][k] for k in (i,j)], scenarios=[table['scenarios'][k] for k in (r,s)],
                weightFirst=str(p), weightFirstDecimal=float(p), dualWeightFirst=str(q),
                optimalRegret=str(upper), optimum=float(upper), bestPure=float(pure),
                reduction=float(1-upper/pure), byScenario=list(map(float,loss)),
                revealedDraw=float(p*worst[i]+(1-p)*worst[j]), dualGap=0)


def holdout(folder):
    # Optional, only if directed to the pinned public V3 source folder.
    from dataclasses import replace
    import importlib.util
    path = Path(folder)/'chronos_policy_lab.py'
    assert hashlib.sha256(path.read_bytes()).hexdigest() == '1efb45ab210e01188b9d9d9efad2d7df656e902f6ba2d9fe3d7819994763b49c'
    spec = importlib.util.spec_from_file_location('v3_omega_local',path)
    v3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v3)
    policies = json.loads(V3_PATH.read_bytes())['policies']
    rows = []
    for start,end in [(3,18),(24,60),(48,120)]:
        for label,changes in [
            ('base',{}),('margin',dict(price_scale_bps=5000,cost_scale_bps=15000)),
            ('plant',dict(physical_scale_bps=100,sov_turnover_bps=9000)),
            ('delay',dict(stress=True,qualification_hold_months=3,evidence_scale_bps=8000))]:
            case = replace(v3.CASES[0],agi_month=start,asi_month=end,months=72,**changes)
            before, after = [], []
            for pol,bps,months in policies:
                results = v3.simulate(replace(case,policy=pol,reinvest_bps=bps,runway_months=months))
                assert results['modeled_sov_supply_atoms']==10**18
                assert all(row['cash_close']>=0 for row in results['rows'])
                final = results['rows'][-1]['cumulative']
                before.append(str(final['qualified_net_cents']))
                after.append(str(final['qualified_net_cents']-final['reinvestment_cents']))
            rows.append(dict(start=start,end=end,regime=label,net_cents=before,after_reinvestment_net_cents=after))
    return rows

def freeze_test(field):
    p=F(certify_v3(field)['weightFirst'])
    outcomes=[]
    for row in json.loads(V3_PATH.read_bytes())['challenge']:
        values=list(map(int,row[field]))
        span=max(values)-min(values)
        regret=[F(max(values)-x,span or 1) for x in values]
        outcomes.append([float(regret[23]),float(p*regret[5]+(1-p)*regret[23])])
    assert len(outcomes)==12
    return dict(pureMax=max(x[0] for x in outcomes),mixedMax=max(x[1] for x in outcomes),pureThenMixed=outcomes)

def run():
    decision = {'sourceGateGrid':check_gate(),'base':envelope(),'coin':envelope(50),
                'expensive':envelope(fee=20,free=45),'conflict':envelope(independent=False),
                'thinCash':envelope(free=28),'stop':envelope(stopped=True),
                'noRights':envelope(rights=False),'controlledFollowRegret':max(map(int,envelope(0)['stateRegrets']['review01']))}
    assert decision['base']['action']=='review01' and F(decision['base']['maxRegret'])<25
    assert F(decision['coin']['mixedBound']) < F(decision['coin']['maxRegret'])
    for key in ['expensive','conflict','thinCash']:
        assert decision[key]['action']=='direct'
    for key in ['stop','noRights']:
        assert decision[key]['action']=='skip'
    for flags in [dict(outside=False),dict(outside=True,rights=False),
                  dict(outside=True,independent=False)]:
        v, rows = simulate('fast','expand',**flags)
        assert all(r['collections']==r['accepted']==r['reinvested']==0 for r in rows)
    scenarios = {k:compare(k,True) for k in PATHS}
    grid = [[p,r,l,c,*compare('fast',price_pct=p,reach_pct=r,lag=l,capex=c)]
            for p,r,l,c in product([25,100,400],[1,100,10000],[1,3,6],[300,1200,4800])]
    assert len(grid)==81
    return {'network':'SIM-OMEGA-FRONTIER-01','units':'simulated USD equivalents only',
            'sources':{'flywheel':PIN,'sha256':SOURCES},'earthV3':EARTH,'agiStock':str(STOCK),
            'decision':decision,'challenge':{k:freeze_test(k) for k in ['net_cents','after_reinvestment_net_cents']},'v3':{k:certify_v3(k) for k in ['net_cents','after_reinvestment_net_cents']},'scenarios':scenarios,
            'sensitivity':{'columns':['pricePct','reachPct','lag','capex',*RULES,'hindsight'],'rows':grid},
            'formal':'HOLD','commercial':'NOT RUN'}

if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions must be enabled')
    if len(sys.argv)>1 and sys.argv[1]=='--check-v3':
        assert extract_v3(sys.argv[2]) == V3_PATH.read_text()
    elif len(sys.argv)>1:
        for path,want in SOURCES.items():
            assert hashlib.sha256((Path(sys.argv[1])/path).read_bytes()).hexdigest()==want, path
    print(json.dumps(run(),separators=(',',':'),allow_nan=False))
