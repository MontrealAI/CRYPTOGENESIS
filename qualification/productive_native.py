"""Certify and independently replay a neutral meter, operating licence, sale-funded research and retained successor."""
from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis import commission_archive, frontier_institution as institution, ledger, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification import institution_fixture as fixture, productive_frontier as research
from qualification.native_history import NativeHistory,seal_reader
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import monetary_review, native, native_sdk, omega_assets, omega_campaign, omega_capital, omega_commerce

# Illustrative service consideration and experiment budgets in the named TEST asset.
SELLER,BUYER,BENEFICIARY='worker-0','sponsor-0','worker-1'
STAGES=('commission-meter','accept-meter','register-meter','quote','buy','operate-meter','assign-sale','commission-peak',
        'accept-peak','register-peak','operate-peak')
PRICE,SHARE=19,7


def require(truth,reason):
    if not truth: raise ValueError(reason)


def pins(chain):
    return {'chain_id':chain.chain_id,'height':chain.height,'tip':chain.tip,'root':chain.state_commitment()}


def order(stage):
    specification=research.terms(stage)
    terms={'job':'public-study-'+stage,'payee':SELLER,'beneficiary':BENEFICIARY,'category':'verification' if stage=='meter' else 'improvement',
           'deadline':40,'amount':5 if stage=='meter' else SHARE,'work_id':specification['work_id'],'criteria':specification['criteria_sha256']}
    if stage=='peak': terms['funding']='sponsored'
    return terms


def document(chain,stage,receipt):
    doc=dict(receipt['artifact']); identity=institution.job_id(order(stage)['job'], 'sponsored' if stage=='peak' else institution.ENDOWMENT)
    doc['qualification']={'job':identity,'spec':digest('sov-sponsored-criteria-v1',receipt['criteria_sha256']),
                          'evidence':digest('sov-sponsored-evidence-v1',receipt['evidence_sha256'])}
    if stage=='peak':
        predecessor=omega_assets.asset_id(chain.chain_id,1);doc.update(predecessor=predecessor,dependencies=[predecessor])
    return doc


def _asset(chain,action,actor,contract,fields):
    proposal=omega_assets.prepare(chain,actor,action,contract,fields)['proposal']
    return chain.transaction('compute',actor,proposal['payload'],valid_for=1)


def review(chain,index,stage,data,keys=None):
    receipt=data['receipts'][stage]; job=order(stage)['job']; view=monetary_review.inspect_claim(chain,job,receipt)
    if keys is not None:
        affiliations=[SELLER,BENEFICIARY,*chain.genesis['omega_reserve']['reviewers'][:2]]
        data['endorsements'][stage]=[monetary_review.sign_fragment(chain,view,view['review_id'],who,keys[who]) for who in affiliations]
    try:
        monetary_review.assemble(chain,view,data['endorsements'][stage][:-1],archive_index=index)
    except ValueError as error:
        require('reviewer' in str(error).lower() or 'threshold' in str(error).lower(), 'unexpected incomplete-quorum refusal')
    else:
        raise ValueError('incomplete reviewer quorum admitted a scientific award')
    return monetary_review.assemble(chain,view,data['endorsements'][stage],archive_index=index)


def intent(chain,index,label,data):
    if label.startswith('commission-'):
        stage=label.partition('-')[2]; terms=order(stage)
        payload=institution.prepare(chain,index,'research' if stage=='meter' else 'prize',research.hash_record(terms),[terms])
        return chain.transaction(institution.ISSUE,'governance',payload)
    if label.startswith('register-') or label.startswith('operate-'):
        action,_,stage=label.partition('-'); contract=1 if stage=='meter' else 2
        if action=='register':return _asset(chain,action,SELLER,contract,{'description':document(chain,stage,data['receipts'][stage])})
        return _asset(chain,action,BUYER if stage=='meter' else SELLER,contract,{'capability':1})
    if label=='quote':return _asset(chain,'quote-licence',SELLER,1,dict(recipient=BUYER,rights=['operate'],until=38,exclusive=False,revocable=False,price=PRICE,deadline=25))
    if label=='buy':
        doc=document(chain,'meter',data['receipts']['meter'])
        return _asset(chain,'buy-licence',BUYER,1,{'quote':omega_assets.inspect(chain,1,doc,account=BUYER)['principal']['paid_quote']})
    if label=='assign-sale':return chain.transaction('fund_contributions',SELLER,{'source':'commercial','amount':SHARE,'receipt':data['sale']},valid_for=1)
    raise ValueError('unknown productive action')


