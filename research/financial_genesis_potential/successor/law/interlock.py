"""One additional signed origin. Prior G, current monetary runtime and strict policy protections.
Run as a separate process. This is a separate opening adapter to the frozen native TEST implementation.
"""
from pathlib import Path
import sys,hashlib,json,zipfile,tempfile
if not __debug__:raise RuntimeError('assertions required')
here=Path(__file__).resolve().parent
native=here.parent/'native'
sys.path.insert(0,str(native))
from verify import readpins
from rehearse import *
from seal import draft, parties
from enumerate_book import confirm
from trial import short,cure
readpins()
def policy(pub):
    # The preconstituted profile replaces the founding status of the captured runtime, before construction.
    f=profile('common')
    return dict(f,activatedGovernors=GS,Bthrough=0,
       rule='Preconstituted G. Reserve only SEC and RISK. No B or self-enrollment. Synthetic coverage only.',
       admission=sha(Path(__file__).read_bytes()),documentPins=draft,
       authorized={r:digest('order',terms(r)) for r in ['SEC','RISK']},
       owners={r:dict(owner=r,custody=pub[r],alternate=pub['Alternate'+r]) for r in OWNERS},
       purposes={p:dict(cap=n,created=0,owner=None,wallet=None) for p,n in CAP.items()})
def before(pub):
    return dict(consumed=False,sequence=0,volume='TEST',financial=False,active='G',
        activeB=False,confirmed=GS,proposal=policy(pub),parties=pub,conflict=[],extensions=[],mandate='synthetic-predecessor')
def opened(pub,pin):
    return dict(genesis=genesis(pub),prior=pin,through='one-opening',release=False,sequence=1,
      terms=policy(pub),roles={r:pub[r] for r in ROLES})
class G(Potential):
    def __init__(self,det,seal,pin,c):
        L._object(det,{'record','approvals'});L._object(seal,{'body','approvals'})
        p=det['record'];pub=p['parties'];x=seal['body']
        require(canonical(p)==canonical(before(pub)) and set(pub)==set(VS+ROLES+OWNERS),'invalid prior authority')
        require(pin==digest('preconstituted-G',p) and canonical(x)==canonical(opened(pub,pin)),'invalid opening')
        L.Ledger.__init__(self,x['genesis'],c);self.public=deepcopy(pub)
        used=set()
        for rule in self.public.values():
            self._policy(rule,self._state['retired_families'],1,admitted=L.PQ_ONLY_ALGORITHMS)
            self._unique_genesis_keys(rule,used)
        self._check(det['approvals'],'prior-G',p,GS+RS[:3]+WS)
        self._check(seal['approvals'],'seal-G',x,parties('ordinary'))
        self._chain_id=self._tip=digest('isolated-G',x)
        m=newstate('common');m.update(phase='G',roster=GS.copy())
        self._state.update(potential=m,established=dict(prior=pin,opened=True))
        reconcile(self._state)
    def _apply(self,state,item,h):
        b=item['body']
        if b.get('action')=='reserve':require(b['payload']['ref'] in ('SEC','RISK'),'not admitted')
        super()._apply(state,item,h)
        require(state['potential']['phase']=='G','unauthorized route')
class LabG(Lab):
    def __init__(self):
        self.c=crypto()
        self.thread=ThreadPoolExecutor(max_workers=4)
        self.keys={r:[self.c.generate(a) for a in L.PQ_ONLY_ALGORITHMS] for r in OWNERS+VS+ROLES}
        self.pub={r:L.make_policy(keys) for r,keys in self.keys.items()}
        p=before(self.pub);self.pin=digest('preconstituted-G',p)
        self.det=dict(record=p,approvals=self.sign(GS+RS[:3]+WS,message('prior-G',p)))
        x=opened(self.pub,self.pin)
        self.seal=dict(body=x,approvals=self.sign(parties('ordinary'),message('seal-G',x)))
        self.l=G(self.det,self.seal,self.pin,self.c)
