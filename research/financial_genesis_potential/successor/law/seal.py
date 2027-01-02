"""Distinct prior and seal. Isolated valueless TEST, no installation or real keys.
Governance profiles are conditional fixtures under one controller. See README.
"""
from pathlib import Path
import hashlib,json,sys,zipfile,tempfile
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
here=Path(__file__).resolve().parent
base=here.parent/'base'
sys.path.insert(0,str(base/'protocol'))
from rehearse import (L,canonical,loads,crypto,Lab,terms,delivery,settle,approval,first,EXEC,BORDER,GORDER,
 VERIFY,GS,VS,RS,WS,ALTERNATES,OWNERS,ROLES,CAP,OPEN,newstate,reconcile,Potential,message,require,digest,
 genesis,profile,record,reqbody,sign_one)
h=lambda b:hashlib.sha256(b).hexdigest()
draft=['3e70c2b77367a4502cdfbb4af7a2ea78facebb601e4e748e73645cc953c24063',
'ffedfaeffe76c80df2a8651781e16c90b5b4fca0a59bf450a77248a20124185f',
'729fd9a1bf40c231a3c251d104a4edffb8d8124d4a950be6d0c75e69e02d22e2',
'769d2843e68682bbdf833a004c065003f803929e0aad73ea69b8bc6e10ec7155']
profiles={'zero-A':0,'zero-B':0,'partial':2,'ordinary':4}
def votes(label):
    return GS[:3] if profiles[label]==4 else ['B']
def parties(label):
    return ALTERNATES+OWNERS+VS+WS+['F','Operator']+RS[:3]+votes(label)
def prior(label,pub):
    # Seats accepted in a partial roster have no collective vote.
    n=profiles[label]
    orders={r:terms(r) for r in ('SEC','ECO','TR','AB')}
    return dict(experiment=label,edition=draft,kind='admitted-TEST-fixture-predecessor',sequence=0,
      open=False,real=False,authorizedOnce=True,rule=profile(),source=h(Path(__file__).read_bytes()),
      members=pub,accepted=GS[:n],reviewRequired=3,threshold=3,activeG=n==4,
      record=[dict(personal='Owner',units=OPEN,custody='Owner',alternate='AlternateOwner')]+[
       dict(purpose=p,issued=0,limit=CAP[p]) for p in CAP],
      component='G' if n==4 else 'B',activeB=n!=4,through=0 if n==4 else 12,amendmentClasses=[],
      direct={r:dict(order=digest('order',t),maxNative=t['winner']['atoms'],payer=t['payer'],
              recipient=t['payee'],escrow=t['escrow'],fee=t['fee'],purpose=t['purpose']) for r,t in orders.items()},
      Bscope=[] if n==4 else ['fixed-opening','direct-mandate','delivery','settlement'],
      classes=['fixed-terms-only'],externalCosts='simulated-only',recovery='preaccepted-same-holder',
      retire='earliest expiry, termination or G',notice='synthetic-uncontested',
      readiness='prior acceptance plus four confirmed seats under independent fixture review',
      activeFounder=True,dispute=False,sideBenefits=[],reviewExclusions=['F','B','Owner'],
      valuation=False,conversion=False,newOriginOnly=True,operatorsIndependent=False)
def seal(label,pub,pin):
    return dict(profile=label,predecessor=pin,sequence=1,activation=False,units='TEST',
       genesis=genesis(pub),approvedAt=1,control='fixture-only',
       terms=profile(),roles={r:pub[r] for r in ROLES},assent=sorted(parties(label)))
def openingcheck(det,proposal,label,trusted,consumed):
    require(not consumed,'ALREADY_USED')
    require(label in profiles,'PROFILE')
    L._object(det,{'prior','signatures'})
    b=det['prior']
    k=profiles[label]
    require(b['experiment']==label and b['edition']==draft,'BINDING')
    require(not b['open'] and b['authorizedOnce'] is True and b['sequence']==0,'SELF-SEAL')
    require(not b['real'] and not b['conversion'] and not proposal['activation'],'REAL')
    require(not b['dispute'] and b['activeFounder'] and not b['sideBenefits'],'CONFLICT')
    require(b['component']==('G' if k==4 else 'B') and b['activeG']==(k==4),'ROUTE')
    require((k==4 and b['activeB'] is False) or (k<4 and b['activeB'] and b['through']>=1),'EXPIRED')
    pub=b['members']
    require(set(pub)==set(OWNERS+VS+ROLES),'MEMBERS')
    original=prior(label,pub)
    require(canonical(b['record'])==canonical(original['record']),'ALLOCATION')
    require(canonical(b['direct'])==canonical(original['direct']),'MANDATE')
    require(canonical(b)==canonical(original),'PRIOR')
    require(set(det['signatures'])==set(WS+RS[:3]+GS[:k]),'PREDECESSOR-CONSENT')
    pin=digest('preseal-instrument',b)
    require(pin==trusted==proposal['predecessor'],'PIN')
    require(canonical(proposal)==canonical(seal(label,pub,pin)),'SEAL')
    return pub
