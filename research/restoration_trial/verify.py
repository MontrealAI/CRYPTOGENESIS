"""Independent ancestry and public certificate reader, followed by native state verification."""
import json,hashlib,sys
from pathlib import Path
from cryptogenesis import crypto,codec,ledger
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.chartered_controller import installed_host

def check(ok,label):
    if not ok:raise ValueError(label)
def stop(*args,**kwargs):raise RuntimeError('public verification only')
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode()
def digest(domain,x):
    b=b'CRYPTOGENESIS/digest/v1\0'+domain.encode()+b'\0'+canonical(x)
    return hashlib.sha384(b).hexdigest()+':'+hashlib.sha3_384(b).hexdigest()
def signatures(p,s,m):
    check(set(s)=={'ml-dsa-65','slh-dsa-sha2-128f'} and p['threshold']==2,'dual')
    for alg in s:check(verify(alg,p['keys'][alg],s[alg],m),'signature '+alg)
def votes(group,s,m):
    check(len(group)==4 and len(s)==3 and s.keys()<=group.keys(),'3/4')
    for n in s:signatures(group[n],s[n],m)

crypto.OpenSSLCrypto.sign=crypto.OpenSSLCrypto.generate=StandardCrypto.sign=stop
verify=StandardCrypto().verify
root,receipt,target=map(Path,sys.argv[1:])
pins=json.loads(target.read_text())
g=codec.loads((root/'origin').read_bytes())
cfg=g['opening_continuity']
p=cfg['panel_recovery']
r=p['restoration']
check(set(r['pins']) == set(pins) | {'distribution'} and 'distribution' not in pins, 'complete target')
check(cfg['admission_host']==installed_host(),'application')
check(cfg['candidate_text']==pins['constitution'] and g['founder_authority']['continuity_charter']==pins['charter']
      and all(r['pins'][k]==v for k,v in pins.items()),'instrument')
check(g['native_asset']==dict(symbol='TEST',decimals=9),'TEST')
check({k:a['balance'] for k,a in g['accounts'].items() if a['balance']}==
      {k:x*10**9 for k,x in zip(('frontier-reserve','network-security','ecosystem','treasury','founder'),
                               (500000000,200000000,150000000,97800000,52200000))},'allocations')
line,=[s for s in receipt.read_text().splitlines() if s.startswith('PASS ')]
_,height,origin,tip,state=line.split()
check(height=='33' and digest('genesis',g)==origin,'genesis')
gov=dict(g['governors'])
readers=dict(p['review']['authorities'])
prev=origin
blocks=[]
route=g['founder_authority']['continuity_book']['plans'][2]
for i in range(1,34):
    b=codec.loads((root/f'block-{i:02}').read_bytes())
    body=b['body']
    check((body['height'],body['chain_id'],body['parent_hash'])==(i,origin,prev),'ancestry')
    votes(g['validators'],b['certificate'],b'CRYPTOGENESIS/finality/v1\0'+canonical(body))
    tx,=body['transactions']
    x=tx['body']
    q=x['payload']
    def panel(label):return b'SOVEREIGN/TEST/panels/v1\0'+canonical([label,x])
    def custom(role):return b'SOVEREIGN/TEST/r31/v1\0'+canonical([x,role])
    if i==2:
        check(x['actor']=='treasury' and x['kind']=='transfer' and q['amount']==100 and q['fee']==9,'debit terms')
        debit=b'CRYPTOGENESIS/transaction/v1\0'+canonical(x)
        signatures(g['accounts']['treasury']['policy'],tx['signatures'],debit)
        votes(gov,tx['approvals'],debit)
        print('PASS treasury custody and governor quorum',digest('block',body))
    if i==3:
        for role,s in [('pause',tx['signatures']),('restore',tx['proof']['restore'])]:
            signatures(g['founder_authority']['policy'],s,panel(role))
        signatures(g['accounts']['founder']['policy'],tx['proof']['wallet_mandate'],panel('personal-custody-and-appointment-only'))
        signatures(g['accounts']['founder']['policy'],tx['proof']['owners']['founder'],
                   b'SOVEREIGN/TEST/procedure/v1\0'+canonical(['owners','founder',x]))
    if i==4:
        signatures(g['accounts'][q['sender']]['policy'],tx['signatures'],custom('request'))
        votes(r['identity'],tx['proof'],panel('receipt'))
    if i==5:
        votes(r['identity'],tx['approvals'],panel('identity'))
        votes(r['custody'],tx['proof'],panel('custody-review'))
    if i in (6,7,11,12,13):
        for k in ('certification','confirmation'):votes(r[k],tx['approvals'][k],panel(k))
        signatures(route['witness_policy'],tx['signatures'],panel('event'))
    if i in (7,12):notice=body['timestamp']
    if i in (11,13):
        margin=g['certified_time']['max_staleness']
        check(body['timestamp']-margin>=((notice+margin)//86400+15)*86400,'notice')
        votes(r['custody'],tx['proof']['owners']['founder'],panel('appointment-only'))
        group=gov if i==11 else readers
        old,new=q['appointment']
        del group[old]
        group[new]=r['reserves'][q['role']]['policy']
    if i==16:
        for k in ('identity','custody'):votes(r[k],tx['proof'][k],panel('wallet-'+k))
        signatures(q['replacement'],tx['proof']['possession'],custom('wallet-possession'))
        signatures(route['policy'],tx['signatures'],custom('holder'))
        votes(gov,tx['approvals'],custom('governors'))
    if 18<=i<=26:
        m=b'SOVEREIGN/constitutional-founder/institutional-decision/v1\0'+canonical(x)
        signatures(route['policy'],tx['signatures'],m)
        votes(gov,tx['approvals'],m)
        for k,roster in [('reviewers',readers),('participants',g['validators'])]:
            votes(roster,tx['proof'][k],b'SOVEREIGN/continuity-amendment/v1\0'+canonical([k,x]))
        if i in (18,21,24):
            a,beta=q['proposal']['reports']
            check([(a,beta)==(15,240),(a&beta)==255,a+beta==300 and 2*a+beta!=7][(i-18)//3],'predecessor rule')
    prev=digest('block',body)
    blocks.append(b)
check(prev==tip,'tip')
print('PASS independent public certificate, selected authority, timing and predecessor checks',origin)
chain=StandardNativeLedger(g,StandardCrypto())
for i,b in enumerate(blocks,1):
    chain.commit(b)
    s=chain.state
    a=s['founder_authority']
    if i==1:veto=a['vetoes']
    if i==2:
        accounts=s['accounts']
        mandates=a['reserve_mandates']
        check(mandates['treasury']['spent_atoms']==109,'debit')
    if i==3:before=a
    if i in (4,5):check(before==a,'petition power')
    if i==16:accounts['founder']['policy']=b['body']['transactions'][0]['body']['payload']['replacement']
    if i>=2:check(s['accounts']==accounts and a['reserve_mandates']==mandates,'title and obligations')
    check(sum(v['balance'] for v in s['accounts'].values())==10**18,'supply')
    check(veto and a['vetoes']==veto and a['identity']==g['founder_authority']['identity']
          and a['generation']==(1 if i<15 else 2),'office')
    check(a['continuity']['revision']==max(0,min(3,(i-17)//3)),'rule')
    print(i,b['body']['transactions'][0]['body']['payload'].get('decision','transfer'),chain.state_commitment())
check(chain.state_commitment()==state and chain.tip==tip and s['r31']['stopped'] and len(s['r31']['receipts'])==2,'terminal')
print('PASS signer-free native replay',chain.height,installed_host())