def experiment(f,create=False):
    if create:
        y=LabG();l=y.l;store=dict(prior=y.det,seal=y.seal,anchor=y.pin)
    else:
        with zipfile.ZipFile(f) as z:
            store={k:loads(z.read(k)) for k in z.namelist()};assert len(store)==len(z.namelist())
        l=G(store['prior'],store['seal'],store['anchor'],crypto())
    origin=l.chain_id
    # Independent small accounting path and a separate enumerator of economic opportunities.
    balances={k:0 for k in ('Owner','Buyer','Supplier','Carrier','Saver')};balances['Owner']=52200000000000000
    nominal=balances['Owner'];locked=0;escrow=0
    def account():
        r=record(l)
        assert balances==r['owners'] and nominal==r['live']==r['issued'] and escrow==r['escrow']
        assert sum(r['reserved'].values())==locked and sum(balances.values())+escrow==nominal
        assert nominal+locked+sum(r['available'].values())==10**18
        assert l.state['potential']['phase']=='G' and l.state['potential']['roster']==GS
        assert l.state['established']==dict(prior=store['anchor'],opened=True)
        assert set(l.state['accounts'])==set(OWNERS)
        for owner,expected in store['prior']['record']['proposal']['owners'].items():
            assert expected['custody']==l.state['accounts'][owner]['policy'] and expected['owner']==owner
            assert expected['alternate']==l.public['Alternate'+owner]
        assert all(q['wallet'] is None and q['owner'] is None for q in store['prior']['record']['proposal']['purposes'].values())
    account();refusals=[]
    def nextblock(a,d,sign,refuse=''):
        nonlocal locked,nominal,escrow
        k='denied-'+refuse if refuse else str(l.height+1)
        if create:
            if a=='transfer':tx=y.transfer(*d)
            elif a=='office':
                b=l.transaction('transfer','Owner',dict(to='Supplier',amount=1))
                tx=L.envelope(b,y.sign(['F'],L.tx_message(b))['F'])
            else:tx=y.act(a,d,sign)
            store[k]=tx if refuse else y.packet(tx)
        if refuse:
            prior=record(l)
            try:l.prepare_block([store[k]])
            except L.LedgerError as e:
                assert prior==record(l)
                refusals.append([refuse,str(e)]);return
            raise ValueError('accepted '+refuse)
        packet=store[k]
        tx,=packet['block']['body']['transactions'];msg=tx['body'];v=msg['payload']
        assert msg.get('action',msg['kind'])==a
        assert 'B' not in tx.get('approvals',{})
        if a=='transfer':
            assert msg['actor']==d[0] and v['to']==d[1] and v['amount']==d[2] and v['fee']==1
            balances[d[0]]-=d[2]+1;balances[d[1]]+=d[2];balances['Carrier']+=1
        else:
            assert canonical(d)==canonical(v) and set(tx['approvals'])==set(sign)
            if a=='reserve':
                assert digest('order',v)==store['seal']['body']['terms']['authorized'][v['ref']]
                if v['ref']=='RISK':
                    result=confirm(v['publication'],'common',canonical,digest);assert result['atoms']==1000000
                    locked+=1000000;escrow=1000;balances['Buyer']-=1000
                else:locked+=4000
            if a=='settle':
                amt=4000 if v['ref']=='SEC' else 1000000
                nominal+=amt;locked-=amt;balances['Supplier']+=amt+escrow;escrow=0
        l.commit(packet);account()
    nextblock('office',{},[],'office-is-not-personal-consent')
    nextblock('reserve',terms('SEC'),BORDER,'B-after-G')
    nextblock('reserve',terms('SEC'),GORDER[:-1],'two-G')
    nextblock('reserve',terms('AB'),GORDER,'outside-prior')
    nextblock('reserve',terms('SEC'),GORDER)
    nextblock('earn',delivery('SEC'),VERIFY)
    nextblock('settle',settle('SEC'),EXEC)
    nextblock('transfer',('Supplier','Buyer',2300),[])
    nextblock('reserve',terms('RISK'),GORDER)
    nextblock('earn',delivery('RISK'),VERIFY)
    nextblock('release',cancel('RISK'),GORDER,'earned-release')
    nextblock('shortfall',short(),['Operator'])
    nextblock('settle',settle('RISK'),EXEC,'blocked')
    nextblock('cure',cure(l),VERIFY+['Operator'])
    nextblock('settle',settle('RISK'),EXEC)
    nextblock('settle',settle('RISK'),EXEC,'second-settlement')
    assert l.height==9 and set(l.state['potential']['claims'])=={'SEC','RISK'}
    assert len(store)==3+l.height+len(refusals)
    if create:
        y.thread.shutdown()
        with zipfile.ZipFile(f,'x',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
            for k,v in store.items():z.writestr(k,canonical(v))
    return dict(origin=origin,head=l.tip,issued=nominal,personal=balances['Owner'],refusals=refusals,
        settlementCount=2,checkedBoundaries=l.height+1,final=balances,source=sha(Path(__file__).read_bytes()))
if __name__=='__main__':
    f=here/'constituted.zip';ref=here/'interlock.json'
    if '--record' in sys.argv:
        a=experiment(f,True);b=experiment(f);assert a==b and not ref.exists()
        ref.write_text(json.dumps(dict(b,history=sha(f.read_bytes())),indent=2)+'\n')
    expected=json.loads(ref.read_bytes());hashpin=expected.pop('history')
    if '--public' not in sys.argv:assert sha(f.read_bytes())==hashpin and experiment(f)==expected
    if '--fresh' in sys.argv or '--public' in sys.argv:
        with tempfile.TemporaryDirectory() as tmp:
            alt=Path(tmp)/'isolated.zip'
            a=experiment(alt,True);b=experiment(alt);assert a==b
            for k in ['origin','head']:assert a.pop(k)!=expected.pop(k)
            assert a==expected
    print('Prior G, signed common-basis authorization and owner protections verified on 9 isolated TEST blocks.')
