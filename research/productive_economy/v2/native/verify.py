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
import subprocess, sys

R=Path(__file__).resolve().parent
WORK=R.parent/'work'
SOURCE='e182f87cda44834c68e74d972fd1a9135703f575'
FLY='ee2d08580578eef0b6042d8393e8376df99952f6'
def c(tag,value):
    return digest('alpha-omega-repair-'+tag+'-v2',value)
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
    source={n:sha(R/n) for n in ['terms.json','produce.py','source-lock.json']}
    source.update({n:sha(WORK/n) for n in ['range.py','check.py']})
    source['work.json']=sha(WORK/'terms.json')
    require(source==r['inputs']==read(root/'plan.json'),'modified producer or terms')
    records={}
    with closing(NativeHistory(g,head['chain_id'],seal_reader(root/'seals'),backend=Observer())) as history:
        from reread import advance
        advance(history,head['height'],head['tip'])
        chain=history.ledger
        require(chain.state_commitment()==head['root'],'end state')
        state=chain.state
        doc=r['description']
        require(doc['implementation']==omega_assets.artifact_commitment(WORK/'range.py'),'asset changed')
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
        for i,(row,batch) in enumerate(zip(r['orders'],['A','B','C'])):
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
            location=root/batch/'repair.bin'
            tests=json.loads(subprocess.check_output([sys.executable,'-B',str(WORK/'check.py'),batch,str(location)]))
            require(tests['status']=='PASS' and tests['sha256']==sha(location)==product['sha256'],'wrong parity file')
            require(tests['bytes']==len(location.read_bytes())==product['bytes'] and
                    tests['bytes']<=row['policy']['limits']['evidence_bytes'],'delivery size')
            require(sum(row['test_ns'][1:])<=row['policy']['limits']['verification_cpu_ms']*1000000,'verification CPU')
            if (WORK/(batch+'.repair')).exists():
                require((WORK/(batch+'.repair')).read_bytes()==location.read_bytes(),'second build differs')
            require(tests==row['tests'],'unreproducible delivery')
            ev=row['evidence']
            eid=fc.evidence_id(a,ev,row['salt'])
            require(ev['outputs']==c('outputs',[batch,tests['sha256']]) and
                    ev['inputs']==c('inventory',[batch,source['work.json']]) and
                    ev['measurements']==c('measurement',product) and ev['artifact']==c('code',source['range.py']) and
                    ev['costs']==c('cost',source['terms.json']) and ev['adverse']==c('tested',source['check.py']) and
                    ev['attribution']==c('builder',[a['worker'],FLY]) and ev['availability']==c('delivery',batch),'evidence')
            decision=row['decision']
            require(decision['approve'] and decision['review']==c('review',tests) and decision['reviewer']==a['arbiter' if batch=='B' else 'reviewer'],'review')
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
                      for j,p in zip([1,3,4,9,10],phases,strict=True)}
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
            by_name[batch]=dict(height=paid,amount=job['amount'],payment=prev['transaction'],artifact=tests['sha256'],
                                review=row['decision']['reviewer'],qualified=True)
        jobs=state['compute']['jobs']
        require(len(jobs)==9 and len(r['reviews'])==4,'missing service or principal')
        require(head['height']==56 and jobs['check-B']['status']=='refunded' and
                jobs['check-B']['reason']=='worker-cancelled' and not jobs['check-B']['evidence'],'unstarted review')
        damaged=bytearray((root/'C'/'repair.bin').read_bytes())
        damaged[0]^=1
        bad=jobs['deficient']
        damaged_digest=c('damaged',sha256(damaged).hexdigest())
        claim=dict(job='deficient',spec=c('reject-control',[source,'C']),evidence=damaged_digest)
        require(bad['evidence']==damaged_digest and bad['spec']==claim['spec'] and bad['amount']==64 and
                bad['status']=='refunded' and bad['reason']=='expired','bad Job refund')
        missed=subprocess.run([sys.executable,'-B','-c','import sys,check;check.check("C",sys.stdin.buffer.read())'],
                              input=bytes(damaged),capture_output=True,cwd=WORK)
        receipt={'status':'FAIL','reason':'independent parity check'}
        require(missed.returncode and missed.stderr.rstrip().endswith(b'ValueError: independent parity check')
                and r['deficient']==receipt and bad['verdict']==c('rejected',[claim,receipt]),'failed negative case')
        reports=[]
        for entry,label,main,who in zip(r['reviews'],['A','backup','C','D'],
              [*r['orders'],None],['reviewer-0','arbiter','reviewer-3','reviewer-3'],strict=True):
            ident='check-'+label
            service=jobs[ident]
            jid=main['job'] if main else 'deficient'
            job=jobs[jid]
            report=main['tests'] if main else receipt
            src=job['verdict']
            expected=dict(job=ident,worker=who,reviewer='worker-3',arbiter='reviewer-1',
                          amount=90,expires=75,spec=c('review-duty',[source,jid,label,who]))
            evidence=dict(job=ident,spec=expected['spec'],evidence=c('review-return',[jid,src,report]))
            require(entry['job']==jid and entry['duty']==expected and entry['witness']==evidence and
                    entry['decision']==src and service['sponsor']=='sponsor-1' and service['status']=='settled'
                    and all(expected[k]==service[k] for k in expected if k!='job')
                    and evidence['evidence']==service['evidence'] and service['verdict']==c('supervise',evidence),
                    'service delivery')
            at,pay=records[entry['payment']['transaction']]
            require(pay['payload']['action']=='job_settle' and pay['payload']['input']=={'job':ident} and
                    pay['actor']==who and entry['payment']['height']==at,'review payment identity')
            reserve,=[i for i,b in records.values() if b['payload'].get('action')=='job_commission'
                      and b['payload']['input']['job']==ident]
            action,=[i for i,b in records.values() if b['payload'].get('action')=='job_review'
                      and b['actor']==who and b['payload']['input']['job']==jid]
            submitted,=[i for i,b in records.values() if b['payload'].get('action') in ('job_submit','economic_act')
                        and b['payload']['input'].get('request',b['payload']['input']).get('job')==jid]
            require(reserve<submitted<action<at,'unfunded or premature review')
            reports.append(dict(duty=ident,examiner=who,earned=90,ref=entry['payment']['transaction'],
                                funded=reserve,reviewed=action,paid=at))
        require(jobs[r['orders'][1]['job']]['challenge'] and by_name['C']['height']>jobs[r['orders'][2]['job']]['expires'],
                'appeal or delayed settlement')
        require(r['restart']['tip']==ledger.block_id(history.blocks[45]['body']) and
                r['restart']['root']==history.blocks[45]['body']['state_root'] and r['restart']['height']==46 and
                r['restart']['chain_id']==head['chain_id'],'restored checkpoint')
        return dict(reports=reports,scope='TEST only. Technical acceptance, account-level authority and ordered receipts.',status='PASS',
                    source=source,owner_version=2,paid=by_name,head=head,active_research_licences=2)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('expected_pin_sha256')
    args=p.parse_args()
    print(json.dumps(verify(args.root,args.expected_pin_sha256),indent=2,sort_keys=True))
