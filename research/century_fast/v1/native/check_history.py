"""Read-only structural cross-check of retained CENTURY and MILLENNIUM inputs.
Usage: python3 check_history.py HISTORY-DIRECTORY DETACHED-REFERENCE.json
No network, keys or authorizations. Signature structure is counted, not verified here.
"""
import json,sys,hashlib
from datetime import datetime,timezone
from pathlib import Path
from collections import Counter
def check(ok,why):
    if not ok:raise ValueError(why)
def wire(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')
def digest(tag,x):
    b=b'CRYPTOGENESIS/digest/v1\0'+tag.encode()+b'\0'+wire(x)
    return hashlib.sha384(b).hexdigest()+':'+hashlib.sha3_384(b).hexdigest()
def verify(root,path):
    def read(name):
        b=(root/str(name)).read_bytes();x=json.loads(b)
        check(wire(x)==b,'canonical JSON')
        return x
    ref=json.loads(path.read_text());bound=read('bound.json');s=read('summary.json')
    x=bound['envelope']['instrument'];gen=x['genesis']
    head=digest('os-instrument',x)
    check(head==bound['origin']==ref['origin']==s['origin'],'origin')
    check(ref['height']==s['height'] and ref['years']==s['years'],'extent')
    roster=set(gen['validators']);bals={k:v['balance'] for k,v in gen['accounts'].items()}
    actions=Counter();years=[];count=0;funders={};claims={}
    for h in range(1,s['height']+1):
        row=read(h);block=row['block'];b=block['body'];tx,=b['transactions'];op=tx['body'];c=block['certificate']
        check(b['height']==h and b['chain_id']==s['origin'] and b['parent_hash']==head,'chain')
        check(len(c)==3 and set(c)<=roster,'predecessor roster')
        head=digest('block',b)
        check(row['receipt']==dict(height=h,block_hash=head,transactions=1,state_root=b['state_root']),'receipt')
        bundles=list(c.values())
        if op['kind']=='isolated-operating':
            k=op['action'];d=op['data']
            bundles+=list(tx['signatures'].values())
            if k=='observe':
                year=2028+len(years)
                check(datetime.fromtimestamp(op['utc'],timezone.utc)==datetime(year,1,1,tzinfo=timezone.utc),'UTC')
                years.append(dict(year=year,height=h,tip=head,utc=op['utc']))
            if k=='authorize':funders[d['id']]=d['payer']
            if k=='earn':claims[d['claim']]=funders[d['id']]
            if k in ['owner','settle']:
                payer='personal' if k=='owner' else claims[d['claim']]
                bals[payer]-=d['amount']+d['fee'];bals[d['recipient']]+=d['amount'];bals['fees']+=d['fee']
            if k=='validatorhandoff':
                roster.remove(d['outgoing']);roster.add(d['incoming'])
        else:
            k=op['kind'];d=op['payload'];bundles.append(tx['signatures'])
            if k=='sponsor_account':
                bundles.append(tx['proof']);bals[d['account']]=d['amount']
            else:
                check(k=='transfer','type')
                bals[d['to']]+=d['amount']
                if h==8:check(d['amount']==888 and head==ref['original_payment_block_id'],'payment')
            bals[op['actor']]-=d['amount']+d['fee'];bals['fees']+=d['fee']
        actions[k]+=1
        for pair in bundles:
            check(set(pair)=={'ml-dsa-65','slh-dsa-sha2-128f'},'pair');count+=2
        actual=row['balances'] if 'balances' in row else {k:v['balance'] for k,v in row['state']['accounts'].items()}
        check(bals==actual and sum(bals.values())==10**18 and min(bals.values())>=0,'supply H'+str(h))
    check(actions==ref['action_counts'] and head==s['tip']==ref['tip'],'events and tip')
    check(years==s['annual'] and len(years)==ref['years'],'annual series')
    check(count==ref['original_post_genesis_signatures_verified'],'component count')
    return dict(scope='Independent structural readback. Components counted only. See separate native verification status.',
                origin=s['origin'],tip=head,height=h,years=len(years),components=count,independent_balance_deltas=h,
                start=2027,end=2027+len(years),actions=actions,original_payment_atoms=888,supply_atoms=sum(bals.values()),
                summary_sha256=hashlib.sha256((root/'summary.json').read_bytes()).hexdigest(),
                reference_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
if __name__=='__main__':print(json.dumps(verify(*map(Path,sys.argv[1:])),indent=2))
