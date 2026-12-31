"""Independent, read-only check of the two historical Connected014 releases.

Usage: python3 replay_flywheel.py DIRECTORY. Supply unmodified GitHub Actions
publication-gate and published-operation ZIPs named <artifact ID>.zip under
DIRECTORY, per flywheel.json. No source from either archive is executed.
"""
import hashlib, io, json, sys, zipfile
from pathlib import Path
from collections import Counter

def sha(data):
    return hashlib.sha256(data).hexdigest()

def check(predicate, context):
    if not predicate:
        raise ValueError(context)

def archive(data, expected):
    check(sha(data)==expected, 'archive identity')
    bundle=zipfile.ZipFile(io.BytesIO(data))
    check(len(bundle.namelist())==len(set(bundle.namelist())), 'duplicate names')
    return bundle

def reconcile(w):
    acct=w['owned_account']
    ledger=acct['ledger']
    config=ledger['config']
    opening=config['opening']
    actions=ledger['actions']
    check(config['currency']=='simulated-microUSD' and opening==5000000000, 'scope')
    digest=sha(json.dumps(actions,sort_keys=True,separators=(',',':')).encode())
    check(digest==ledger['actions_sha256']==acct['snapshot']['actions_sha256'],'action digest')
    spent=collected=tail=held=reserved=refunds=0
    orders, wallets, plans, costs, events, states={},{},{},{},set(),{}
    prior=actions[0]['before']
    def balance(s):
        cash=opening+collected-spent
        available=cash-reserved-held-config['working']-tail
        for k,v in dict(cash=cash, expenses=spent, expensePaid=spent, revenue=collected,
                        collections=collected, profit=collected-spent, custodyReserve=held,
                        reservedInvestment=reserved, tailReserve=tail, available=available,
                        payables=0, workingCapital=config['working']).items():
            check(s[k]==v,(k,v,s[k]))
        check(min(cash,available,held,reserved)>=0,'overdraft')
    balance(prior)
    for seq,i in enumerate(actions):
        check(i['seq']==seq and i['before']==prior,'broken sequence')
        op,b=i['op'],i['args']
        k=b.get('id')
        if op=='wallet':
            check(b['buyer'] not in wallets,'duplicate wallet')
            wallets[b['buyer']]=b['amount']
        elif op=='offer':
            check(k not in orders and wallets.pop(b['buyer'])==b['price']>0,'order')
            orders[k]=b['price']
            states[k]='offer'
        elif op=='event':
            event=b['action']
            prev={'consent':'offer','fund':'consent','prepare':'fund','release':'prepare','refund':'prepare'}
            check(b['event_id'] not in events and states[k]==prev[event],'lifecycle')
            events.add(b['event_id'])
            states[k]=event
            if event=='fund':
                held+=orders[k]
            elif event=='release':
                held-=orders[k]
                collected+=orders[k]
                tail+=orders[k]+200000  # Historical principal plus contingent late-debit fee
            elif event=='refund':
                held-=orders[k]
                refunds+=orders[k]
        elif op=='reserve':
            check(k not in plans and k not in costs and prior['unrestrictedEarned']>=b['amount']>0,'earnings')
            plans[k]=b['amount']
            reserved+=b['amount']
        elif op in ('finish','cost'):
            check(k not in costs and b['amount']>=0,'duplicate expense')
            if op=='finish':
                check(plans.pop(k)==b['amount'],'reservation')
                reserved-=b['amount']
            costs[k]=b['amount']
            spent+=b['amount']
        else:
            raise ValueError(op)
        prior=i['after']
        balance(prior)
    check(not wallets and not plans and not held and not reserved,'outstanding')
    check(w['summary']==ledger['summary']==prior==acct['snapshot']['summary'],'close')
    check(len({i['id'] for i in w['costs']})==len(costs) and [i['amount'] for i in w['costs']]==list(costs.values()),'expenses')
    check(len(orders)==len(w['orders'])==len(ledger['invoices'])==w['accepted_jobs'],'coverage')
    check({i['id']:i['price'] for i in w['orders']}==orders,'orders')
    check({i['order']:i['amount'] for i in ledger['invoices']}==orders,'invoices')
    for i in ledger['invoices']:
        check(i['state']=={'release':'PAID','refund':'VOID_OR_DISPUTED'}[states[i['order']]] and i['receivable']==0,'invoice')
    for i in w['orders']:
        check(i['outcome']=={'release':'SETTLED','refund':'REFUNDED'}[states[i['id']]],'outcome')
    paid=Counter(states.values())['release']
    check(paid==w['paid_jobs'] and w['actual_collections']==w['actual_customers']==0 and w['actual_profit'] is None,'scope')
    return dict(actions=len(actions),action_digest=digest,settled=paid,refunded=len(orders)-paid,
                returned_principal=refunds,opening=opening,collections=collected,expenses=spent,
                profit=collected-spent,tail=tail,working=config['working'],cash=prior['cash'],
                available=prior['available'],unrestricted_earned=prior['unrestrictedEarned'],
                reserves=sum(i['op']=='reserve' for i in actions),reserved_at_close=reserved,
                outstanding_custody=held,receivables=0,payables=0)