def operating(chain,stage,receipt,packet,folder,harness):
    actor,contract=(BUYER,1) if stage=='meter' else (SELLER,2)
    doc=document(chain,stage,receipt); view=omega_assets.inspect(chain,contract,doc,account=actor)
    txn=transaction_id(packet); proof=native_sdk.record_proof(chain,'receipts',txn)
    application=native_sdk.verify_record_proof(proof,chain.state_commitment(),'receipts',txn)
    require(view['principal']['can_operate'] and view['principal']['operation_sequence']==1 and view['qualification']=='exact-settled-job'
            and application['status']=='committed' and application['height']==chain.height
            and {'contract':contract,'kind':omega_assets.OPS['operate'],'values':[view['principal']['id'],1]} in application['events'],
            'certified operating permission, settled Job or instrument invocation differs')
    if stage=='meter':require(view['principal']['licence_active'],'buyer lacks its purchased operating licence')
    result=research.verify(folder,harness,last=stage)[stage]
    require(result==receipt,'operated local instrument differs from ledger-reviewed scientific evidence')
    return {'transaction':txn,'asset':view['id'],'operator':actor,'outcome_sha256':result['outcome_sha256'],'physical_commands':0}


def duplicate_sale_refusal(chain,packet,sale):
    body=chain.transaction('fund_contributions',SELLER,{'source':'commercial','amount':1,'receipt':sale})
    require(packet['body']==body,'wrong repeated-assignment control')
    chain._authorize(chain.state['accounts'][SELLER]['policy'],packet['signatures'],ledger.tx_message(body),chain.state['retired_families'])
    try:
        chain.prepare_block([packet])
    except ValueError as error:
        require('unassigned realized native seller proceeds' in str(error),'unexpected repeat-assignment refusal')
        return
    raise ValueError('native protocol admitted a second assignment of the same sale')


def run(folder,harness,catalogue=None):
    folder.mkdir(parents=True);(folder/'seals').mkdir();crypto,seats,keys,genesis=fixture.material()
    omega_campaign.policies(genesis)['native_compute']['omega_commerce']=omega_commerce.PROFILE
    genesis[omega_capital.FIELD]=omega_capital.PROFILE
    chain=StandardNativeLedger(genesis,crypto); committee=SealingFixture(chain,seats,keys)
    wallet.write_json(folder/'genesis.json',genesis);index=commission_archive.Index()
    data={'receipts':{},'endorsements':{},'operations':{}}
    for label in STAGES:
        if label.startswith('accept-'):
            stage=label.partition('-')[2];data['receipts'][stage]=research.build(folder/stage,harness,catalogue,last=stage)[stage]
            packet=review(chain,index,stage,data,keys)
        else:
            body=intent(chain,index,label,data)
            if label.startswith('commission-'):
                packet=fixture.govern(chain,keys,body['kind'],body['payload'],'program-cash' if label.endswith('peak') else None)
            else:
                packet=ledger.envelope(body,fixture.sign(chain,keys,body['actor'],ledger.tx_message(body)))
        committee.include(packet);chain=committee.ledger;index.record(packet,chain.height)
        wallet.write_json(folder/'seals'/f'{chain.height:08d}.json',committee.seals[-1]);committee.seals.clear()
        if label=='buy':data['sale']=transaction_id(packet);wallet.write_json(folder/'purchase.json',omega_commerce.purchase_receipt(chain,packet))
        if label=='assign-sale':
            negative=fixture.signed(chain,keys,'fund_contributions',SELLER,{'source':'commercial','amount':1,'receipt':data['sale']})
            duplicate_sale_refusal(chain,negative,data['sale']);wallet.write_json(folder/'duplicate-sale-refusal.json',negative)
        if label.startswith('operate-'):
            stage=label.partition('-')[2];data['operations'][stage]=operating(chain,stage,data['receipts'][stage],packet,folder/stage,harness)
    wallet.write_json(folder/'review.json',data['endorsements']);wallet.write_json(folder/'operations.json',data['operations']);wallet.write_json(folder/'pins.json',pins(chain))
    return verify(folder,harness,pins(chain))


