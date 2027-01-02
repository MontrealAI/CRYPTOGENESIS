"""Successor review, isolated valueless TEST only. No RPC, storage credentials or network."""
from copy import deepcopy
from terms import *

def reconcile(state):
    m=state['potential']
    escrow={}
    finalized={p:0 for p in CAP}
    locked={p:0 for p in CAP}
    for ref,claim in m['claims'].items():
        p=PURPOSE[ref]
        order=terms(ref,m['market'])
        require(order['winner'] and claim['terms']==digest('order',order),'terms changed')
        a=order['winner']['atoms']
        if ref=='RISK':
            require(not m['standDown'] and (not claim.get('shortfall') or
                 (claim['status']=='earned' and claim['blocked'])),'claim no longer protected')
        if claim['status']=='paid':
            require(claim['at']>claim['earned']>claim['opened'] and not claim['blocked'],'receipt missing')
            finalized[p]+=a
        elif claim['status'] in ['open','earned']:
            locked[p]+=a
            if order['escrow']: escrow[ref]=order['escrow']
        else:
            require(claim['status']=='cancelled' and not claim['earned'],'impaired earned claim')
    require(finalized==m['issued'] and locked==m['reserved'],'reconciliation failed')
    free={p:CAP[p]-finalized[p]-locked[p] for p in CAP}
    require(min(free.values())>=0,'purpose limit exceeded')
    require(escrow==m['escrow'],'escrow mismatch')
    for a in state['accounts'].values(): L._integer(a['balance'])
    gross=OPEN+sum(finalized.values())
    live=sum(a['balance'] for a in state['accounts'].values())+sum(escrow.values())
    require(gross==live+L._integer(m['destroyed']),'ownership out of balance')
    require(live+m['destroyed']+sum(locked.values())+sum(free.values())==10**18,'lifetime limit')
    return dict(live=live,escrow=sum(escrow.values()),issued=gross,destroyed=m['destroyed'],reserved=locked,available=free)

def newstate(mode):
    return dict(market=mode,standDown=None,phase='B',retired=0,roster=[],issued=dict.fromkeys(CAP,0),
      reserved=dict.fromkeys(CAP,0),claims={},escrow={},recovered={},progress=None,destroyed=0,revision=1)
def reqbody(ledger,action,data):
    return dict(kind=KIND,actor='protocol',origin=ledger.chain_id,parent=ledger.tip,height=ledger.height+1,
                action=action,payload=data)
def checkpoint(body):
    return dict(origin=body['chain_id'],height=body['height'],id=L.block_id(body),root=body['state_root'])

