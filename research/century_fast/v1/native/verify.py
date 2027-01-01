"""Independent R3.18 TEST public proof reader. No producer import.
Python 3 + OpenSSL >=3.5. --native also reconstructs complete native state.
"""
import argparse, base64, csv, hashlib, json, subprocess, tempfile, zipfile
from pathlib import Path
from datetime import datetime, timezone
from copy import deepcopy
from collections import Counter
HERE=Path(__file__).resolve().parent
EDITION='ec014c285cc6d027032bebac26a2057db791bb56eba25cd7014383c3a7e3b843'
OS=b'OS/isolated-test/1\0'
FAMILIES={'ml-dsa-65','slh-dsa-sha2-128f'}
START={'personal':52200000,'ecosystem':150000000,'security':200000000,'frontier':500000000,'treasury':97800000,'fees':0,'provider':0}
def check(v,msg):
    if not v: raise ValueError(msg)
def wire(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')
def digest(kind,x):
    b=b'CRYPTOGENESIS/digest/v1\0'+kind.encode('ascii')+b'\0'+wire(x)
    return hashlib.sha384(b).hexdigest()+':'+hashlib.sha3_384(b).hexdigest()
def reject(fn):
    try: fn()
    except ValueError: return
    raise RuntimeError('altered proof unexpectedly accepted')
def extract(path):
    with path.open(encoding='utf8',newline='') as f:
        rows=list(csv.DictReader(f))
    check(len(rows)==1200 and [int(r['t']) for r in rows]==list(range(1200)),'calendar')
    d=next(int(r['t']) for r in rows if 'delegation' in r['event'].split('|'))
    samples=[]
    for month in [0,6,36,407,480,481,1199]:
        r=rows[month]
        check(r['date']==f'{2027+month//12}-{month%12+1:02}','wrong date')
        check(int(r['accepted'])>=int(r['onchain'])>=0 and (int(r['onchain'])==0)==(month==480),'eligibility')
        samples.append(dict(date=r['date'],t=month,accepted=int(r['accepted']),onchain=int(r['onchain']),
                            feeAtoms=int(r['feeAtoms']),unitAtoms=int(r['unitAtoms'])))
    return dict(delegation=d,samples=samples)

def replay(folder,data,native,tmp,origin,tip,evp=False):
    if evp:
        from cryptogenesis.crypto import OpenSSLCrypto
        backend=OpenSSLCrypto()
        check(backend.memory is not None,'explicit OpenSSL EVP library required')
    summary=json.loads((folder/'run.json').read_text())
    terms=extract(data)
    pin=hashlib.sha256(wire(terms)).hexdigest()
    check(summary['projection']==terms and summary['projection_sha256']==pin,'input changed')
    check(origin==summary['origin'] and tip==summary['tip'],'external pins')
    archive=folder/'proof.zip'
    check(hashlib.sha256(archive.read_bytes()).hexdigest()==summary['proof_sha256'],'proof digest')
    z=zipfile.ZipFile(archive)
    count=Counter()
    def read(name):
        entry=z.getinfo(str(name))
        check(entry.file_size<=2**21,'oversize')
        b=z.read(entry);x=json.loads(b);check(wire(x)==b,'noncanonical');return x
    def signed(policy,signatures,msg,category):
        check(set(signatures)==set(policy['keys'])==FAMILIES and policy['threshold']==2,'PQ pair required')
        (tmp/'body').write_bytes(msg)
        for suite in sorted(FAMILIES):
            key=base64.b64decode(policy['keys'][suite],validate=True)
            sig=base64.b64decode(signatures[suite],validate=True)
            check((len(sig),len(key))==((3309,1974) if suite=='ml-dsa-65' else (17088,50)),'suite sizes')
            if evp:
                check(backend.verify(suite,policy['keys'][suite],signatures[suite],msg),'original refused')
                bad=base64.b64encode(bytes([sig[0]^1])+sig[1:]).decode('ascii')
                check(not backend.verify(suite,policy['keys'][suite],bad,msg),'mutation accepted')
                count[category]+=1
                continue
            (tmp/'public.der').write_bytes(key)
            for i in (0,1):
                (tmp/'sig').write_bytes(bytes([sig[0]^i])+sig[1:])
                status=subprocess.run(['openssl','pkeyutl','-verify','-pubin','-rawin','-keyform','DER',
                    '-inkey','public.der','-in','body','-sigfile','sig','-pkeyopt','context-string:CRYPTOGENESIS-v1'],
                    cwd=tmp,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
                check(status.returncode==i,'component verification or mutation test failed')
            count[category]+=1
    bound=read('bound.json'); env=bound['envelope']; inst=env['instrument']; gen=inst['genesis']
    check(bound['edition']==inst['edition']==EDITION and inst['profile']=='constitutional-test','scope')
    check(digest('os-instrument',inst)==bound['origin']==origin,'origin mismatch')
    prior=read('opening-prior');start=prior['record']
    check(prior=={k:inst['opening'][k] for k in ['record','prior','signatures']},'prior mismatch')
    check(digest('os-test-prior',start)==prior['prior'] and start['mode']=='zero' and not start['releaseAllowed'],'prior')
    bal={k:v*10**9 for k,v in START.items()}
    check(bal=={k:v['balance'] for k,v in gen['accounts'].items()},'opening allocation')
    policies={k:v['policy'] for k,v in gen['accounts'].items()}
    roster=gen['validators'].copy()
    cp=inst['checkpoint_policies'];cpid=digest('composed-consensus-witness-policies',cp)
    policies.update(inst['roles']);policies.update(start['owners']); policies.update(roster)
    check(len(cp)==3 and len(roster)==4,'wrong quorum profile')
    check(set(prior['signatures'])=={'identity','witness'} and set(start['unanimousSeal'])<=set(env['signatures']),'opening signers')
    for who,pair in prior['signatures'].items():signed(policies[who],pair,OS+wire([who,start]),'opening')
    for who,pair in env['signatures'].items():signed(policies[who],pair,OS+wire([who,inst]),'opening')
    for who,policy in cp.items():
        signed(policy,env['checkpoint_proofs'][who],b'R318/membership/checkpoint-possession/1\0'+wire([origin,who]),'opening')
    if native:
        from membership_lab import BoundLedger, verify_checkpoint
        ledger=BoundLedger(bound)
    schedule=['owner','sponsor_account','sponsor_account','transfer','transfer']+['appoint']*4+[
      'transfer','set_recovery','recover','validatorhandoff','transfer','transfer','mandate','authorize','earn','loss',
      'settle','return','freeze','loss','return']+['restore']*6+['renew','transfer','observe']
    months=[0]*4+[6]+[terms['delegation']]*4+[36,36,96,144,407]+[481]*17+[1199,1200]
    check(len(z.namelist())==len(schedule)+2 and len(summary['observations'])==len(schedule)==summary['height'],'length')
    cohorts={s['t']:s for s in terms['samples']}
    parent=origin;seen=set();restored=set();old=None;mutations=0;effects=0;payments=[]
    nonces=Counter()
    for h,key in enumerate(schedule,1):
        row=read(h);block=row['block'];body=block['body'];tx,=body['transactions'];op=tx['body'];kind=op['kind']
        month=months[h-1]
        check(op.get('action',kind)==key and body['height']==h and body['chain_id']==origin and body['parent_hash']==parent,'lineage')
        check(len(block['certificate'])==3 and set(block['certificate'])<=set(roster),'predecessor')
        for who,pair in block['certificate'].items():
            signed(roster[who],pair,b'CRYPTOGENESIS/finality/v1\0'+wire(body),'validator')
        if kind=='isolated-operating':
            d=op['data']; names=policies.copy()
            utc=int(datetime(2027+month//12,1+month%12,1,tzinfo=timezone.utc).timestamp())
            check(op['utc']==utc and op['origin']==origin and op['parent']==parent and op['height']==h,'decision boundary')
            if 'policy' in d:names['incoming']=d['policy']
            if key=='renew':names.update({'next-'+k:v for k,v in d['backups'].items()})
            check(set(op['admission']['roles'])<=set(tx['signatures']),'required roles')
            for who,pair in tx['signatures'].items():signed(names[who],pair,OS+wire([who,op]),'operating')
            if key=='owner':
                check(d['ref']==pin and d['recipient']=='provider' and d['fee']==9,'projection binding')
                bal['personal']-=d['amount']+9;bal['provider']+=d['amount'];bal['fees']+=9
            elif key=='appoint':policies[d['seat']]=d['policy']
            elif key=='validatorhandoff':
                check(d['outgoing']=='v1' and d['incoming']=='v5' and 'v1' in block['certificate'],'member change')
                roster.pop('v1');roster['v5']=d['policy'];policies['v5']=d['policy']
            elif key=='restore':
                check(d['target'] not in restored and policies[d['target']]!=d['policy'],'credential restoration')
                restored.add(d['target']);policies[d['target']]=d['policy']
            elif key=='settle':
                check((d['amount'],d['fee'],d['recipient'],d['claim'])==(100,9,'provider','verified'),'reserve terms')
                bal['security']-=109;bal['provider']+=100;bal['fees']+=9;effects+=1
        else:
            actor=op['actor'];d=op['payload']
            check(op['chain_id']==origin and op['nonce']==nonces[actor] and op['valid_until']>=h,'nonce')
            nonces[actor]+=1
            signed(policies['backup' if key=='recover' else actor],tx['signatures'],b'CRYPTOGENESIS/transaction/v1\0'+wire(op),'participant')
            if key!='transfer':
                signed(d['policy'],tx['proof'],b'CRYPTOGENESIS/possession/v1\0'+wire(op),'possession')
            if key=='sponsor_account':
                check(d['account'] not in bal and actor=='provider' and d['fee']==14,'sponsorship')
                policies[d['account']]=d['policy'];bal[d['account']]=d['amount']
                bal[actor]-=d['amount']+14;bal['fees']+=14
            elif key=='set_recovery':policies['backup']=d['policy']
            elif key=='recover':policies[actor]=d['policy'];policies.pop('backup')
            elif key=='transfer':
                s=cohorts[month]
                check(actor=='buyer' and d==dict(to='seller',amount=s['unitAtoms'],fee=s['feeAtoms']) and s['onchain']>0,'settlement')
                check(wire(op) not in seen and month not in payments,'duplicate settlement')
                seen.add(wire(op));payments.append(month)
                bal[actor]-=d['amount']+d['fee'];bal['seller']+=d['amount'];bal['fees']+=d['fee']
                if h==4:old=tx
        parent=digest('block',body)
        check(row['receipt']==dict(block_hash=parent,height=h,state_root=body['state_root'],transactions=1),'receipt')
        if h==4:check(parent==summary['first_payment_tip'],'first payment changed')
        w=row['checkpoint']
        check(w['claim']==dict(origin=origin,roster=cpid,height=h,tip=parent,state=body['state_root']),'checkpoint')
        check(len(w['proof'])==2 and set(w['proof'])<=set(cp),'checkpoint quorum')
        for who,pair in w['proof'].items():
            signed(cp[who],pair,b'R318/composed/checkpoint/1\0'+wire(w['claim']),'checkpoint')
        o=summary['observations'][h-1]
        check(o['action']==key and o['height']==h and o['month']==month and o['proof_bytes']==len(wire(row)) and
              o['block_bytes']==len(wire(block)) and o['certificate_bytes']==len(wire(block['certificate'])) and
              o['checkpoint_bytes']==len(wire(w)),'measurement')
        check(sum(bal.values())==10**18 and min(bal.values())>=0,'conservation')
        if native:
            if h in (4,15):
                short=deepcopy(block);short['certificate'].pop(next(iter(short['certificate'])))
                reject(lambda:ledger.commit(short));mutations+=1
            if h==13:
                bad=deepcopy(tx);bad['signatures'].pop('founder')
                reject(lambda:ledger.prepare_block([bad]));mutations+=1
            check(ledger.commit(block)==row['receipt'],'native receipt')
            verify_checkpoint(ledger,w,None,cpid)
            check(bal=={k:v['balance'] for k,v in ledger.state['accounts'].items()},'independent balance deltas')
            check(roster==ledger.state['validators'],'roster')
            if h>=9:
                p=ledger.state['operating'];check(p['first']==p['retired']==9,'renewed founding power')
            if h in (4,14,15,33):
                reject(lambda:ledger.prepare_block([old]));mutations+=1
                short=deepcopy(w);short['proof'].pop(next(iter(short['proof'])))
                reject(lambda:verify_checkpoint(ledger,short,None,cpid));mutations+=1
    check(effects==1 and payments==[0,6,36,407,481,1199] and bal['buyer']==0 and parent==tip,'terminal')
    check(restored=={'founder','personal','ecosystem','security','frontier','treasury'},'restoration scope')
    return dict(origin=origin,tip=tip,scope=('OpenSSL EVP' if evp else 'OpenSSL CLI')+(' and native state replay' if native else ' and independent cash flow only'),
                blocks=len(schedule),checkpoints=len(schedule),payment_months=payments,no_settlement_month=480,
                restored=sorted(restored),signature_components=dict(count),accepted=sum(count.values()),
                altered_refused=sum(count.values()),native_negative_tests=mutations,
                final_balances_atoms=bal,independent_balance_checks=len(schedule),supply_atoms=sum(bal.values()))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--folder',type=Path,default=HERE)
    p.add_argument('--data',type=Path,default=HERE.parent/'data/fast.csv')
    p.add_argument('--native',action='store_true')
    p.add_argument('--evp',action='store_true')
    p.add_argument('--origin',required=True);p.add_argument('--tip',required=True)
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(replay(a.folder,a.data,a.native,Path(tmp),a.origin,a.tip,a.evp),indent=2))
