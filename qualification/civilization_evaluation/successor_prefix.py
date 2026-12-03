"""Authenticate the real sale-funded scientific escrow, prior refused role and authorized retained-byte recovery."""
from argparse import ArgumentParser
from pathlib import Path
from cryptogenesis.submission import transaction_id
from qualification.native_history import observe_history
from sovereign_compute import omega_capital
from .common import CONTRACT_SHA,contract,data,file_hash,require,save


def verify(campaign,initial_pin,successor_pin,recall,retained,eligibility):
    base=data(initial_pin);anchor=data(successor_pin);funded=data(campaign/'successor/funding-receipt.json');obs=data(campaign/'successor/observed-funding.json');change=data(campaign/'successor/prospective-dual-review-amendment.json');declined=data(campaign/'adverse/original-reserved-successor-refusal.json');admission=data(eligibility);up=data(recall);terms=contract();ids={}
    require(file_hash(initial_pin)=='ab1c97600b627f30bd305be8a59cd71e77132ed212092dd12f0b656990489131' and file_hash(successor_pin)=='0aea14a5f146ae6c8a0cabc64d511adc02ea7a34263edfbaea23dac7eac351d0' and file_hash(campaign/'successor/funding-receipt.json')=='3195556c56068086573d521c562f8d4a48e24fa822653fdb76af544f36ca3ced','wrong separately retained original or sale-funded head')
    require(funded['head']==obs['head']==anchor and funded['funded_principal']==3200 and funded['native_terms']['reviewer']=='reviewer-3' and funded['native_terms']['worker']=='worker-1' and funded['native_terms']['arbiter']=='arbiter','wrong native successor contract')
    require(change['contract_sha256']==CONTRACT_SHA and change['stage_population_sha256']==terms['stage_population_sha256']['FC-S'] and change['population_commitment']==terms['population_commitment'] and change['technical_reviewer']=='reviewer-1' and change['native_reviewer']=='reviewer-3' and change['original_refusal_sha256']==file_hash(campaign/'adverse/original-reserved-successor-refusal.json') and declined['native_successor_escrow']==0 and declined['native_head_unchanged'] is True,'prospective technical initials or historical refusal changed')
    require(file_hash(eligibility)=='8555924cab750e59d70e8ae67a16e64e9a9d6f5544392047752583df1aeee215' and file_hash(recall)=='d55e227c8a8d7c372c1be6aae36e66b2c18d06a58f5a88632eb2857275526244' and file_hash(retained)==up['authority']['instrument']=='c3b7b2a877ead17c676248eb26a6afeacc512475f2f41ee62482c02ebd668535' and up['authority']['native_head']==file_hash(successor_pin) and up['authority']['scope']==CONTRACT_SHA,'wrong actual retained property or eligible authority')
    def trace(s,b):
        if b: ids[s.height]=[transaction_id(t) for t in b['body']['transactions']]
        if s.height==4:require(s.tip==base['block_id'] and s.state_commitment()==base['state_root'],'genuine prior four-escrow bridge failed')
    chain=observe_history(campaign/'genesis.json',campaign/'seals',anchor,trace);require(chain.height==29 and chain.state_commitment()==anchor['state_root'],'fresh h29 cold reconstruction differs')
    sale=funded['sale']['transaction'];native=omega_capital.inspect(chain,sale); require(sale in ids[26] and obs['native_transaction'] in ids[29] and funded['ref']['transaction']==obs['native_transaction'] and native['status']=='open' and native['job']==funded['native_job'] and int(native['escrow_units'])==3200,'sale-to-working-sponsor entitlement does not close')
    return {'schema':'sovereign.civilization.pre-unblind-native-authority.v1','contract_sha256':CONTRACT_SHA,'stage_population_sha256':terms['stage_population_sha256']['FC-S'],'source_checkpoint_sha256':file_hash(initial_pin),'funding_checkpoint_sha256':file_hash(successor_pin),'native_funding_receipt_sha256':file_hash(campaign/'successor/funding-receipt.json'),'observed_funding_sha256':file_hash(campaign/'successor/observed-funding.json'),'actual_prior_refusal_sha256':file_hash(campaign/'adverse/original-reserved-successor-refusal.json'),'actual_prospective_amendment_sha256':file_hash(campaign/'successor/prospective-dual-review-amendment.json'),'independent_eligibility_sha256':file_hash(eligibility),'authorized_recall_sha256':file_hash(recall),'retained_instrument_sha256':file_hash(retained),'retained_bytes':retained.stat().st_size,'actual_native_job':native['job'],'funded_units':int(native['escrow_units']),'escrow_open':True,'sale_height':26,'licensed_operation_height':27,'source_supplier_height':28,'actual_sale_funded_height':29,'actual_native_finality':chain.tip,'transaction_by_height':{str(h):ids[h] for h in (26,27,28,29)},'current_roles':{'scientific':'reviewer-1','native_counter':'reviewer-3','worker':'worker-1','arbiter':'arbiter'},'separate_organizations':0}

if __name__=='__main__':
    p=ArgumentParser()
    for k in ('campaign','initial-pin','successor-pin','recall','retained','eligibility','output'):p.add_argument('--'+k,type=Path,required=True)
    args=vars(p.parse_args());out=args.pop('output');save(out,verify(**args))