class Potential(L.Ledger):
    def __init__(self,seal,crypto):
        L._wire(seal)
        L._object(seal,{'body','approvals'})
        x=deepcopy(seal['body'])
        g=x['genesis']
        public={**g['validators'],**{n:v['policy'] for n,v in g['accounts'].items()},**x['roles']}
        mode=x['terms']['market']
        require(mode in MODES,'invalid market')
        require(set(public)==set(VS+OWNERS+ROLES) and canonical(x)==canonical(instrument(public,mode)),
                'opening terms unrecognized')
        super().__init__(g,crypto)
        self.public=deepcopy(public)
        seen=set()
        for r,pol in self.public.items():
            self._policy(pol,self._state['retired_families'],1,admitted=L.PQ_ONLY_ALGORITHMS)
            self._unique_genesis_keys(pol,seen)
        self._check(seal['approvals'],'seal',x,SEAL)
        self._chain_id=self._tip=digest('potential-origin',x)
        self._state['potential']=newstate(mode)
        reconcile(self._state)
    def fork(self,**kwargs):
        o=super().fork(**kwargs)
        o.public=deepcopy(self.public)
        return o
    def _potential_test_supply(self,candidate):
        m=candidate['potential']
        reconcile(candidate)
        return OPEN+sum(m['issued'].values())-m['destroyed']-sum(m['escrow'].values())
    def _check(self,approvals,domain,body,individuals,groups=()):
        L._object(approvals)
        signers=set(approvals); names=set(individuals)
        require(names<=signers,'missing distinct approval')
        for group,q in groups:
            require(q>0 and len(set(group)&signers)>=q,'quorum absent')
            names.update(group)
        require(not signers-names,'unrecognized or stale role')
        data=message(domain,body)
        for r,sig in approvals.items():
            self._authorize(self._state['accounts'][r]['policy'] if r in OWNERS else self.public[r],sig,data,self._state['retired_families'],all_keys=True)
    def _execute(self,transactions,height,**kwargs):
        require(type(transactions) is list and len(transactions)==1,'experiment admits one effect per block')
        try:
            return super()._execute(transactions,height,**kwargs)
        except (KeyError,TypeError,IndexError) as error:
            raise L.LedgerError('malformed TEST instruction') from error
    def commit(self,packet):
        L._object(packet,{'block','witnesses'})
        b=L._object(packet['block'],{'body','certificate'})
        L._object(b['body'],L._BLOCK_FIELDS)
        self._check(packet['witnesses'],'checkpoint',checkpoint(b['body']),[],[(WS,2)])
        return super().commit(b)
    def _apply(self,state,item,h):
        m=state['potential']
        if h>LIMIT and m['phase']=='B': self._end(m,h)
        b=item['body']
        if b['kind']=='transfer':
            return super()._apply(state,item,h)
        L._object(item,{'body','approvals'})
        require(canonical(b)==canonical(reqbody(self,b['action'],b['payload'])),'predecessor or field mismatch')
        a=b['action']; d=b['payload']
        phase=m['phase']
        roles=[]; groups=[]
        if a=='stand-down':
            require(not m['standDown'] and 'RISK' not in m['claims'],'decision already recorded')
            L._object(d,{'ref','evidence','certificate'})
            require(d['ref']=='RISK','incomplete screen')
            cert=authenticate(d,m['market'],h)
            require(not cert['new'],'not a failed test')
            roles=['Operator','Buyer','Supplier'];groups=[(RS,3)]
            m['standDown']=dict(at=h,reason=cert['reason'],decision=digest('stand-down',cert))
        elif a=='restore-owner':
            L._object(d,{'owner','policy','basis'})
            owner=d['owner']
            require(owner in OWNERS and owner not in m['recovered'] and
                d['basis']=='prior-consent-same-holder-uncontested-fixture','invalid ownership recovery')
            alternate='Alternate'+owner
            policy=deepcopy(self.public[alternate]);policy['version']=2
            require(canonical(d['policy'])==canonical(policy),'alternate differs from precommitment')
            roles=[alternate,'Operator'];groups=[(RS,3)]
            state['accounts'][owner]['policy']=policy
            m['recovered'][owner]=h
        elif a=='destroy':
            L._object(d,{'owner','amount','consent'})
            require(d['owner'] in OWNERS and d['consent']=='permanent-unencumbered-owner-only','bad destruction')
            acc=state['accounts'][d['owner']]
            acc['balance']-=L._integer(d['amount'],1,acc['balance'])
            acc['nonce']+=1
            m['destroyed']+=d['amount']
            roles=[d['owner']]
        elif a=='end-B':
            require(phase=='B' and d=={},'no active B')
            roles=['F'];self._end(m,h)
        elif a=='first-G':
            require(phase in ['B','gap'] and d==dict(roster=GS,readiness='verified-fixture-all-consent'),
                    'unqualified first G')
            roles=['F','Operator']+GS;groups=[(RS,3)]
            if phase=='B': self._end(m,h)
            m['phase']='G';m['roster']=GS.copy()
        elif a=='migrate':
            # Logical migration on the same ancestry only. No second Genesis.
            require(phase=='G' and m['revision']==1 and d==dict(schema='receipts-index-v2',
                    previous=self.state_commitment()),'wrong migration')
            roles=['F','Operator']+OWNERS;groups=[(RS,3),(GS,3)]
            m['revision']=2
        else:
            ref=d['ref']
            require(ref in PURPOSE,'unauthorized work')
            t=terms(ref,m['market']); p=t['purpose']; amount=t['winner']['atoms'] if t['winner'] else 0
            c=m['claims'].get(ref)
            if a in ('reserve','release','reapprove'):
                require(phase!='gap','authority gap')
                roles=['Operator','Supplier','Buyer','F'];groups=[(RS,3)]
                if phase=='B':roles+=['B']
                else:groups+=[(GS,3)]
            if a=='reserve':
                require(not c,'duplicate obligation')
                if ref=='RISK':
                    require(not m['standDown'],'negative decision closed')
                    cert=authenticate(d['publication'],m['market'],h)
                    require(cert['new']==amount>0 and cert['margin']>0,'necessity or coverage failed')
                else:
                    require(amount>0 and choose(d['menu'])==t['winner'],'necessity failed')
                require(canonical(d)==canonical(t),'not in complete independent procurement register')
                require(m['reserved'][p]+m['issued'][p]+amount<=CAP[p],'insufficient purpose capacity')
                m['claims'][ref]=dict(terms=digest('order',t),status='open',opened=h,phase=phase,
                  earned=0,at=0,blocked=0,permit=phase)
                m['reserved'][p]+=amount
                if t['escrow']:
                    payer=state['accounts'][t['payer']]
                    require(payer['balance']>=t['escrow'],'co-funding missing')
                    payer['balance']-=t['escrow']; payer['nonce']+=1
                    m['escrow'][ref]=t['escrow']
            else:
                require(c is not None and c['status'] in ['open','earned'],'absent or final obligation')
                if a=='release':
                    require(c['status']=='open' and not c['blocked'] and
                       d==dict(ref=ref,reason='mutual-no-performance-no-pending-effect'),'release refused')
                    m['reserved'][p]-=amount
                    state['accounts'][t['payer']]['balance']+=m['escrow'].pop(ref,0)
                    c.update(status='cancelled',at=h,permit='')
                elif a=='earn':
                    require(c['status']=='open' and canonical(d)==canonical(delivery(ref)),'performance unproved')
                    roles=['Supplier','Buyer'];groups=[(RS,3)]
                    c.update(status='earned',earned=h)
                elif a=='shortfall':
                    require(ref=='RISK' and c['status']=='earned' and not c['blocked'] and
                       canonical(d)==canonical(dict(ref=ref,unavailable=1,notice='both-parties-TEST',
                       remedy='article-10',priority='exclusive-first',arrears=amount,external='exclusive-F16')),
                       'invalid funding notice')
                    roles=['Operator'];c.update(blocked=h,shortfall=digest('arrears',d))
                elif a=='cure':
                    require(c.get('shortfall') and c['blocked'] and
                       canonical(d)==canonical(dict(ref=ref,notice=c['shortfall'],restored=1,through=self.tip,
                         external='exclusive-F16',authority='competent-disposition-TEST')),
                       'coverage not restored')
                    roles=['Operator','Supplier','Buyer'];groups=[(RS,3)]
                    c.update(blocked=0,proofOfCure=digest('restored',d));del c['shortfall']
                elif a=='discrepancy':
                    require(not c['blocked'] and d==dict(ref=ref,reason='prior-settlement-uncertain',
                          route='article-10',clearWhen='certified-reconciliation-and-competent-disposition'),
                          'invalid discrepancy')
                    # A verification stop on this effect, no adjudication or asset freeze.
                    roles=['Operator']
                    c['blocked']=h
                elif a=='reconcile':
                    require(c['blocked'] and not c.get('shortfall') and d==dict(ref=ref,decision='competent-disposition-fixture',
                         coveredThrough=self.tip),'discrepancy remains')
                    roles=['Supplier','Buyer','Operator'];groups=[(RS,3)]
                    c['blocked']=0
                elif a=='reapprove':
                    require(phase=='G' and not c['permit'] and not c['blocked'] and
                       d==dict(ref=ref,original=c['terms']),'new authorization inapplicable')
                    c['permit']=phase
                elif a=='settle':
                    require(phase!='gap' and c['permit']==phase,'permission no longer effective')
                    require(c['status']=='earned' and not c['blocked'] and not c.get('shortfall') and
                            c['terms']==digest('order',t) and m['reserved'][p]>=amount and
                            m['escrow'].get(ref,0)==t['escrow'] and
                            d==dict(ref=ref,effect=t['effect'],original=c['terms']),'settlement refused')
                    # Admission, acceptance and exact consent already bound at reserve/reapproval.
                    roles=['Operator'];groups=[(RS,3)]
                    m['reserved'][p]-=amount;m['issued'][p]+=amount
                    state['accounts'][t['payee']]['balance']+=amount+m['escrow'].pop(ref,0)
                    c.update(status='paid',at=h,permit='')
                elif a=='measure':
                    require(ref=='AB' and c['status']=='earned' and not c['blocked'] and
                         m['progress'] is None and canonical(d)==canonical(measure(ref)),'unproved benchmark')
                    groups=[(RS,3)]
                    m['progress']=deepcopy(d)
                else:
                    raise L.LedgerError('unrecognized operation')
        self._check(item['approvals'],'act',b,roles,groups)
        if m['revision']==2:
            m['settlements']={terms(ref)['effect']:c['at'] for ref,c in m['claims'].items() if c['status']=='paid'}
    @staticmethod
    def _end(m,h):
        m.update(phase='gap',retired=h)
        for c in m['claims'].values():c['permit']=''
