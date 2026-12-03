"""Prospective FC-X receiver: the zero-byte order cannot obtain its one absent original seal."""
import argparse
import hashlib
import hmac
import json
from pathlib import Path
import time
import tempfile
from zipfile import ZipFile

from .common import CONTRACT_SHA, canonical, contract, data, digest, file_hash, require, save
from .conventional import solve
from .exact import optimum


def execute(args):
    terms=contract();stage='FC-X'; started=time.time_ns()
    require(not args.output.exists(), 'stage output already exists')
    funding=data(args.funding);pin=data(args.pin);mission=data(args.mission)
    require(funding['head']==pin and pin['height']==4 and funding['only_commissions'], 'actual first funding required')
    require(mission['evaluation']['contract_sha256']==CONTRACT_SHA and mission['evaluation']['population_commitment']==terms['population_commitment'], 'wrong funded mission')
    require(file_hash(args.pin)==args.pin_sha256 and mission['evaluation']['populations'][stage]==terms['stage_population_sha256'][stage], 'externally held checkpoint or stage differs')
    require(file_hash(args.archive)==terms['public_inputs']['domain_archive_sha256'], 'wrong original source archive')
    salt=args.stage_salt.read_bytes()
    require(digest(salt)==terms['stage_population_sha256'][stage], 'wrong sealed stage entropy')
    draw=hashlib.sha256(salt+b'\0'+b'0').digest(); height=1+int.from_bytes(draw,'big')%5; ident='seal-'+str(height)
    stagepath=args.output; stagepath.mkdir(parents=True); proof=[]
    from qualification.native_history import observe_history
    with ZipFile(args.archive) as archive, tempfile.TemporaryDirectory() as temp:
        root=Path(temp);seals=root/'seals';seals.mkdir(); (root/'genesis.json').write_bytes(archive.read('genesis.json'))
        for h in range(1,6):
            name=f'seals/{h:08}.json'; (root/name).write_bytes(archive.read(name))
        source=archive.read(f'seals/{height:08}.json'); head_bytes=archive.read('head.json'); head=json.loads(head_bytes)
        require(digest(head_bytes)==terms['public_inputs']['domain_head_sha256'], 'native checkpoint changed')
        ledger=observe_history(root/'genesis.json',seals,head,lambda state,block:proof.append({'height':state.height,'tip':state.tip})); require(ledger.height==5 and ledger.tip==head['block_id'],'incomplete signed native ancestry')
    n=len(source); h=digest(source); case={'schema':'sovereign.civilization.recovery-case.v1','stage':'parent','case_id':'FC-X-000','budget_bytes':0,'targets':[{'id':ident,'bytes':n,'sha256':h}],'receivers':[{'id':'disconnected','have':[],'want':[ident]}],'offers':[{'id':'original','sha256':h,'bytes':n,'available':True,'recipients':['disconnected'],'fixed_bytes':32,'wire_cap':n+32,'members':[{'id':ident,'offset':0,'length':n,'codec':'raw','representation_sha256':h}]}]}
    expected={'status':'infeasible','unserved':[{'receiver':'disconnected','target':ident}]}
    require(solve(case)==expected and optimum(case) is None, 'independent solvers did not establish impossibility')
    safe=dict(case,budget_bytes=n+32); pos=solve(safe); require(pos['status']=='complete' and optimum(safe)==n+32, 'same supply fails positive control')
    delivered=source[pos['requests'][0]['offset']:pos['requests'][0]['offset']+pos['requests'][0]['length']]; require(digest(delivered)==h,'physical positive body changed')
    save(stagepath/'case.json',case); save(stagepath/'plan.json',expected);save(stagepath/'positive-control-plan.json',pos)
    save(stagepath/'funded-head.json',pin);(stagepath/'funded-head.json').write_bytes(args.pin.read_bytes())
    save(stagepath/'technical-report.json',{'schema':'sovereign.civilization.zero-source-proof.v1','stage':'FC-X','case_sha256':digest(canonical(case)),'native_archive_sha256':file_hash(args.archive),'native_checkpoint_sha256':digest(head_bytes),'native_history':proof,'original_selected':{'member':f'seals/{height:08}.json','sha256':h,'bytes':n},'receiver_attested_initial_objects':0,'minimum_response_plus_framing':n+32,'permitted_global_bytes':0,'two_implementations_agree':True,'negative_plan':expected,'positive_only_changed_budget':n+32,'positive_control_response_sha256':digest(delivered),'positive_control_body_bytes':len(delivered),'promised_delivery_bytes':0,'technical_classification':'correct infeasible','stage_entropy_hex':salt.hex(),'source_readback_and_proof_elapsed_ns':time.time_ns()-started})
    instrument=file_hash(Path(__file__).resolve());delivery=digest(canonical({'delivered':[],'unserved':expected['unserved']}));save(stagepath/'delivery.json',{'delivered':[],'unserved':expected['unserved']})
    receipt={'schema':'sovereign.civilization.evaluation-receipt.v1','stage':stage,'contract_sha256':CONTRACT_SHA,'population_commitment':terms['population_commitment'],'stage_population_sha256':terms['stage_population_sha256'][stage],'funding_checkpoint_sha256':file_hash(args.pin),'reviewer_address':'reviewer-3','instrument_sha256':instrument,'parent_sha256':None,'delivery_sha256':delivery,'evaluation_sha256':file_hash(stagepath/'technical-report.json'),'decision':'NO-GO','eligible':False,'correctness':{'classification_correct':True,'complete_delivery':False,'verified_native_blocks':5,'missing_originals':1},'complete_resource_usage':{'promised_source_wire_bytes':0,'positive_control_body_bytes':len(delivered),'verification_elapsed_ns':time.time_ns()-started},'comparison':{'hi_ghs':'infeasible','independent_exhaustive':'infeasible','single_changed_budget':'positive'},'matched_references':{'raw_funded_receipt_sha256':file_hash(args.funding),'funded_mission_sha256':file_hash(args.mission),'original_domain_head':terms['public_inputs']['domain_head_sha256']},'authority_scope':'One organization, independent technical verification only; no delivery, no paid entitlement, native refund requires its own signed action.'}
    save(stagepath/'FC-X.json',receipt); print(json.dumps({'receipt':file_hash(stagepath/'FC-X.json'),'decision':receipt['decision'],'missing':ident,'actual_source_bytes':n,'native_blocks':5}))


if __name__=='__main__':
    p=argparse.ArgumentParser();
    for name in ('funding','pin','mission','archive','stage-salt','output'): p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--pin-sha256',required=True);execute(p.parse_args())
