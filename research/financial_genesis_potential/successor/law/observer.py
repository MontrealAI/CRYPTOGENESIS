"""Account and signature reconstruction for four specified traces only.
Standalone interpreter. No ledger imports, no signing, no calls to the generator.
Uses the pinned OpenSSL provider for functional signature verification.
"""
from pathlib import Path
import collections,ctypes.util,hashlib,json,sys,sysconfig,zipfile,itertools
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'base'/'main'))
from cryptogenesis.crypto import OpenSSLCrypto
def checked_pairs(items):
    result=dict(items);assert len(result)==len(items)
    return result
def read(b):return json.loads(b,object_pairs_hook=checked_pairs)
def buf(obj):return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')
def fp(tag,x):
    b=b'CRYPTOGENESIS/digest/v1\x00'+tag.encode()+b'\0'+buf(x)
    return hashlib.sha384(b).hexdigest()+':'+hashlib.sha3_384(b).hexdigest()
def msg(op,x):return b'POTENTIAL/isolated-test/v1/'+op.encode()+b'\0'+buf(x)
tables={'SEC':('SECURITY',4000,0,32),'TR':('TREASURY',2000,1000,16),
 'AB':('FRONTIER',10000000,0,64),'ECO':('ECOSYSTEM',3000,50,24)}
limits=dict(FRONTIER=500000000000000000,SECURITY=200000000000000000,
            ECOSYSTEM=150000000000000000,TREASURY=97800000000000000)
