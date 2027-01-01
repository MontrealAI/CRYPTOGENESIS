"""Second path from signed native history to delivered bytes and retained rights."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import argparse, json
from cryptogenesis import wallet, ledger
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification.native_history import NativeHistory, seal_reader
from sovereign_compute import frontier_capture as fc, omega_capital, omega_assets
from audit import Observer, require
import review, repair_review

R=Path(__file__).resolve().parent
SOURCE='e182f87cda44834c68e74d972fd1a9135703f575'
FLY='ee2d08580578eef0b6042d8393e8376df99952f6'
def c(tag,value):
    return digest('alpha-omega-repair-'+tag+'-v1',value)
def read(path):
    return json.loads(path.read_bytes())
def sha(path):
    return sha256(path.read_bytes()).hexdigest()
def verify(root,expected):
    head=read(root/'pin.json')
    require(sha(root/'pin.json')==expected,'wrong independently supplied pin')
    g=wallet.read_json(root/'genesis.json')
    r=read(root/'results.json')
    terms=read(R/'terms.json')
    require('financial_authority' not in g and g['native_asset']==dict(symbol='TEST',decimals=0),'wrong asset')
    require(r['pin']==head and r['foundation']==SOURCE and r['flywheel']==FLY,'source mismatch')
    source={n:sha(R/n) for n in ['pack.py','review.py','repair_review.py','work.json','acceptance.md',
                                   'repair-policy.md','terms.json','cycle.py','source-lock.json']}
    require(source==r['inputs']==read(root/'plan.json'),'modified producer or terms')
    records={}
    with closing(NativeHistory(g,head['chain_id'],seal_reader(root/'seals'),backend=Observer())) as history:
        from reread import advance
        advance(history,head['height'],head['tip'])
        chain=history.ledger
        require(chain.state_commitment()==head['root'],'end state')
        state=chain.state
        doc=r['description']
        require(doc['implementation']==omega_assets.artifact_commitment(R/'pack.py'),'asset changed')
        owner=state['accounts']['worker-0']
        require(owner['policy']['version']==2 and not owner.get('recovery') and
                'validator-0' in state['retired_validators'] and 'validator-4' in state['validators'],'continuity')
        for n,b in enumerate(history.blocks,1):
            item,=b['body']['transactions']
            tx=transaction_id(item)
            require(tx not in records,'duplicate transaction')
            records[tx]=(n,item['body'])
        require(len(r['orders'])==3 and len(r['capital'])==2,'cycle count')
        by_name={}
        prev={}
        for i,(row,batch) in enumerate(zip(r['orders'],['H05','H10','H15'])):
            a=row['agreement']
            product=row['production']
            require(row==read(root/batch/'order.json') and row['prior']==prev and a['milestone']==batch,'order')
            require(a['chain_id']==head['chain_id'] and a['source']==SOURCE and
                    a['dependencies']==([c('prior',prev)] if prev else []),'predecessor')
            require(fc.policy_id(row['policy'])==a['policy'] and fc.rights_id(row['rights'])==a['rights'],'policy')
            for tag in fc.POLICY_PINS:
                require(row['policy'][tag]==c(tag,[batch,source,prev]),'source not bound')
            for tag in fc.RIGHTS_PINS:
                require(row['rights'][tag]==c(tag,[terms['rights'],source['terms.json']]),'rights not bound')
            spec=fc.agreement_id(a)
            location=root/batch/('records.'+product['method'])
            tests=[review.review(batch,location),repair_review.review(batch,root/batch/'repair.xor')]
            require(tests==row['tests'],'unreproducible delivery')
            ev=row['evidence']
            eid=fc.evidence_id(a,ev,row['salt'])
            require(ev['outputs']==c('outputs',[tests[0]['sha256'],tests[1]['sha256']]) and
                    ev['inputs']==c('inventory',[batch,source['work.json']]) and
                    ev['measurements']==c('measurement',product) and ev['artifact']==c('code',source['pack.py']) and
                    ev['costs']==c('cost',source['terms.json']) and ev['adverse']==c('tested',product['attempts']) and
                    ev['attribution']==c('builder',[a['worker'],FLY]) and ev['availability']==c('delivery',batch),'evidence')
            decision=row['decision']
            require(decision['approve'] and decision['review']==c('review',tests) and decision['reviewer']==a['reviewer'],'review')
            job=state['compute']['jobs'][row['job']]
            require(job['spec']==spec and job['evidence']==eid and job['verdict']==fc.verdict_id(a,eid,decision)
                    and job['status']=='settled' and job['escrow']==0 and
                    all(job[k]==a[k] for k in ('sponsor','worker','reviewer','arbiter','amount','expires')),'native order')
            funded,fbody=records[row['funding']['transaction']]
            paid,pbody=records[row['payment']['transaction']]
            require(funded<paid and pbody['payload']['action']=='job_settle' and
                    pbody['payload']['input']=={'job':row['job']},'payment')
            if not i:
                phases=['commission','submit','review','accept','settle']
                refs={p:dict(height=j,transaction=transaction_id(history.blocks[j-1]['body']['transactions'][0]))
                      for j,p in enumerate(phases,1)}
                packet=fc.certificate(history,a,ev,row['salt'],decision,refs)
                fc.verify(history,fc._head(chain),SOURCE,packet,policy=row['policy'],rights=row['rights'])
                require(doc['qualification']==dict(job=row['job'],spec=spec,evidence=eid) and doc['rights']==a['rights'],'unqualified asset')
            else:
                allocation=r['capital'][i-1]
                purchase=allocation['purchase']['transaction']
                buy,bbody=records[purchase]
                require(buy<funded and bbody['actor']==allocation['buyer'] and
                        fbody['payload']['input']['purchase']==purchase and row['job']==omega_capital.job_id(purchase),'capital source')
                proof=omega_capital.inspect(chain,purchase)
                require(proof['basis']==allocation['allocation']['basis'] and proof['status']=='settled'
                        and proof['basis']['cost_evidence']==source['terms.json'],'cost basis')
                view=omega_assets.inspect(chain,1,doc,account=allocation['buyer'])
                require(view['principal']['licence_active'] and view['principal']['operation_sequence']==1 and
                        view['owner_id']==owner['compute_id'] and view['qualification']=='exact-settled-job','active rights')
                require(allocation['free_before']<job['amount'],'liquidity counterfactual unsupported')
            prev=dict(transaction=row['payment']['transaction'],method=product['method'],job=row['job'])
            by_name[batch]=dict(height=paid,amount=job['amount'],payment=prev['transaction'],archive=tests[0]['sha256'],
                                shard=tests[1]['sha256'],qualified=True)
        return dict(scope='TEST only. Technical acceptance, account-level authority and ordered receipts.',status='PASS',
                    source=source,owner_version=2,paid=by_name,head=head,active_research_licences=2)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('expected_pin_sha256')
    args=p.parse_args()
    print(json.dumps(verify(args.root,args.expected_pin_sha256),indent=2,sort_keys=True))