def verify(folder,harness,expected):
    genesis=wallet.read_json(folder/'genesis.json'); history=NativeHistory(genesis,expected['chain_id'],seal_reader(folder/'seals'))
    chain=history.ledger;index=commission_archive.Index();initial=sum(row['balance'] for row in genesis['accounts'].values());initial_pot=genesis['omega_reserve']['account']
    data={'receipts':{},'endorsements':wallet.read_json(folder/'review.json')}; operations={}
    require(expected['height']==len(STAGES) and 'financial_authority' not in genesis,'unexpected terminal cutoff or financial authority')
    require({p.name for p in (folder/'seals').iterdir()}=={f'{i:08d}.json' for i in range(1,len(STAGES)+1)},'history has missing or trailing certificates')
    for height,label in enumerate(STAGES,1):
        seal=history.read_seal(height);entries=seal['native_block']['body']['transactions'];require(len(entries)==1,'unexpected work in certified block');packet=entries[0]
        if label.startswith('accept-'):
            stage=label.partition('-')[2];data['receipts'][stage]=research.verify(folder/stage,harness,last=stage)[stage]
            require(review(chain,index,stage,data)==packet,'reward differs from reviewed science, authorization or archive proof')
        else:require(intent(chain,index,label,data)==packet['body'],'operation differs from reviewed transaction')
        before=chain.state; key=transaction_id(packet)
        from cryptogenesis.ledger import block_id
        chain,_=history.advance(height,block_id(seal['native_block']['body']));index.record(packet,height)
        st=chain.state;accounts=st['accounts'];require(initial==sum(v['balance'] for v in accounts.values())+native.locked_supply(st),'supply conservation failed')
        if label=='buy':
            receipt=omega_commerce.purchase_receipt(chain,packet);require(receipt==wallet.read_json(folder/'purchase.json') and receipt['settlement']['paid_test_units']==PRICE
                  and accounts[SELLER]['balance']-before['accounts'][SELLER]['balance']==PRICE,'native sale proceeds differ');data['sale']=key
        if label=='assign-sale':
            require(st['contribution_pool']['sale_assignments']=={data['sale']:SHARE},'sale assignment differs')
            duplicate_sale_refusal(chain,wallet.read_json(folder/'duplicate-sale-refusal.json'),data['sale'])
        if label.startswith('operate-'):
            stage=label.partition('-')[2];operations[stage]=operating(chain,stage,data['receipts'][stage],packet,folder/stage,harness)
    require(operations==wallet.read_json(folder/'operations.json') and pins(chain)==expected and index.root==st['omega_reserve']['archive']['root'],'scope, receipts, operations or terminal head differs')
    require(st['omega_reserve']['paid']==order('meter')['amount'] and accounts[initial_pot]['balance']==genesis['accounts'][initial_pot]['balance']-order('meter')['amount']
        and st['contribution_pool']['funded']=={'commercial':str(SHARE),'treasury':'0','voluntary':'0'} and st['contribution_pool']['paid']==str(SHARE),'source or reward totals differ')
    return {'status':'verified','height':chain.height,'scope':'valueless controlled test with separately keyed roles on one host',
            'original_test_award':order('meter')['amount'],'sale_test_units':PRICE,'sale_funded_successor_test_units':SHARE,
            'incomplete_quorums_refused':2,'duplicate_sale_assignment_refused':True,
            'external_customers':0,'external_revenue':0,'physical_device_commands':0,'operations':operations,'pins':expected}


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__);parser.add_argument('action',choices=['run','verify']);parser.add_argument('folder',type=Path)
    parser.add_argument('--harness',required=True,type=Path);parser.add_argument('--catalogue',type=Path);parser.add_argument('--pins',type=Path);args=parser.parse_args()
    if args.action=='verify' and args.pins is None:parser.error('supply an independent terminal --pins witness')
    result=run(args.folder,args.harness,args.catalogue) if args.action=='run' else verify(args.folder,args.harness,wallet.read_json(args.pins));print(canonical(result).decode('ascii'))
