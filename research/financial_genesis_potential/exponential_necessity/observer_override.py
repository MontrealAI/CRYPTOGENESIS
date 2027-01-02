"""Independent TEST interpretation adapted from #462 detached.py.
Fixed C1 history only. Shared signature provider and closed-book enumerator.
No Ledger, candidate engine, generator or SQLite dependency."""
from pathlib import Path
import hashlib, json, sys, ctypes.util, sysconfig
from itertools import accumulate
from collections import Counter

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'native'))
sys.path.insert(0,str(ROOT/'base/main'))
from enumerate_book import confirm
from cryptogenesis.crypto import OpenSSLCrypto

def check(ok,msg):
    if not ok:raise ValueError(msg)
def unique(pairs):
    d=dict(pairs);check(len(d)==len(pairs),'duplicate key')
    return d
def load(f):
    return json.loads(f.read_text('ascii'),object_pairs_hook=unique)
def fmt(v):
    return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')
def fingerprint(scope,v):
    raw=b'CRYPTOGENESIS/digest/v1\0'+scope.encode()+b'\0'+fmt(v)
    return hashlib.sha384(raw).hexdigest()+':'+hashlib.sha3_384(raw).hexdigest()
def wire(scope,v):
    return b'POTENTIAL/isolated-test/v2/'+scope.encode()+b'\0'+fmt(v)