personal=52200000000000000
def run(path,label,n,c,allkeys):
    with zipfile.ZipFile(path/(label+'.zip')) as z:
        inp={name:read(z.read(name)) for name in z.namelist()}
        assert len(inp)==len(z.namelist())
    y=inp['request.json']; x=y['seal'];g=x['genesis']; terms=x['terms']
    d=inp['prior.json'];pre=d['prior'];pin=fp('preseal-instrument',pre);p=pre['members'].copy()
    assert pin==x['predecessor']==inp['pin.json']['prior']
    assert x['profile']==pre['experiment']==label and x['activation'] is False and x['units']=='TEST'
    assert terms==pre['rule'] and pre['source']==hashlib.sha256((here/'seal.py').read_bytes()).hexdigest()
    assert pre['sequence']==0 and x['sequence']==1 and pre['authorizedOnce'] and not pre['open']
    assert pre['activeFounder'] and not pre['dispute'] and not pre['sideBenefits'] and not pre['real']
    assert pre['activeG']==(n==4) and pre['activeB']==(n!=4) and pre['through']==(0 if n==4 else 12)
    assert g['native_asset']=={'symbol':'TEST','decimals':9}
    assert terms['opening']==personal and terms['caps']==limits and terms['places']==9
    assert pre['record']==[dict(personal='Owner',custody='Owner',alternate='AlternateOwner',units=personal)]+[
      dict(purpose=k,issued=0,limit=v) for k,v in limits.items()]
    origin=parent=fp('governed-TEST',x)
    assert origin==inp['pin.json']['origin']
    accounts={r:dict(a,nonce=0) for r,a in g['accounts'].items()}
    owners={'Owner','Supplier','Buyer','Saver','Carrier'}
    assert all(accounts[r]['balance']==(personal if r=='Owner' else 0) for r in owners)
    assert set(accounts)==owners and p=={**x['roles'],**g['validators'],**{r:v['policy'] for r,v in accounts.items()}}
    keys=[k for policy in p.values() for k in policy['keys'].values()]
    assert len(set(keys))==len(keys)==2*len(p) and not set(keys)&allkeys
    allkeys.update(keys)
    obs=collections.Counter()
    def verify(roles,expected,m,data):
        assert set(roles)==set(expected),data
        for r,sigs in roles.items():
            k=p[r]
            assert k['threshold']==2 and set(k['keys'])==set(sigs)=={'slh-dsa-sha2-128f','ml-dsa-65'}
            for alg,sig in sigs.items():
                assert c.verify(alg,k['keys'][alg],sig,m),data
                obs[data]+=1
    G=['G1','G2','G3','G4']; R={'R1','R2','R3'};V={'V1','V2','V3','V4'}; W={'W1','W2','W3'}
    assert pre['accepted']==G[:n]
    opening=R|V|W|owners|{'Alternate'+r for r in owners}|{'Operator','F'}|(set(G[:3]) if n==4 else {'B'})
    verify(d['signatures'],W|R|set(G[:n]),msg('prior',pre),'prior')
    assert set(x['assent'])==opening
    verify(y['signatures'],opening,msg('opening',x),'seal')
    m=dict(phase='G' if n==4 else 'B',retired=0,roster=G if n==4 else [],
      issued=dict.fromkeys(limits,0),reserved=dict.fromkeys(limits,0),claims={},escrow={},
      recovered={},progress=None,destroyed=0,revision=1)
    aff=dict(prior=pin,accepted=G[:n],consumed=True)
    state=dict(accounts=accounts,validators=g['validators'],retired_families=['elliptic-curve'],
      governance_nonce=0,epoch=0,potential=m,fixedOpening=aff)
    def check(i):
        row=inp['index.json'][i]
        assert row['root']==fp('state',state) and row['tip']==parent and row['height']==i
        assert row['owners']=={r:a['balance'] for r,a in accounts.items()} and min(row['owners'].values())>=0
        assert accounts['Owner']['balance']==personal and aff['consumed']
        assert row['live']==sum(row['owners'].values())+sum(m['escrow'].values())==row['issued']
        assert row['live']==personal+sum(m['issued'].values())
        for purpose,cap in limits.items():
            assert row['reserved'][purpose]==m['reserved'][purpose]
            assert row['available'][purpose]==cap-m['issued'][purpose]-m['reserved'][purpose]>=0
        assert row['live']+sum(row['available'].values())+sum(row['reserved'].values())==10**18
    check(0)
    sequence=['reserve SEC','earn SEC','settle SEC','transfer','reserve ECO','earn ECO','settle ECO',
        'reserve AB','earn AB','reserve TR','earn TR']
    if n!=4:sequence+=['first-G']
    sequence+=['restore-owner Owner','restore-owner Buyer','restore-owner Supplier']
    for ref in ('TR','AB'):
        if n!=4:sequence.append('reapprove '+ref)
        sequence.append('settle '+ref)
    sequence.append('transfer')
    assert len(sequence)+1==len(inp['index.json'])
    claimed=set()
    for i,exp in enumerate(sequence,1):
        pkt=inp[f'{i:02d}.json']; block=pkt['block']; b=block['body'];ident=fp('block',b)
        assert b['protocol']==1 and b['epoch']==0 and b['height']==i and b['chain_id']==origin and b['parent_hash']==parent
        verify(block['certificate'],V-{'V4'},b'CRYPTOGENESIS/finality/v1\0'+buf(b),'validators')
        verify(pkt['witnesses'],W-{'W3'},msg('checkpoint',dict(origin=origin,height=i,id=ident,root=b['state_root'])),'witnesses')
        tx,=b['transactions'];body=tx['body'];kind=body.get('action',body['kind']);v=body['payload']
        assert exp==' '.join(q for q in [kind,v.get('ref',v.get('owner',''))] if q)
        if kind=='transfer':
            assert body['actor']=='Supplier' and body['chain_id']==origin and body['valid_until']>=i
            assert not tx['approvals'] and not tx['proof']
            sender=accounts['Supplier']
            assert body['policy_version']==sender['policy']['version'] and body['nonce']==sender['nonce']
            verify({'Supplier':tx['signatures']},['Supplier'],b'CRYPTOGENESIS/transaction/v1\0'+buf(body),'transfer')
            assert v['fee']==1 and (v['to'],v['amount'])==(('Buyer',2000) if i==4 else ('Saver',111))
            sender['nonce']+=1;sender['balance']-=v['amount']+1
            accounts['Carrier']['balance']+=1;accounts[v['to']]['balance']+=v['amount']
        else:
            assert body['kind']=='potential-test' and body['actor']=='protocol' and body['origin']==origin and body['parent']==parent and body['height']==i
            parties={'Supplier','Buyer'}; exe=R|{'Operator'}
            order=exe|parties|{'F'}|({'B'} if m['phase']=='B' else set(G[:3]))
            if 'ref' in v:
                ref=v['ref'];purpose,amt,esc,N=tables[ref];t=terms['eligible'][ref]
                assert t['purpose']==purpose and t['payee']=='Supplier' and t['fee']==0
                assert pre['direct'][ref]['order']==fp('order',t) and pre['direct'][ref]['maxNative']==amt
                cl=m['claims'].get(ref)
            if kind=='reserve':
                required=order
                assert cl is None and v==t and t['escrow']==esc and t['effect']==fp('potential-effect',[ref,purpose,'Supplier'])
                if ref=='AB':assert t['menu']==read((here.parent/'base/economics/menu.json').read_bytes())
                best=min(t['menu'],key=lambda row:(-row['lower'],row['atoms'],row['id']))
                assert best==t['winner'] and best['atoms']==amt
                assert best['lower']>max(row['upper'] for row in t['menu'] if row['atoms']==0)
                m['reserved'][purpose]+=amt
                m['claims'][ref]=dict(status='open',opened=i,at=0,blocked=0,earned=0,terms=fp('order',t),
                  phase=m['phase'],permit=m['phase'])
                if esc:
                    m['escrow'][ref]=esc;accounts['Buyer']['balance']-=esc;accounts['Buyer']['nonce']+=1
            elif kind=='earn':
                required=R|parties
                source=[(k*(k+7)+ord(ref[0]))%101 for k in range(1,N+1)]
                assert cl['status']=='open' and v['differences']==v['source']==source
                assert v['prefix']==list(itertools.accumulate(source)) and v['external']=='receipt-fixture-'+ref
                cl.update(status='earned',earned=i)
            elif kind=='first-G':
                required=exe|set(G)|{'F'}
                assert m['phase']=='B' and i==12 and v['roster']==G
                assert all(m['claims'][r]['status']=='earned' for r in ('AB','TR'))
                aff['accepted']=G;m.update(phase='G',roster=G,retired=i)
                for cl in m['claims'].values():cl['permit']=''
            elif kind=='restore-owner':
                who=v['owner'];alt='Alternate'+who;required=exe|{alt}
                assert who not in m['recovered'] and v['policy']==dict(p[alt],version=2)
                accounts[who]['policy']=p[who]=v['policy'];m['recovered'][who]=i
            elif kind=='reapprove':
                required=order
                assert m['phase']=='G' and not cl['permit'] and cl['status']=='earned' and v['original']==cl['terms']
                cl['permit']='G'
            elif kind=='settle':
                required=exe
                assert cl['permit']==m['phase'] and cl['status']=='earned' and cl['terms']==v['original']
                assert t['effect']==v['effect'] and v['effect'] not in claimed
                claimed.add(v['effect']);cl.update(permit='',status='paid',at=i)
                m['reserved'][purpose]-=amt;m['issued'][purpose]+=amt
                accounts['Supplier']['balance']+=amt+m['escrow'].pop(ref,0)
            else:raise ValueError(kind)
            verify(tx['approvals'],required,msg('act',body),'actions')
        parent=ident
        assert b['state_root']==fp('state',state),i
        check(i)
    assert len(claimed)==4 and not any(m['reserved'].values()) and not m['escrow']
    return dict(blocks=len(sequence),roots=1+len(sequence),signatures=dict(obs),components=sum(obs.values()),settled=len(claimed),
                issued=personal+sum(m['issued'].values()),rotations=len(m['recovered']))
def main(path):
    lib=ctypes.util.find_library('crypto')
    target=next(str(q) for d in ('/lib','/usr/lib') if (q:=Path(d)/sysconfig.get_config_var('MULTIARCH')/lib).exists())
    c=OpenSSLCrypto(memory_library=target)
    seen=set()
    return {label:run(path,label,n,c,seen) for label,n in [('zero-A',0),('zero-B',0),('partial',2),('ordinary',4)]}
if __name__=='__main__':print(json.dumps(main(Path(sys.argv[1]) if len(sys.argv)>1 else here/'histories'),indent=2))