def verify(rel,root):
    def get(key):
        pin=rel['artifact_pins'][key]
        return archive((root/(str(pin['id'])+'.zip')).read_bytes(),pin['sha256'])
    gate,op=get('gate'),get('operation')
    assets={n:sha(gate.read(n)) for n in gate.namelist()}
    check(assets==rel['assets']==json.loads(op.read('RELEASE_DOWNLOAD.json'))['files'],'publication')
    manifest=json.loads(gate.read('RELEASE_MANIFEST.json'))
    prefix='downloaded-release-operation/'
    run=json.loads(op.read(prefix+'DOWNLOADED_RELEASE_RUN.json'))
    check(run['accepted'] and run['actual_release_download'] and run['completed_resume_financially_unchanged'],'operation')
    check(run['source_commit']==manifest['source_commit']==rel['tag_commit']==rel['merge'],'source')
    check(len(run['commands'])==6 and all(c['returncode']==0 for c in run['commands']),'six commands')
    archive_ref=run['downloaded_operation_package']
    z=archive(op.read(prefix+archive_ref['path']),archive_ref['sha256'])
    report=json.loads(z.read('REPORT.json'))
    check(report['source_sha256']==manifest['source_sha256']==run['source_sha256'],'report')
    check(report['worlds']==len(report['worlds_index'])==8,'coverage')
    rows={}
    for item in report['worlds_index']:
        name=item['task']['id']
        path='worlds/'+name+'/'
        data=z.read(path+'RESULT.json')
        check(name not in rows and sha(data.strip())==item['result_sha256'],'result')
        world=json.loads(data)
        check(world['source']['sha256']==run['source_sha256'],'world')
        row=reconcile(world)
        audit=json.loads(z.read(path+'AUDIT.json'))
        check(audit['accepted'] and audit['native_actions_sha256']==row['action_digest'],'audit')
        rows[name]=row
    check(len(report['comparisons']['pairs'])==4,'pairs')
    for pair in report['comparisons']['pairs']:
        prefix='-'.join(map(str,pair['identity'][:2]))+'-'
        for measure,key in [('settled','collected_delivery_delta'),('collections','collections_delta_microUSD'),('profit','profit_delta_microUSD')]:
            check(rows[prefix+'growth'][measure]-rows[prefix+'baseline'][measure]==pair[key],'contrast')
    return dict(pr=rel['pr'],source_sha256=run['source_sha256'],release_files=len(assets),
                operation_sha256=archive_ref['sha256'],unit='simulated-microUSD',worlds=rows)

if __name__=='__main__':
    base=Path(__file__).resolve().parent
    source=json.loads((base/'flywheel.json').read_text())
    output=[verify(rel,Path(sys.argv[1])) for rel in source['history']]
    print(json.dumps(output,ensure_ascii=False,indent=1,sort_keys=True))
