"""Read one local, fixed SCALE77 v2 TEST fixture. No project imports or network.
Use only with your own bounded fixture and trusted executable. See README.md.
"""
from pathlib import Path
import base64,hashlib,json,subprocess,sys,tempfile

def check(b,label):
    if not b: raise ValueError(label)
def enc(x): return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(domain,obj):
    b=b'CRYPTOGENESIS/digest/v1\0'+domain.encode('ascii')+b'\0'+enc(obj)
    return hashlib.sha384(b).hexdigest()+':'+hashlib.sha3_384(b).hexdigest()
def load(raw):
    v=json.loads(raw)
    check(enc(v)==raw,'canonical JSON')
    return v
def verify(root,tmp):
    g=load((root/'genesis.json').read_bytes())
    m=load((root/'seal-manifest.json').read_bytes())
    s=load((root/'summary.json').read_bytes())
    roster=g['validators']
    names=[f'validator-{i:03d}' for i in range(1,116)]
    active=set(names[1:78])
    check(list(roster)==names and len(g['governors'])==4,'fixed identities')
    check(g['native_asset']=={'symbol':'TEST','decimals':0} and 'financial_authority' not in g,'isolated')
    check(g['name']=='SOVEREIGN-FRAMED-TEST-'+sha(enc(roster)),'roster binding')
    check(set(g['accounts'])=={'alice','bob'} and [g['accounts'][a]['balance'] for a in ('alice','bob')]==[10**9,0],'opening')
    keys={v for p in [*roster.values(),*g['governors'].values(),*(r['policy'] for r in g['accounts'].values())] for v in p['keys'].values()}
    check(len(keys)==242,'key membership')
    origin=digest('genesis',g)
    check(m['chain']==m['parent']==s['origin']==origin and m['height']==s['height']==1,'origin')
    check(m['format']=='sovereign.framed-round-seal-research.v2','manifest format')
    sizes=[2097152]*4+[66308]
    check(len(m['frames'])==5 and s['frames']==sizes,'five frames')
    parts=[]
    for i,entry in enumerate(m['frames']):
        f=(root/f'frame-{i:03d}.bin').read_bytes()
        check(len(f)==sizes[i] and entry==dict(index=i,bytes=len(f),sha256=sha(f)),'frame')
        parts.append(f)
    raw=b''.join(parts)
    check(len(raw)==m['total']==s['seal_bytes'] and sha(raw)==m['sha256'],'aggregate')
    seal=load(raw)
    check(seal['format']=='cryptogenesis.chained-round-seal.v1' and seal['prior_prevotes'] is None,'seal')
    block=seal['native_block']
    b=block['body']
    tx,=b['transactions']
    payload=dict(actor='alice',kind='transfer',nonce=0,valid_until=100,policy_version=1,protocol=1,
                 chain_id=origin,payload=dict(to='bob',amount=888))
    check(tx['body']==payload and tx['proof']==tx['approvals']=={} and sha(enc(tx))==s['payment_id'],'one transfer')
    metadata=dict(validators=roster,governors=g['governors'],retired_families=['elliptic-curve'],
        governance_nonce=0,epoch=0,retired_validators=[],revoked_validator_keys=[],
        retired_governors=[],revoked_governor_keys=[])
    page=[[name,dict(policy=g['accounts'][name]['policy'],balance=balance,nonce=nonce)]
        for name,balance,nonce in [('alice',10**9-888,1),('bob',888,0)]]
    state=digest('ledger-paged-state',dict(schema='cryptogenesis.paged-state.v1',count=2,metadata=metadata,
        pages=[digest('ledger-account-page',page)]))
    check(state==b['state_root']==s['state_root'] and s['supply']==10**9 and s['balance']==888,'state')
    check(b==dict(chain_id=origin,parent_hash=origin,height=1,epoch=0,protocol=1,
        state_root=state,transactions=[tx]),'H1')
    tip=digest('block',b)
    check(tip==s['tip'] and len(enc(block))==s['native_block_bytes']==2126730,'tip')
    anchor=dict(chain_id=origin,parent=origin,height=1,epoch=0,roster=digest('research-round-roster-v1',
        dict(validators=roster,retired_families=['elliptic-curve'])))
    check(seal['anchor']==anchor,'anchor')
    counts={}
    def signed(policy,signatures,message,stage):
        check(set(policy['keys'])==set(signatures)=={'ml-dsa-65','slh-dsa-sha2-128f'} and policy['threshold']==2,'dual')
        (tmp/'m').write_bytes(message)
        for alg,val in signatures.items():
            (tmp/'pub').write_bytes(base64.b64decode(policy['keys'][alg],validate=True))
            sig=base64.b64decode(val,validate=True)
            for bit in (0,1):
                (tmp/'sig').write_bytes(sig[:-1]+bytes([sig[-1]^bit]))
                run=subprocess.run(['openssl','pkeyutl','-verify','-rawin','-pubin','-keyform','DER',
                    '-inkey','pub','-in','m','-sigfile','sig','-pkeyopt','context-string:CRYPTOGENESIS-v1'],
                    cwd=tmp,capture_output=True,timeout=30)
                check(run.returncode==bit and (not bit or b'failure' in (run.stdout+run.stderr).lower()),'verification')
            counts[stage]=counts.get(stage,0)+1
    signed(g['accounts']['alice']['policy'],tx['signatures'],b'CRYPTOGENESIS/transaction/v1\0'+enc(payload),'sender')
    leader=seal['proposal']
    check(leader['prior']==-1 and leader['proposal']==tip and leader['round']==1 and leader['validator']==names[1],'leader')
    rows,=seal['timeouts']
    check(len(rows)==77 and {p['validator'] for p in rows}==active,'timeout set')
    for p in [leader,*rows]:
        key=p['validator']
        check((p is leader and p['kind']=='proposal') or
              (p is not leader and p['kind']=='timeout' and p['round']==0),'round')
        wire=enc({**anchor,**{k:v for k,v in p.items() if k!='signatures'}})
        signed(roster[key],p['signatures'],b'CRYPTOGENESIS/round-peer/research/v1\0'+wire,p['kind'])
    for phase in ('prevote','precommit'):
        p=seal[phase+'s']
        check(p['proposal']==tip and p['round']==1 and p['phase']==phase and set(p['signatures'])==active,phase)
        wire=enc(dict(anchor,proposal=tip,round=1,phase=phase))
        for key,sig in p['signatures'].items():
            signed(roster[key],sig,b'CRYPTOGENESIS/round-transcript/research/v1\0'+wire,phase)
    cert=block['certificate']
    check(set(cert)==active and len(enc(cert))==s['signature_map_bytes']==2098405,'application set')
    for key,sig in cert.items():
        signed(roster[key],sig,b'CRYPTOGENESIS/finality/v1\0'+enc(b),'application')
    check(sum(counts.values())==620,'coverage')
    return dict(origin=origin,tip=tip,state_root=state,payment_id=sha(enc(tx)),seal_sha256=sha(raw),
        component_counts=counts,authentic=620,last_bit_alterations_rejected=620,
        sender_final=999999112,recipient_final=888,unique_public_keys=len(keys))
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(verify(Path(sys.argv[1]),Path(folder)),indent=2))
