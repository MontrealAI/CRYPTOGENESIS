"""Read and independently account for pinned paired and fee histories. No signer functions."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json,sys,subprocess
from cryptogenesis import ledger, wallet
from cryptogenesis.codec import digest,canonical
from cryptogenesis.submission import transaction_id
from qualification.native_history import NativeHistory,seal_reader
from qualification.tokenogenesis.native_demo import KeylessCrypto
from sovereign_compute import native_jobs,prague_state_intent
from sovereign_compute.isolated_vm import WorkerUnavailable

SOURCE='e182f87cda44834c68e74d972fd1a9135703f575'
def need(ok):
    if not ok: raise ValueError("receipt, authority or balance mismatch")

def read(root):
    g=wallet.read_json(root/'genesis.json')
    pin=wallet.read_json(root/'pin.json')
    need(pin['source']==SOURCE and g['native_asset']['symbol']=='TEST' and 'financial_authority' not in g)
    need(len(list((root/'seals').glob('*.json')))==pin['height'])
    seq=[]
    fetch=seal_reader(root/'seals')
    with closing(NativeHistory(g,pin['chain'],fetch,backend=KeylessCrypto())) as h:
        for height in range(1,pin['height']+1):
            b=fetch(height)['native_block']
            need(len(b['certificate'])==3)
            before=h.ledger.tip
            for attempt in range(5):
                try:
                    chain,_=h.advance(height,ledger.block_id(b['body']))
                    break
                except WorkerUnavailable:
                    print('Keyless worker unavailable',height,attempt+1,file=sys.stderr)
                    need(h.ledger.tip==before)
                    if attempt==4:raise
            pkt,=b['body']['transactions']
            need(chain.quorum==3 and chain.height==height and pkt['body']['chain_id']==pin['chain'])
            st=chain.state
            need(sum(x['balance'] for x in st['accounts'].values())+sum(j['escrow'] for j in st['compute']['jobs'].values())==sum(x['balance'] for x in g['accounts'].values()))
            need(all(st['accounts'][who]['policy']==record['policy'] for who,record in g['accounts'].items()))
            seq.append((chain,pkt))
        need(chain.tip==pin['tip'] and chain.state_commitment()==pin['state'])
    return seq

def cash(h):
    return {k:v['balance'] for k,v in h.state['accounts'].items()}

def binding(t,src,target,seq):
    if src==target or src!=t['source'] or target!=t['target'] or len(seq)<2:return False
    h,pkt=seq[1]
    b=pkt['body']
    return h.chain_id==src and h.height==2 and b['kind']=='transfer' and b['actor']=='member' and b['payload']==dict(to='exit',amount=10,fee=3) and h.state['accounts']['member']['policy']==t['member']

def pair(root):
    a,b=read(root/'a'),read(root/'b')
    need(len(a)==3 and len(b)==9)
    s=wallet.read_json(root/'terms.json')
    t=s['terms']
    ca,cb=a[-1][0],b[-1][0]
    src,target=ca.chain_id,cb.chain_id
    need(t==dict(source=src,target=target,service='verify member payment to exit at A height 2',
               member=ca.state['accounts']['member']['policy'],amount=10,fees=3,payer='buyer',recipient='worker',price=42,
               reviewer='reviewer',arbiter='arbiter',expires=13,unit='target TEST only'))
    need(binding(t,src,target,a) and not binding(t,src,target,a[:1]) and not binding(t,target,src,a)
         and not binding(t,src,src,a) and not binding(t,src,target,b))
    names=('donor','member','buyer','worker','reviewer','arbiter')
    seen=set()
    for who in names:
        h=ca if who in names[:2] else cb
        policy=h.state['accounts'][who]['policy']
        keys=set(policy['keys'].values())
        need(len(keys)==2 and not (keys & seen))
        seen|=keys
        h._authorize(policy,s['approvals'][who],b'OMEGA/PROSPECTIVE/SEPARATE-TEST-RECEIPT/1\0'+canonical(t),[],all_keys=True)
    need(cash(ca)==dict(exit=20,network=9,self=0,donor=0,member=0))
    need(a[0][1]['body']['kind']=='sponsor_account' and a[0][1]['body']['actor']=='donor' and
         a[0][1]['body']['payload']==dict(policy=t['member'],account='member',amount=13,fee=3))
    need(a[2][1]['body']['actor']=='self' and a[2][1]['body']['payload']==dict(to='exit',amount=10,fee=3))
    pa=a[1][0]
    txid=transaction_id(a[1][1])
    evidence=digest('test-certified-receipt',[t,pa.tip,pa.state_commitment(),txid])
    slot=digest('test-contract-slot',[t,'ordered'])[:64]
    j=native_jobs.bound_id('buyer',slot)
    unused=native_jobs.bound_id('buyer',digest('test-contract-slot',[t,'unstarted'])[:64])
    claim=dict(job=j,spec=digest('test-contract-spec',[t,'ordered']),evidence=evidence)
    required=['transfer','job_commission','job_commission','job_submit','job_review','job_refund','job_accept','job_settle','transfer']
    actors=['helper','buyer','buyer','worker','reviewer','buyer','buyer','worker','worker']
    bills=Counter()
    for i,(h,pkt) in enumerate(b):
        body=pkt['body'];pay=body['payload']
        need(body['actor']==actors[i] and pay.get('action',body['kind'])==required[i] and pay['fee']==3)
        payer=pay.get('fee_sponsor',{}).get('account',body['actor'])
        bills[payer]+=3
        need(payer==('buyer' if i==8 else body['actor']))
        need(cash(h)['network']==sum(bills.values()))
    need(b[0][1]['body']['payload']==dict(to='reviewer',amount=1,fee=3))
    need(b[2][1]['body']['payload']['input']==dict(job=j,capture_slot=slot,amount=42,expires=13,worker='worker',reviewer='reviewer',arbiter='arbiter',spec=claim['spec']))
    need(b[3][1]['body']['payload']['input']==claim)
    need(b[4][1]['body']['payload']['input']==dict(**claim,approve=True,verdict=digest('test-verified',claim)))
    need(b[5][1]['body']['payload']['input']==dict(job=unused))
    need(b[6][1]['body']['payload']['input']==dict(**claim,verdict=digest('test-verified',claim)))
    for key,status,price in [(unused,'refunded',11),(j,'settled',42)]:
        job=cb.state['compute']['jobs'][key]
        need(job['status']==status and job['amount']==price and job['escrow']==0)
    need(cb.state['compute']['jobs'][unused]['reason']=='expired' and cb.state['compute']['jobs'][unused]['evidence'] is None)
    need(cash(cb)==dict(buyer=33,worker=0,network=27,reviewer=0,helper=0,recipient=42,arbiter=3))
    need(cash(b[7][0])['worker']==42 and b[8][1]['body']['payload']['to']=='recipient' and b[8][1]['body']['payload']['amount']==42)
    return dict(origin_A=src,origin_B=target,A_receipt=txid,B_settlement=transaction_id(b[7][1]),B_delivery=transaction_id(b[8][1]),
                authority_approvals=6,negative_route_checks=4,blocks_A=3,blocks_B=9,payment=42,expired_refund=11,escrow=0,
                A_cash=cash(ca),B_cash=cash(cb),B_fees=dict(bills),fees_A=9,fees_B=27)
def meter(root):
    seq=read(root)
    need(len(seq) in (7,8))
    rows=[]
    net=Counter()
    for i,(h,pkt) in enumerate(seq[5:],6):
        b=pkt['body']; p=b['payload']
        owner=p.get('fee_sponsor',{}).get('account',b['actor'])
        need(owner==('sponsor-0' if i==6 else 'sponsor-1') and b['valid_until']==i)
        if i==7:
            receipt=h.state['compute']['receipts'][transaction_id(pkt)]
            need(receipt['evm_profile']==prague_state_intent.PROFILE and receipt['height']==i)
            gas=p['input']['gas']; used=receipt['evm']['gas_used']
            cost=3+len(p['input']['data'])//2+used
            maximum=cost+gas-used
            need(receipt['fee']==cost and p['fee']==maximum==100006 and cost<maximum)
            need(receipt['status']=='reverted' and b['actor']=='sponsor-0')
            need(receipt.get('fee_sponsor')==owner)
            debit=cost
            status=receipt['status']
        else:
            need(b['kind']=='transfer' and p['amount']==1 and p['fee']==2 and owner==b['actor'])
            need(cash(h)[p['to']]-cash(seq[i-2][0])[p['to']]==1)
            cost=maximum=2
            debit=3
            status='transfer'
        need(net[owner]+maximum<=100006)
        net[owner]+=cost
        need(cash(seq[i-2][0])[owner]-cash(h)[owner]==debit and cash(h)['collector']==sum(net.values()))
        rows.append(dict(height=i,actor=b['actor'],payer=owner,reserved=maximum,charged=cost,refund=maximum-cost,status=status))
    need(sum(r['charged'] for r in rows[1:])==net['sponsor-1'])
    return dict(chain=h.chain_id,height=len(seq),complete=len(seq)==8,rows=rows,gross=sum(r['reserved'] for r in rows),charged=sum(net.values()),payer_totals=dict(net))
if __name__=='__main__':
    need(subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==SOURCE)
    mode=sys.argv[1]
    need(mode in ('meter','pair'))
    print(json.dumps((meter if mode=='meter' else pair)(Path(sys.argv[2])),indent=2,sort_keys=True))