class TestOpening(Potential):
    def __init__(self,det,request,label,trusted,c,consumed=False):
        L._object(request,{'seal','signatures'})
        x=deepcopy(request['seal'])
        pub=openingcheck(det,x,label,trusted,consumed)
        L.Ledger.__init__(self,x['genesis'],c)
        self.public=deepcopy(pub)
        used=set()
        for r,pol in self.public.items():
            self._policy(pol,self._state['retired_families'],1,admitted=L.PQ_ONLY_ALGORITHMS)
            self._unique_genesis_keys(pol,used)
        self._check(det['signatures'],'prior',det['prior'],list(WS+RS[:3]+GS[:profiles[label]]))
        self._check(request['signatures'],'opening',x,parties(label))
        self._chain_id=self._tip=digest('governed-TEST',x)
        m=self._state['potential']=newstate()
        if profiles[label]==4:
            m.update(phase='G',roster=GS.copy())
        self._state['fixedOpening']=dict(prior=trusted,accepted=GS[:profiles[label]],consumed=True)
        reconcile(self._state)
    def _apply(self,state,item,h):
        m=state['potential']
        b=item['body']
        # A pre-admitted set of orders. Zero and illegitimate purpose substitutions are refused.
        if b.get('action')=='reserve':
            require(b['payload']['ref'] in ('SEC','ECO','TR','AB'),'OUTSIDE-SCOPE')
        super()._apply(state,item,h)
        if b.get('action')=='first-G':state['fixedOpening']['accepted']=GS.copy()
def prove_bad(det,req,label,pin,c):
    fail={}
    def deny(name,why,modify):
        d=deepcopy(det);s=deepcopy(req)
        modify(d['prior'],s['seal'],s['signatures'],d['signatures'])
        try:TestOpening(d,s,label,pin,c,consumed=name=='repeat')
        except L.LedgerError as e:
            require(str(e)==why,(name,str(e),why));fail[name]=why
        else:raise ValueError('accepted '+name)
    def setp(k,v):
        return lambda p,s,a,b:p.update({k:v})
    deny('repeat','ALREADY_USED',setp('open',False))
    deny('self approval','SELF-SEAL',setp('authorizedOnce',False))
    deny('different edition','BINDING',setp('edition',draft[:-1]))
    deny('activation','REAL',setp('real',True))
    deny('conversion','REAL',setp('conversion',True))
    deny('disputed holder','CONFLICT',setp('dispute',True))
    deny('side benefit','CONFLICT',setp('sideBenefits',['private']))
    deny('missing witness','PREDECESSOR-CONSENT',lambda p,s,a,b:b.pop('W1'))
    deny('route change','ROUTE',setp('component','B' if profiles[label]==4 else 'G'))
    deny('expired or revived B','EXPIRED',setp('activeB',profiles[label]==4))
    if profiles[label]!=4:deny('expiry boundary','EXPIRED',setp('through',0))
    deny('institutional interest','ALLOCATION',lambda p,s,a,b:p['record'][0].update(pledged=True))
    deny('recipient','ALLOCATION',lambda p,s,a,b:p['record'][0].update(personal='Operator'))
    deny('title','ALLOCATION',lambda p,s,a,b:p['record'][0].update(custody='B'))
    deny('wallet','ALLOCATION',lambda p,s,a,b:p['record'][1].update(wallet='Owner'))
    deny('full issuance','ALLOCATION',lambda p,s,a,b:p['record'][2].update(issued=CAP['SECURITY']))
    deny('missing entry','ALLOCATION',lambda p,s,a,b:p['record'].pop())
    deny('over budget','MANDATE',lambda p,s,a,b:p['direct']['AB'].update(maxNative=10000001))
    deny('fictitious amendment','PRIOR',setp('amendmentClasses',['D']))
    deny('other prior','PIN',lambda p,s,a,b:s.update(predecessor='other'))
    deny('wrong asset','SEAL',lambda p,s,a,b:s.update(units='SOV'))
    deny('false treasury','SEAL',lambda p,s,a,b:s['genesis']['accounts'].update(TREASURY={}))
    for r in ['Owner','AlternateOwner','Operator','F','V4','R3',votes(label)[-1]]:
        deny('missing '+r,'missing distinct approval',lambda p,s,a,b:a.pop(r))
    other='B' if profiles[label]==4 else 'G1'
    deny('unadmitted vote','unrecognized or stale role',lambda p,s,a,b:a.update({other:a['F']}))
    deny('self review','missing distinct approval',lambda p,s,a,b:a.pop('R2'))
    return fail
