"""Nonposting replay of the #449 update with actual modeled monthly inputs."""
import csv,gzip,hashlib,importlib.util,io,itertools,json,subprocess,sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'successor'
D=ROOT.parent/'research/data'
REV='c6defbd9ab74c35496886ab32f9d74345ca85c1f'

def module(path):
    spec=importlib.util.spec_from_file_location('public',SRC/path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def run():
    pins=(SRC/'selected.sha256').read_text().splitlines()
    assert len(pins)==13
    for line in pins:
        ref,path=line.split('  ')
        assert ref==hashlib.sha256((SRC/path).read_bytes()).hexdigest()
    rows=list(csv.DictReader((SRC/'register.csv').open()))
    states=Counter(r['successor'] for r in rows)
    assert states=={'PASS':22,'HOLD':10} and all(r['formal']=='HOLD' for r in rows)
    assert Counter(r['status'] for r in rows)=={'PASS':12,'FAIL':7,'HOLD':11,'NOT RUN':2}
    for cmd,out in [(['cover/duties.py'],'cover/duties.json'),(['order/paired.py','order/game.json'],'order/paired.json')]:
        blob=subprocess.check_output([sys.executable,'-B',*cmd],cwd=SRC)
        assert blob==(SRC/out).read_bytes()
    service=module('cover/contract.py')
    policy=module('capital/policy.py')
    providers=('P0','P1','P2','P3')
    keys=('o0','o1','o2','o3')
    initial=service.admit(104,40,True,'outside',providers,keys,8,8)
    assert service.protect(initial)==104 and service.admit(103,40,True,'outside',providers,keys,8,8) is None
    assert service.admit(104,40,True,'P1',providers,keys,8,8) is None
    count=0
    # Preserve earlier claims even when every audit spends its full approved cap.
    for verdict in itertools.product(('evidenced','contested','deficient'),repeat=4):
        for order in itertools.permutations(range(4)):
            state=initial
            for i in order:
                state=service.decide(state,keys[i],providers[i],'outside',verdict[i],8)
                assert state and state['cash']>=service.protect(state)>=40
                assert service.decide(state,keys[i],providers[i],'outside','evidenced',8) is None
            assert state['cash']==104-32-8*verdict.count('evidenced')
            assert service.protect(state)==40+8*verdict.count('contested')
            count+=1
    assert count==1944
    # Shadow a ten-output plant purchase. No double spending or change to simulation.
    stats=Counter()
    history=[]
    inputs=gzip.open(D/'fast.csv.gz','rt')
    for t,row in enumerate(csv.DictReader(inputs)):
        if t<1200:continue
        def k(a):return int(row[a])
        facts=dict(cash=k('opening')+k('alphaOperating'),earned=max(0,k('alphaOperating')),
                    protected=k('opex'),cost=150000,materials=k('factoryKg')//20,staff=k('robots'),sites=k('permit'),
                    energy=k('powerCap'),compute=k('compute')*k('intelligence')//2,orders=k('willing'),
                    slots=k('plantCap'),margin_floor=max(0,k('price')*k('quality')//10000-k('cost')),
                    life=min(60,max(0,12000-t-6)),stop=not bool(k('permit')))
        now=policy.decide('payback',facts,history)
        trailing=policy.decide('trailing',facts,history)
        assert not trailing or now
        stats['months']+=1
        stats['payback']+=int(now)
        stats['trailing']+=int(trailing)
        stats['orders_in_model']+=int(k('order_plants')>0)
        stats['orders_also_meeting_trailing_test']+=int(k('order_plants')>0 and trailing)
        if not k('permit'):assert not now
        history.append(facts)
        # Published aggregate acceptance does not prove real impact. Require external proof.
        if k('accepted'):
            entry={'id':row['first'],'rights':False,'accepted':True,'final':False,'unrelated':False,
                   'counterfactual':False,'criteria_frozen':False,'undisputed':True,
                   'buyer':'buyer','worker':'worker','reviewer':'reviewer','reproducer':'reproducer',
                   'gross':k('price'),'costs':k('cost'),'exposure':0,
                   'customer_value':k('rival'),'alternative_net':0}
            assert not policy.recognize(entry,set())['eligible']
            stats['unproved_external_credit_refused']+=1
    assert stats['months']==10800
    positive=dict(entry,rights=True,final=True,unrelated=True,counterfactual=True,criteria_frozen=True)
    assert policy.recognize(positive,set())['eligible']
    assert not policy.recognize(positive,{positive['id']})['eligible']
    assert not policy.recognize(dict(positive,worker='reviewer'),set())['eligible']
    c=json.loads((SRC/'cover/confirmation.json').read_bytes())
    assert all(sum(p['holds'].values())+p['count']==1152 for p in c['policies'].values())
    return dict(source=REV,scoped=states,protected_duty_permutations=count,prospective=stats,
                timing=json.loads((SRC/'order/paired.json').read_bytes()),duties=json.loads((SRC/'cover/duties.json').read_bytes())['grid'])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    result=json.dumps(run(),sort_keys=True,indent=2)+'\n'
    if '--write' in sys.argv:(ROOT/'successor-check.json').write_text(result)
    else:assert (ROOT/'successor-check.json').read_text()==result
    print(result)
