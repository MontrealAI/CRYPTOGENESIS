"""Read-only checks on private V5, reporting only aggregate transition counts.
Run check_history.py and v5_signatures.py separately on these same records.
"""
from pathlib import Path
from check_history import check,digest
import json,sys

def run(root,report):
    ref=json.loads(report.read_bytes())
    head=ref['origin']
    s=json.loads((root/'summary.json').read_bytes())
    paid={};ready={};grants={};pending={};held=set();effects=set();lost=False;processed=0
    handoffs=renewals=restorations=links=0
    original=None
    current=None;before=None
    for h in range(1,1954):
        row=json.loads((root/str(h)).read_bytes())
        b=row['block']['body']
        check(b['parent_hash']==head and b['height']==h and b['chain_id']==ref['origin'],'discontinuity')
        head=digest('block',b);check(head==row['receipt']['block_hash'],'receipt')
        op=b['transactions'][0]['body']
        k=op.get('action',op['kind'])
        if h==8:
            check(k=='transfer' and op['payload']['amount']==888 and head==ref['original_payment_block_id']==s['initial_payment_tip'],'H8')
            original=head
        if h>8:
            check(original==ref['original_payment_block_id'],'original lineage')
            links+=1
        if k in ('validatorhandoff','freeze','restore','renew','loss','return'):
            check(h>8 and before==row['balances'],'ownership changed in transition')
            handoffs+=k=='validatorhandoff';renewals+=k=='renew';restorations+=k=='restore'
        before=row['balances']
        if op['kind']!='isolated-operating':continue
        d=op['data']
        if k=='freeze':
            check(current is None,'overlapping renewal')
            current=set()
        elif k=='restore':
            check(current is not None and d['target'] not in current,'duplicate restoration')
            current.add(d['target'])
        elif k=='renew':
            check(current=={'founder','frontier','security','ecosystem','treasury','personal'},'missing coverage')
            current=None
        elif k=='authorize':
            check(d['id'] not in grants,'grant replay')
            grants[d['id']]=d
        elif k=='earn':
            name=d['claim'];g=grants[d['id']]
            check(name not in pending and name not in paid and g['amount']==d['amount'] and g['fee']==d['fee'],'claim terms')
            pending[name]=(g,h)
        elif k=='loss':
            check(not lost,'nested absence')
            lost=True
            held.update(pending)
        elif k=='return':
            check(lost,'no preceding loss')
            lost=False
        elif k=='settle':
            name=d['claim'];g,earned=pending.pop(name)
            check(earned<h and name in held and name not in paid and d['effect'] not in effects,'unearned or replayed claim')
            check(all(g[f]==d[f] for f in ('amount','fee','recipient')),'changed payment terms')
            check(g['independence']==lost,'wrong service disposition')
            effects.add(d['effect']);paid[name] = (g['independence'],h,g['payer'])
    check(head==ref['tip'] and not pending and not lost and current is None,'terminal')
    check(paid=={x['claim']:(x['independent'],x['paid'],x['payer']) for x in s['claims']},'summary conflict')
    check((handoffs,renewals,restorations)==(34,33,198),'continuity totals')
    return dict(scope='Private V5 history. Aggregate only. Signed link and disposition checks, separate from native replay.',
        original_payment_height=8,amount_atoms=888,successive_links_after_payment=links,
        balance_preserving_validator_handoffs=handoffs,balance_preserving_credentials=restorations,
        complete_recovery_generations=renewals,unique_settled_effects=len(effects),
        independent_during_loss=sum(v[0] for v in paid.values()),
        dependent_after_return=sum(not v[0] for v in paid.values()),unpaid_at_close=len(pending))

if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2))
