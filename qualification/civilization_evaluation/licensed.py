"""Authenticate the exact buyer's acquired native right and replay the original covered physical incident."""
import argparse
from datetime import datetime,timezone
from pathlib import Path
import json
from cryptogenesis.submission import transaction_id
from qualification.native_history import observe_history
from sovereign_compute import omega_assets
from .common import data,file_hash,require,save
from .portable_sources import open_projection
from .replay import verify_stage


def verify(operation,held_pin,expected_pin,expected_proof,packet,buyer_readback,buyer_readback_sha256,output):
    require(file_hash(held_pin)==expected_pin and file_hash(operation/'commerce/licensed-operating-proof.json')==expected_proof and file_hash(buyer_readback)==buyer_readback_sha256,'independent operator/buyer commitment differs')
    head=data(held_pin);genesis=data(operation/'genesis.json');proof=data(operation/'commerce/licensed-operating-proof.json');sale=data(operation/'commerce/purchase.json')['settlement'];r=data(packet/'stages/FC-C/FC-C.json');readback=data(buyer_readback);txids={}
    def remember(state,block):
        if block:txids[state.height]=[transaction_id(x) for x in block['body']['transactions']]
    begin=datetime.now(timezone.utc).isoformat();chain=observe_history(operation/'genesis.json',operation/'seals',head,remember)
    require(head['height']==27 and chain.tip==head['block_id'] and chain.state_commitment()==head['state_root'] and sale['height']==26 and sale['transaction'] in txids[26] and sale['buyer']=='sponsor-2' and sale['paid_test_units']==12000,'externally retained buyer payment/checkpoint differs')
    require('0f53c49889fdf718f4bf91dc7b52273d86ec69c3be58d0a8d753ae42d8c8db21' in txids[27],'registered paid-right native invocation absent')
    pins={'chain_id':head['chain_id'],'height':27,'tip':head['block_id'],'root':head['state_root']};buyer=chain.state['accounts']['sponsor-2']['compute_id'];unlicensed=chain.state['accounts']['sponsor-3']['compute_id']
    right=omega_assets.verify(proof,genesis=genesis,pins=pins,principal=buyer)['principal'];other=omega_assets.verify(proof,genesis=genesis,pins=pins,principal=unlicensed)['principal']; require(right['can_operate'] and right['licence_active'] and right['operation_sequence']==1 and not other['can_operate'],'substituted principal or inactive entitlement')
    require(proof['description']['extensions']['civilization.origin']['instrument_sha256']==r['instrument_sha256'],'licence does not cover this exact independently qualified instrument')
    restored=verify_stage(packet/'stages/FC-C',open_projection(packet/'corpus'),rerun_solvers=True);require(restored['cases']==1 and restored['decision']=='GO' and restored['physically_verified_bytes']==r['productive_service']['written_and_rehashed_output_bytes'] and restored['wire']==r['productive_service']['total_wire_bytes'],'new authorized service does not reconstruct the original accepted delivery')
    result={'schema':'sovereign.civilization.licensed-physical-reproduction.v1','started_utc':begin,'finished_utc':datetime.now(timezone.utc).isoformat(),'received_funded_head_sha256':expected_pin,'received_operating_proof_sha256':expected_proof,'after_enrolled_buyer_replay_sha256':buyer_readback_sha256,'original_FC_C_sha256':file_hash(packet/'stages/FC-C/FC-C.json'),'original_delivery_sha256':r['delivery_sha256'],'native_asset':r['matched_references']['native_asset'],'registered_solver_sha256':r['instrument_sha256'],'holder':'sponsor-2','holder_compute_id':buyer,'qualified_native_height':27,'verified_transaction_ids':{'sale':txids[26],'invocation':txids[27]},'holder_right':right,'unlicensed_control_refused':not other['can_operate'],'fresh_actual_recipient':restored,'productive_service':r['productive_service'],'new_orders':0,'new_fees':0,'external_financial_receipts':0,'administrators':1};save(output,result);return result


if __name__=='__main__':
    p=argparse.ArgumentParser();
    for k in ('operation','held-pin','packet','buyer-readback','output'):p.add_argument('--'+k,type=Path,required=True)
    for k in ('expected-pin','expected-proof','buyer-readback-sha256'):p.add_argument('--'+k,required=True)
    print(json.dumps(verify(**vars(p.parse_args())),sort_keys=True))