def future(label):
    # Match the same service scope. Two distinct G reapprovals are required only after retiring B.
    ordinary=profiles[label]==4
    author=GORDER if ordinary else BORDER
    for ref in ['SEC','ECO','AB','TR']:
        yield 'reserve',terms(ref),author
        yield 'earn',delivery(ref),VERIFY
        if ref in ('SEC','ECO'):yield 'settle',settle(ref),EXEC
        if ref=='SEC':yield 'transfer',('Supplier','Buyer',2000),[]
    if not ordinary:yield 'first-G',first(),['F']+GS+EXEC
    for who in ['Owner','Buyer','Supplier']:
        yield 'restore-owner',who,EXEC+['Alternate'+who]
    for ref in ('TR','AB'):
        if not ordinary:yield 'reapprove',approval(ref),GORDER
        yield 'settle',settle(ref),EXEC
    yield 'transfer',('Supplier','Saver',111),[]
class Runner(Lab):
    def __init__(self,label):
        self.c=crypto()
        self.thread=ThreadPoolExecutor(max_workers=4)
        self.keys={r:[self.c.generate(a) for a in L.PQ_ONLY_ALGORITHMS] for r in OWNERS+VS+ROLES}
        self.pub={r:L.make_policy(keys) for r,keys in self.keys.items()}
        p=prior(label,self.pub)
        self.det={'prior':p,'signatures':self.sign(WS+RS[:3]+GS[:profiles[label]],message('prior',p))}
        self.pin=digest('preseal-instrument',p)
        # The separate record is created before the request. The independent keeper is simulated.
        self.stored=loads(canonical(self.det))
        x=seal(label,self.pub,self.pin)
        self.req={'seal':x,'signatures':self.sign(parties(label),message('opening',x))}
        self.l=TestOpening(self.stored,self.req,label,self.pin,self.c)
def create(out):
    out.mkdir(exist_ok=True)
    for label in profiles:
        y=Runner(label)
        d={'prior.json':y.stored,'request.json':y.req,'pin.json':dict(prior=y.pin,origin=y.l.chain_id)}
        rows=[record(y.l)]
        for a,v,roles in future(label):
            if a=='restore-owner':
                if v=='Owner':
                    for role in ('Owner','Buyer','Supplier'):del y.keys[role]
                alt='Alternate'+v
                old=v
                v=dict(owner=old,policy=dict(y.pub[alt],version=2),basis='prior-consent-same-holder-uncontested-fixture')
            item=y.act(a,v,roles) if a!='transfer' else y.transfer(*v)
            pkt=y.packet(item);y.l.commit(pkt)
            if a=='restore-owner':y.keys[old]=y.keys[alt]
            d[f'{y.l.height:02d}.json']=pkt;rows.append(record(y.l,item))
        y.thread.shutdown()
        d['index.json']=rows
        with zipfile.ZipFile(out/(label+'.zip'),'x',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            for name,obj in d.items():z.writestr(name,canonical(obj))
        print('recorded',label,len(rows)-1,flush=True)
def replay(out):
    result={};keysets=set();origins=set()
    c=crypto()
    for label in profiles:
        with zipfile.ZipFile(out/(label+'.zip')) as z:
            d={name:loads(z.read(name)) for name in z.namelist()}
            assert len(d)==len(z.namelist())
        det=d['prior.json'];req=d['request.json'];pin=d['pin.json']['prior']
        neg=prove_bad(det,req,label,pin,c)
        x=TestOpening(det,req,label,pin,c)
        assert x.chain_id==d['pin.json']['origin'] and x.chain_id not in origins
        origins.add(x.chain_id)
        keys={k for pol in x.public.values() for k in pol['keys'].values()}
        assert not (keys & keysets)
        keysets|=keys
        rows=d['index.json']
        assert len(rows)==1+len(list(future(label))) and len(d)==len(rows)+3 and rows[0]==record(x)
        for n,row in enumerate(rows[1:],1):
            pkt=d[f'{n:02d}.json']
            x.commit(pkt)
            assert record(x,pkt['block']['body']['transactions'][0])==row
        try:x.commit(d[f'{x.height:02d}.json'])
        except L.LedgerError:neg['duplicate block']='refused'
        else:raise ValueError('replay')
        assert x.state['potential']['issued']=={'FRONTIER':10000000,'SECURITY':4000,'ECOSYSTEM':3000,'TREASURY':2000}
        result[label]=dict(height=x.height,refusals=neg,final=rows[-1]['owners'],issued=x.state['potential']['issued'])
    assert all(v['final']==result['zero-A']['final'] for v in result.values())
    return result
if __name__=='__main__':
    if '--generate' in sys.argv:create(here/'histories')
    print(json.dumps(replay(here/'histories'),indent=2))
