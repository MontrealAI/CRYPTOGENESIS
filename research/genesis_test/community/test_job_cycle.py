"""Private TEST only. Fresh volatile keys, one administrator, simulated verdicts.
The separate replay command consumes public files and an external history pin.
"""
import json
import os
from pathlib import Path
import sys
import time
from hashlib import sha256
from cryptogenesis import archive, codec, history, history_renewal, ledger, sdk, submission, wallet, wallet_network
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture

CONFIG = dict(profile='sovereign-native-compute-valueless-v1',base_fee=3,fuel_price=1)
BALANCES = dict.fromkeys(('sponsor','reader-a','reader-b','review','judge'),60)
BALANCES.update(fees=0,recipient=0)
PLAN = '1bdc1bd51edb2acabd437835350355715dafe87559273fd3e92a30de437e866b'


def check(ok,why):
    if not ok:
        raise ValueError(why)


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def contract(lab,inputs):
    check(sha(lab/'reducer.json')==PLAN,'wrong Lab plan')
    plan=json.loads((lab/'reducer.json').read_bytes())
    asset=plan['asset']
    for name,pin in {**asset['sources'],'verify.html':asset['code'],'TERMS.md':asset['terms'],
                     'observations.json':asset['measurement']}.items():
        check(sha(lab/name)==pin,'changed asset '+name)
    result={}
    for m,row in zip('AB',plan['simulated'],strict=True):
        folder=inputs/m
        receipt=folder/'payment-h7.jsonl'
        tx=json.loads(receipt.read_bytes().splitlines()[0])['id']
        spec=codec.digest('test-receipt-terms-v1',dict(terms_sha256=asset['terms'],mission=m,
                          expected=tx,anchor=sha(folder/'trust.json')))
        evidence=codec.digest('test-receipt-asset-v1',dict(spec=spec,asset=asset,proof=sha(receipt)))
        name='receipt-'+m.lower()
        verdict=codec.digest('fixture-decision-v1',dict(job=name,spec=spec,evidence=evidence))
        check((spec,evidence,verdict)==(row['spec'],row['evidence'],row['verdict']),'wrong mission')
        result[name]=row
    return result


def use_reader(lab,inputs,m,chromium,refs):
    from playwright.sync_api import sync_playwright
    folder=inputs/m
    h,amount,locale=(4,7,'en-CA') if m=='A' else (6,3,'fr-CA')
    anchor=folder/'trust.json'
    profile=json.loads(anchor.read_bytes())['profile']
    proof=folder/'payment-h7.jsonl'
    tx=json.loads(proof.read_bytes().splitlines()[0])['id']
    ref=refs.read_text().splitlines()['AB'.index(m)]
    check(ref.split()==['TEST1',sha(anchor),wallet_network.profile_pin(profile),tx,'7'],'reference mismatch')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=str(chromium))
        page=browser.new_page(offline=True,locale=locale)
        page.goto((lab/'verify.html').resolve().as_uri())
        page.fill('#ref',ref)
        for k,v in [('anchor',anchor),('proof',proof),('old',folder/f'payment-h{h}.jsonl')]:
            page.set_input_files('#'+k,v)
        page.click('#run')
        page.wait_for_selector('#status:is([data-state=pass],[data-state=error])',timeout=120000)
        text=page.inner_text('#out')
        check(page.is_visible('#save') and all(t in text for t in (tx,str(amount)+' TEST','9 TEST',
              'seat-d → seat-e')) and f'{h} → 7' in page.inner_text('#status'),'Lab reader '+page.inner_text('#status'))
        with page.expect_download() as d:
            page.click('#save')
        check(sha(d.value.path())==sha(proof),'export mismatch')
        browser.close()