def interpret(path):
    x=load(path/'opening.json')
    summary=load(path/'summary.json')
    early=False
    count=12
    rows=[None]+[dict(height=n,tip=fingerprint('block',load(path/f'{n:02}.json')['body']),root=load(path/f'{n:02}.json')['body']['state_root']) for n in range(1,count+1)]
    instrument=x['terms'];plan=instrument['terms'];g=instrument['genesis']
    rel=hashlib.sha256((ROOT/'MANIFEST.json').read_bytes()).hexdigest()
    prior=x['prior'];mandated=fingerprint('prior-c1',prior)
    token=dict(prior=mandated,instrument=instrument,release=rel)
    origin=parent=fingerprint('one-test-c1',token)
    check(prior['candidate']==rel and not prior['real'] and not prior['challenged'] and
          not prior['governors'] and prior['orders']==plan['eligible'],'wrong authority')
    check(prior['spendable']==sum(k[0]+k[1] for k in prior['service'])+5==45 and
          prior['cofunding']=={'RISK':146},'not covered')
    cap={'FRONTIER':500000000000000000,'SECURITY':200000000000000000,
         'ECOSYSTEM':150000000000000000,'TREASURY':97800000000000000}
    check(plan['caps']==cap and plan['units']=='TEST' and plan['places']==9 and
          g['native_asset']=={'decimals':9,'symbol':'TEST'} and plan['opening']==52200000000000000,'supply rules')
    check(plan['proposal']==hashlib.sha256((ROOT/'base/constitution/changes.json').read_bytes()).hexdigest(),'proposal')
    mode=plan['market']
    check(mode=='common','market')
    check(plan['source']=={n:hashlib.sha256((ROOT/'native'/n).read_bytes()).hexdigest() for n in
          ('binding.py','basis.py','potential.py','terms.py','book.json')},'active source')
    offer=plan['eligible']['RISK']
    risk=confirm(offer['publication'],mode,fmt,fingerprint)
    check(offer['winner']==risk,'winner mismatch')
    profile={'RISK':('FRONTIER',1000000,1000),'AB':('FRONTIER',10000000,0),'SEC':('SECURITY',4000,0),'ECO':('ECOSYSTEM',3000,50),'TR':('TREASURY',2000,1000)}
    accounts={k:{**v,'nonce':0} for k,v in g['accounts'].items()}
    owners={'Buyer','Supplier','Owner','Carrier','Saver'}
    check(set(accounts)==owners and all(a['balance']==(52200000000000000 if r=='Owner' else 0)
        for r,a in accounts.items()),'not correct opening')
    policies={**g['validators'],**instrument['roles'],**{r:a['policy'] for r,a in accounts.items()}}
    check(len(set(k for p in policies.values() for k in p['keys'].values()))==2*len(policies),'key separation')
    lib=ctypes.util.find_library('crypto')
    candidates=[Path(d)/sysconfig.get_config_var('MULTIARCH')/lib for d in ['/lib','/usr/lib']] if lib else []
    c=OpenSSLCrypto(memory_library=next((str(q) for q in candidates if q.exists()),None))
    signatures=Counter()
    def verify(actual,expected,data,scope):
        check(set(actual)==set(expected),'unexpected approval set '+scope)
        for r,pair in actual.items():
            policy=policies[r]
            check(set(pair)==set(policy['keys'])=={'slh-dsa-sha2-128f','ml-dsa-65'} and policy['threshold']==2,'suite')
            for alg,sig in pair.items():
                check(c.verify(alg,policy['keys'][alg],sig,data),'signature '+scope+' '+r)
                signatures[scope]+=1
    check(policies==prior['parties'],'prior identities')
    verify(x['authority'],{'F','B','Owner','R1','R2','R3','W1','W2','W3'},wire('prior-c1',prior),'authority')
    verify(x['assent'],set(policies)-{'G1','G2','G3','G4'},wire('open-c1',token),'opening')
    m=dict(market=mode,standDown=None,phase='B',retired=0,roster=[],issued={p:0 for p in cap},reserved={p:0 for p in cap},
           claims={},escrow={},recovered={},progress=None,destroyed=0,revision=1)
    state=dict(accounts=accounts,validators=g['validators'],retired_families=['elliptic-curve'],
               governance_nonce=0,epoch=0,potential=m,mandate=mandated)
    def root():return fingerprint('state',state)
    def audit(n):
        row=rows[n]
        if n:check(row['height']==n and row['tip']==parent and row['root']==root(),'comparison '+str(n))
        bal={r:a['balance'] for r,a in accounts.items()}
        check(summary['final']['candidate']==rel and summary['origin']==origin and min(bal.values())>=0,'owners')
        used=Counter();reserved=Counter()
        for ref,cl in m['claims'].items():
            purpose,amt,_=profile[ref]
            if cl['status']=='paid':used[purpose]+=amt
            elif cl['status']!='cancelled':reserved[purpose]+=amt
        for p,v in cap.items():
            check(m['issued'][p]==used[p] and m['reserved'][p]==reserved[p]
                  and v-used[p]-reserved[p]>=0,'purpose capacity')
        live=sum(bal.values())+sum(m['escrow'].values())
        check(live+m['destroyed']==52200000000000000+sum(used.values()),'stock')
        check(live+m['destroyed']+sum(reserved.values())+sum(cap.values())-sum(used.values())-sum(reserved.values())==10**18,'lifetime')
    audit(0)
    actions='reserve earn settle transfer reserve earn measure optional-reapproval reserve earn settle settle'.split()
    R={'R1','R2','R3'}; G={'G1','G2','G3'}; O={'Operator'}; parties={'Supplier','Buyer'}
    check(len(rows)==1+len(actions) and len(actions)==count,'history length')
    for n,expected in enumerate(actions,1):
        block=pkt=load(path/f'{n:02}.json');b=block['body']
        check(b['protocol']==1 and b['epoch']==0 and b['parent_hash']==parent and b['chain_id']==origin and b['height']==n,'ancestry')
        ident=fingerprint('block',b)
        voters=['V1','V2','V3'] if n<=15 else ['V2','V3','V4']
        verify(block['certificate'],voters,b'CRYPTOGENESIS/finality/v1\0'+fmt(b),'validators')
        witness=dict(origin=origin,height=n,id=ident,root=b['state_root'])
        verify(pkt['witnesses'],['W1','W2'] if n<=15 else ['W2','W3'],wire('checkpoint',witness),'witnesses')
        view=2 if n==28 else 0
        check(pkt['rounds']['view']==view,'wrong view')
        if n==28:
            trial=load(path/'contention.json');alt=trial['alternative']
            check(alt['parent_hash']==parent and alt['chain_id']==origin and alt['height']==28 and alt!=b,'other branch')
            w2=dict(origin=origin,height=n,id=fingerprint('block',alt),root=alt['state_root'])
            for half,group,proposal in zip(trial['split'],[['V1','V2'],['V3','V4']],[witness,w2],strict=True):
                verify(half,group,wire('prepare-c1',dict(view=0,proposal=proposal)),'split')
            verify(trial['prepare'],['V1','V2','V3'],wire('prepare-c1',dict(view=1,proposal=w2)),'priorView')
            verify({'V2':trial['confirm']},['V2'],wire('confirm-c1',dict(view=1,proposal=w2)),'priorView')
        for phase in ['prepare','confirm']:
            group=['V1','V3','V4'] if n==28 and phase=='prepare' else voters
            verify(pkt['rounds'][phase],group,wire(phase+'-c1',dict(view=view,proposal=witness)),phase)
        tx,=b['transactions'];msg=tx['body'];a=msg.get('action',msg['kind']); d=msg['payload']
        check(expected==a,'unexpected operation')
        if a=='transfer':
            actor=msg['actor']; acc=accounts[actor]
            check(not tx['approvals'] and not tx['proof'] and msg['chain_id']==origin and msg['valid_until']>=n and
                  msg['nonce']==acc['nonce'] and msg['policy_version']==acc['policy']['version'],'transfer order')
            verify({actor:tx['signatures']},[actor],b'CRYPTOGENESIS/transaction/v1\0'+fmt(msg),'transfers')
            check(d['amount']>0 and d['fee']==1,'debit')
            acc['balance']-=d['amount']+1
            acc['nonce']+=1;accounts[d['to']]['balance']+=d['amount'];accounts['Carrier']['balance']+=1
        else:
            check(msg['kind']=='potential-test' and msg['actor']=='protocol' and msg['height']==n and
                  msg['parent']==parent and msg['origin']==origin,'act coordinates')
            if 'ref' in d:
                ref=d['ref'];p,amt,esc=profile[ref]
                t=plan['eligible'][ref];claim=m['claims'].get(ref); order=fingerprint('order',t)
            mandate=parties|R|O|{'F'}|({'B'} if m['phase']=='B' else G)
            if a=='reserve':
                sign=mandate
                check(claim is None and t==d and d['purpose']==p and d['escrow']==esc and d['payee']=='Supplier'
                    and d['effect']==fingerprint('potential-effect',[ref,p,'Supplier']),'terms')
                if ref=='RISK':
                    check(risk is not None and n==5 and amt==risk['atoms'] and risk['mask']==8 and
                          t['priority']=='exclusive-first' and t['fee']==0,'risk proof')
                else:
                    check(n==dict(SEC=1,ECO=9,AB=5)[ref],'order')
                    if ref=='ECO':
                        q=0 if m['progress'] is None else m['progress']['doublings']
                        check(amt*2**q>6000,'override must concern an exceeded cap')
                        mark=m['optional-reapproval']
                        check(mark['at']==n-1 and not mark['consumed'] and mark['scope']['terms']==order and mark['scope']['benchmark']==fingerprint('benchmark-record',m['progress']),'scoped ordinary reapproval')
                        mark['consumed']=True
                    win=sorted(d['menu'],key=lambda r:(-r['lower'],r['atoms'],r['id']))[0]
                    check(win==d['winner'] and amt==win['atoms'] and all(win['lower']>o['upper'] for o in d['menu'] if o['atoms']==0),'necessity')
                m['claims'][ref]=dict(status='open',terms=order,opened=n,phase=m['phase'],earned=0,at=0,blocked=0,permit=m['phase'])
                m['reserved'][p]+=amt
                if esc:
                    accounts['Buyer']['balance']-=esc;accounts['Buyer']['nonce']+=1;m['escrow'][ref]=esc
            elif a=='optional-reapproval':
                sign=mandate
                check(ref=='ECO' and claim is None and n==8 and m['progress'] is not None and not m.get('optional-reapproval'),'fresh scope')
                check(d==dict(ref='ECO',terms=order,benchmark=fingerprint('benchmark-record',m['progress']),disposition='ordinary-procurement-fallback-TEST-only'),'exact fallback terms')
                check(amt*(2**m['progress']['doublings'])>6000,'exceeded ceiling')
                m['optional-reapproval']=dict(at=n,scope=d,consumed=False)
            elif a=='earn':
                sign=R|parties
                N={'RISK':40,'AB':64,'SEC':32,'TR':16,'ECO':24}[ref]
                seq=[(i*(i+7)+ord(ref[0]))%101 for i in range(1,N+1)]
                check(d['source']==d['differences']==seq and d['prefix']==list(accumulate(seq))
                    and claim['status']=='open' and d['external']=='receipt-fixture-'+ref,'performance')
                claim.update(earned=n,status='earned')
            elif a=='measure':
                sign=R
                check(claim['status']=='earned' and d==dict(ref='AB',base=2080,new=64,doublings=5,
                      proof=fingerprint('benchmark',load(path/('08.json' if early else '06.json'))['body']['transactions'][0]['body']['payload'])),'progress')
                m['progress']=d
            elif a=='shortfall':
                sign=O
                check(ref=='RISK' and claim['status']=='earned' and d['arrears']==amt and d['unavailable']==1 and
                      d['external']=='exclusive-F16','arrears')
                claim.update(blocked=n,shortfall=fingerprint('arrears',d))
            elif a=='cure':
                sign=O|R|parties
                check(claim['blocked'] and d['notice']==claim['shortfall'] and d['through']==parent and d['restored']==1
                      and d['external']=='exclusive-F16','cure')
                claim.update(blocked=0,proofOfCure=fingerprint('restored',d))
                del claim['shortfall']
            elif a=='settle':
                sign=O|R
                check(claim['permit']==m['phase']!='gap' and claim['status']=='earned' and not claim['blocked']
                    and d['original']==claim['terms']==order and d['effect']==t['effect'],'prior entitlement')
                m['reserved'][p]-=amt;m['issued'][p]+=amt
                accounts['Supplier']['balance']+=amt+m['escrow'].pop(ref,0)
                claim.update(permit='',at=n,status='paid')
                if m['revision']==2:m['settlements'][t['effect']]=n
            elif a=='end-B':
                sign={'F'};m['phase']='gap';m['retired']=n
                for h in m['claims'].values():h['permit']=''
            elif a=='restore-owner':
                owner=d['owner'];alt='Alternate'+owner
                sign=R|O|{alt}
                check(owner not in m['recovered'] and d['policy']==dict(policies[alt],version=2),'same holder only')
                policies[owner]=accounts[owner]['policy']=d['policy'];m['recovered'][owner]=n
            elif a=='first-G':
                sign=R|O|G|{'G4','F'}
                m['phase']='G';m['roster']=['G1','G2','G3','G4']
            elif a=='reapprove':
                sign=mandate
                check(d['original']==order and not claim['permit'] and not claim['blocked'],'reapproval')
                claim['permit']='G'
            elif a=='destroy':
                sign={d['owner']};check(d['amount']==1 and d['consent']=='permanent-unencumbered-owner-only','retirement')
                accounts[d['owner']]['nonce']+=1;accounts[d['owner']]['balance']-=1;m['destroyed']+=1
            else:raise ValueError('unexpected action')
            verify(tx['approvals'],sign,wire('act',msg),'acts')
        check(root()==b['state_root'],'state root '+str(n))
        parent=ident;audit(n)
    check(accounts['Owner']['balance']==52200000000000000 and sum(m['issued'].values())==10007000 and m['optional-reapproval']['consumed']
          and not sum(m['reserved'].values()) and not m['escrow'] and m['destroyed']==0 and parent==summary['final']['tip'] and root()==summary['final']['root'],'terminal stock')
    return dict(blocks=len(actions),reconstructedRoots=1+len(actions),signatures=dict(signatures),
                signatureComponents=sum(signatures.values()),issuance=m['issued'],destroyed=m['destroyed'],
                balances={r:a['balance'] for r,a in accounts.items()},head=parent)
if __name__=='__main__':
    if not __debug__: raise ValueError('assertions required')
    print(json.dumps(interpret(Path(sys.argv[1])),sort_keys=True))
