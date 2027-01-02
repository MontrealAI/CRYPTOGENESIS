"""A second, trace-specific reconstruction. Shares only standard libraries and the signature provider.
No native ledger, generation harness, node, codec, procurement or wallet imports."""
import ctypes.util,hashlib,json,sys,sysconfig
from pathlib import Path
from itertools import accumulate
from collections import Counter
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'base'
sys.path.insert(0,str(BASE/'main'))
from cryptogenesis.crypto import OpenSSLCrypto

def encode(x):
    return json.dumps(x,separators=(',',':'),sort_keys=True,allow_nan=False).encode('ascii')
def key(scope,value):
    raw=b'CRYPTOGENESIS/digest/v1\0'+scope.encode()+b'\0'+encode(value)
    return hashlib.sha384(raw).hexdigest()+':'+hashlib.sha3_384(raw).hexdigest()
def pairs(rows):
    out=dict(rows)
    assert len(out)==len(rows)
    return out
def read(path):
    return json.loads(path.read_bytes(),object_pairs_hook=pairs)
def check(place,c):
    successor=place.name=='successor'
    count=10 if successor else 4
    label=b'v2' if successor else b'v1'
    suffix=lambda domain,body:b'POTENTIAL/isolated-test/'+label+b'/'+domain.encode()+b'\0'+encode(body)
    record=read(place/'record.json')
    raw=(place/'terminal.archive').read_bytes()
    assert record['archive']==dict(size=len(raw),height=count,digest=hashlib.sha256(raw).hexdigest())
    assert all(x not in raw for x in [b'private_pem',b'PRIVATE KEY'])
    rows=[json.loads(s,object_pairs_hook=pairs) for s in raw.splitlines()]
    assert raw==b''.join(encode(r)+b'\n' for r in rows) and len(rows)==count+2
    assert rows[0]['format']=='cryptogenesis.archive.v1'
    seal=rows[0]['genesis']
    law=seal['body'];plan=law['terms'];gen=law['genesis']
    origin=tip=key('potential-origin',law)
    opening=52200000*10**9
    cap=dict(FRONTIER=500000000*10**9,SECURITY=200000000*10**9,
             ECOSYSTEM=150000000*10**9,TREASURY=97800000*10**9)
    assert plan['opening']==opening and plan['caps']==cap and sum(cap.values())+opening==10**18
    assert gen['native_asset']==dict(symbol='TEST',decimals=9)
    assert plan['proposal']==hashlib.sha256((BASE/'constitution/changes.json').read_bytes()).hexdigest()
    assert gen['native_fees']==dict(collector='Carrier',transfer=1,registration=0)
    acc={k:dict(v,nonce=0) for k,v in gen['accounts'].items()}
    assert set(acc)=={'Owner','Supplier','Buyer','Carrier','Saver'}
    assert all(row['balance']==(opening if name=='Owner' else 0) for name,row in acc.items())
    people={**gen['validators'],**law['roles'],**{n:a['policy'] for n,a in acc.items()}}
    assert len(people)==28 and len(set(k for p in people.values() for k in p['keys'].values()))==56
    verified=Counter()
    def signatures(part,required,actual,body):
        assert set(required)==set(actual)
        for n,pair in actual.items():
            person=people[n]
            assert person['threshold']==2 and set(pair)==set(person['keys'])=={'ml-dsa-65','slh-dsa-sha2-128f'}
            for algorithm,sig in pair.items():
                assert c.verify(algorithm,person['keys'][algorithm],sig,body)
                verified[part]+=1
    signatures('seal',set(people)-{'G1','G2','G3','G4'},seal['approvals'],suffix('seal',law))
    s=dict(phase='B',retired=0,roster=[],issued=dict.fromkeys(cap,0),reserved=dict.fromkeys(cap,0),
           claims={},escrow={},recovered={},progress=None,destroyed=0,revision=1)
    if successor:s.update(market='common',standDown=None)
    state=dict(accounts=acc,validators=gen['validators'],retired_families=['elliptic-curve'],
               governance_nonce=0,epoch=0,potential=s)
    def accounts(h):
        amounts={name:row['balance'] for name,row in acc.items()}
        escrow=sum(s['escrow'].values())
        creating=sum(s['issued'].values())
        hold=sum(s['reserved'].values())
        assert min(amounts.values())>=0 and amounts['Owner']==opening
        assert sum(amounts.values())+escrow==opening+creating
        unused={k:v-s['issued'][k]-s['reserved'][k] for k,v in cap.items()}
        assert min(unused.values())>=0 and sum(amounts.values())+escrow+hold+sum(unused.values())==10**18
        assert record['states'][h]==dict(owners=amounts,height=h,head=tip,root=key('state',state),origin=origin,
            escrow=escrow,created=creating,destroyed=0,reserved=hold)
    accounts(0)
    actions=['reserve','earn','settle','transfer','reserve','earn','settle','transfer','transfer','transfer']
    mandated={'reserve':{'F','B','Supplier','Buyer','Operator'},'earn':{'Buyer','Supplier'},'settle':{'Operator'}}
    orders={4:('Supplier','Buyer',2300),8:('Supplier','Saver',179),9:('Buyer','Saver',300),10:('Buyer','Supplier',100)}
    for h,frame in enumerate(rows[1:-1],1):
        b=frame['body'];ident=key('block',b)
        assert b['height']==h and b['epoch']==0 and b['parent_hash']==tip and b['chain_id']==origin and b['protocol']==1
        signatures('validators',('V1 V2 V3' if h<8 else 'V2 V3 V4').split(),frame['certificate'],
                   b'CRYPTOGENESIS/finality/v1\0'+encode(b))
        anchor=dict(origin=origin,height=h,id=ident,root=b['state_root'])
        signatures('witnesses',('W1 W2' if h<8 else 'W2 W3').split(),frame['witnesses'],suffix('checkpoint',anchor))
        [item]=b['transactions']
        m=item['body'];d=m['payload']
        operation=actions[h-1]
        if operation=='transfer':
            owner,payee,atoms=orders[h]
            assert m['chain_id']==origin and m['nonce']==acc[owner]['nonce'] and m['actor']==owner
            assert m['policy_version']==1 and m['valid_until']==(107 if h==9 else h+99) and m['kind']=='transfer'
            assert d==dict(to=payee,fee=1,amount=atoms)
            signatures('payments',[owner],{owner:item['signatures']},b'CRYPTOGENESIS/transaction/v1\0'+encode(m))
            acc[owner]['nonce']+=1
            acc[owner]['balance']-=atoms+1
            acc[payee]['balance']+=atoms
            acc['Carrier']['balance']+=1
            if h==4 and successor:
                assert read(place/'receipt.json')==dict(account=owner,origin=origin,transaction=key('field.intent',item),
                    amount=atoms,height=h,block_id=ident,root=b['state_root'])
        else:
            ref,purpose,size,atoms,escrow=('SEC','SECURITY',32,4000,0) if h<=3 else ('RISK','FRONTIER',40,1000000,1000)
            assert m['kind']=='potential-test' and m['action']==operation and d['ref']==ref
            assert m['height']==h and m['parent']==tip and m['origin']==origin and m['actor']=='protocol'
            signatures('authorizations',mandated[operation]|{'R1','R2','R3'},item['approvals'],suffix('act',m))
            t=plan['eligible'][ref]
            if operation=='reserve':
                assert d==t and t['winner']['atoms']==atoms and t['escrow']==escrow
                assert t['purpose']==purpose and t['payer']=='Buyer' and t['payee']=='Supplier'
                assert ref not in s['claims']
                if ref=='RISK':
                    cert=t['publication']['certificate']
                    assert (cert['lower'],cert['outsideUpper'],cert['new'],cert['free'],cert['outlay'])==(58,55,atoms,139,139)
                s['claims'][ref]=dict(terms=key('order',t),status='open',opened=h,phase='B',earned=0,at=0,blocked=0,permit='B')
                s['reserved'][purpose]+=atoms
                if escrow:
                    s['escrow'][ref]=escrow
                    acc['Buyer']['balance']-=escrow
                    acc['Buyer']['nonce']+=1
            elif operation=='earn':
                data=[(i*i+7*i+ord(ref[0]))%101 for i in range(1,size+1)]
                assert d['source']==d['differences']==data and d['prefix']==list(accumulate(data))
                assert s['claims'][ref]['status']=='open'
                s['claims'][ref].update(status='earned',earned=h)
            else:
                assert d['effect']==key('potential-effect',[ref,purpose,'Supplier']) and d['original']==key('order',t)
                assert s['claims'][ref]['status']=='earned'
                s['reserved'][purpose]-=atoms;s['issued'][purpose]+=atoms
                acc['Supplier']['balance']+=atoms+s['escrow'].pop(ref,0)
                s['claims'][ref].update(status='paid',at=h,permit='')
        assert key('state',state)==b['state_root'],(place.name,h,'root')
        tip=ident
        accounts(h)
    assert len(record['states'])==count+1
    assert rows[-1]==dict(format='cryptogenesis.archive.end.v1',height=count,chain_id=origin,tip=tip)
    return dict(roots=count+1,components=dict(verified),total=sum(verified.values()),
                control_invariants=['ancestry','claims','opening','supply','holder balances','escrow','nonces','exact actions'])
if __name__=='__main__':
    assert __debug__
    lib=ctypes.util.find_library('crypto')
    c=OpenSSLCrypto(memory_library=next(str(d) for d in [Path(x)/sysconfig.get_config_var('MULTIARCH')/lib for x in ['/lib','/usr/lib']] if d.exists()))
    print(json.dumps({n:check(Path(sys.argv[1])/n,c) for n in ['historical-study','successor']}))