def generate(out,lab,inputs,chromium,refs):
    os.umask(0o077)
    plan=contract(lab,inputs)
    out.mkdir()
    c=StandardCrypto()
    seats=('seat-a','seat-b','seat-c','seat-d')
    new='seat-aa'
    gov=tuple('gov-'+str(i) for i in range(4))
    keys={k:wallet.new_keys(c,ledger.PQ_ONLY_ALGORITHMS) for k in (*BALANCES,*gov,*seats,new)}
    def policy(k):
        return ledger.make_policy(keys[k].values())
    g=ledger.make_genesis({n:dict(balance=b,policy=policy(n)) for n,b in BALANCES.items()},
        {n:policy(n) for n in seats},name='Isolated productive cycle TEST',pq_only=True,
        validator_replacement=True,native_rounds=True,sustained_rounds=True,
        governors={n:policy(n) for n in gov},native_asset=dict(symbol='TEST',decimals=0),
        native_fees=dict(collector='fees',transfer=9,registration=14))
    g['native_compute']=CONFIG
    fx=SealingFixture(StandardNativeLedger(g,c),seats,{n:keys[n] for n in (*seats,new)})
    chain=fx.ledger.chain_id
    wp,wk=history_renewal._fixture_policy(chain,1,ledger.PQ_ONLY_ALGORITHMS,c)
    profile=dict(schema=wallet_network.PROFILE,chain_id=chain,genesis=g,witness_policy=wp,
                 witness_pin=history.policy_digest(wp),minimum_height=1)
    wallet.write_json(out/'profile.json',profile)

    def include(item):
        fx.include(item)
        seal=fx.seals[-1]
        current=fx.ledger
        h=current.height
        now=int(time.time())
        statement=dict(schema=history.STATEMENT,chain_id=chain,policy_digest=profile['witness_pin'],
            policy_version=1,height=h,block_id=current.tip,state_root=current.state_commitment(),
            issued_at=now,valid_until=now+wp['maximum_age_seconds'])
        cp=history.assemble([history._sign(n,wk[n],statement,wp,c) for n in list(wk)[:wp['witness_threshold']]])
        for name,data in [(f'seal-{h}',seal),(f'block-{h}',seal['native_block']),(str(h),cp),('head',cp)]:
            wallet.write_json(out/(name+'.json'),data,replace=name=='head')
        print(h,item['body']['payload'].get('action',item['body']['kind']),sdk.native_supply(current),flush=True)

    def restore():
        restored=StandardNativeLedger(g,c)
        for h in range(1,wallet.read_json(out/'head.json')['statement']['height']+1):
            restored=verify_certified(restored,wallet.read_json(out/f'seal-{h}.json'))
            check(sdk.native_supply(restored)['total']=='300','drift')
        check(restored.tip==fx.ledger.tip and restored.state==fx.ledger.state,'recovery')
        fx.ledger=restored

    def signed(actor,payload,kind='compute'):
        tx=fx.ledger.transaction(kind,actor,payload)
        return ledger.envelope(tx,wallet.sign_message(c,keys[actor],ledger.tx_message(tx)))

    def refuse(item,reason):
        before=fx.ledger.state_commitment()
        try:
            fx.ledger.prepare_block([item])
        except ledger.LedgerError as e:
            check(reason in str(e) and before==fx.ledger.state_commitment(),'unexpected refusal '+str(e))
            print('REFUSED',str(e),flush=True)
        else:
            raise ValueError('unexpected success')

    def job(actor,action,data):
        return signed(actor,dict(action='job_'+action,input=data))

    for m,(name,row) in zip('AB',plan.items(),strict=True):
        worker=row['worker']
        target=dict(job=name)
        terms=dict(target,**{k:row[k] for k in ('worker','reviewer','arbiter','amount','spec','expires')})
        check(terms['expires']==fx.ledger.height+251,'deadline')
        include(job('sponsor','commission',terms))
        if m=='A':
            before=fx.ledger.state['compute']['jobs']
            tx=fx.ledger.transaction('replace_validator','governance',
                dict(incoming=new,outgoing=seats[0],policy=policy(new)))
            include(ledger.envelope(tx,proof=wallet.sign_message(c,keys[new],ledger.proof_message(tx)),
                approvals={n:wallet.sign_message(c,keys[n],ledger.tx_message(tx)) for n in gov[:3]}))
            fx.roles=tuple(sorted(fx.ledger.state['validators']))
            restore()
            check(fx.ledger.state['compute']['jobs']==before and before[name]['escrow']==15,'lost escrow')
        check(contract(lab,inputs)==plan,'asset drift')
        use_reader(lab,inputs,m,chromium,refs)
        submission_data=dict(target,spec=row['spec'],evidence=row['evidence'])
        if m=='B':
            refuse(job(worker,'submit',dict(submission_data,spec=plan['receipt-a']['spec'])),'frozen')
        include(job(worker,'submit',submission_data))
        vote=dict(submission_data,verdict=row['verdict'])
        refuse(job(worker,'review',dict(vote,approve=True)),'named reviewer')
        include(job('review','review',dict(vote,approve=True)))
        refuse(job(worker,'settle',target),'not eligible')
        refuse(job('sponsor','accept',dict(vote,evidence=row['spec'])),'exact approved')
        include(job('sponsor','accept',vote))
        item=job(worker,'settle',target)
        include(item)
        # Simulate loss of the reply. Recover from persisted certificates before retry.
        restore()
        refuse(item,'stale account nonce')
        refuse(job(worker,'settle',target),'already resolved')
        refuse(job('sponsor','refund',target),'already resolved')
        check(fx.ledger.state['compute']['jobs'][name]==row,'unexpected payout')
    include(signed('sponsor',dict(to='recipient',amount=7),'transfer'))
    archive.write_archive(out/'history.jsonl',g,[s['native_block'] for s in fx.seals])
    print('PUBLIC PIN',sha256(codec.canonical(dict(profile=profile,first=wallet.read_json(out/'1.json'),
          head=wallet.read_json(out/'head.json')))).hexdigest())


if __name__=='__main__':
    generate(*map(Path,sys.argv[1:]))
