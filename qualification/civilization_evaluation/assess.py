"""Issue a technically scoped funded stage report using independently metered recovery and native originals."""
import argparse
import json
from pathlib import Path
import shutil
import time
from tempfile import TemporaryDirectory

from .catalogs import Sources, certify_recovered, create_case
from .common import CONTRACT_SHA, HERE, canonical, contract, data, digest, file_hash, require, save
from .conventional import solve as conventional
from .exact import optimum
from .meter import fetch
from .runner import run


EXACT_WIRE_ERROR = "candidate billed bytes differ from the exact wire minimum"


def matches_exact_wire(physical, minimum):
    return physical["billed_bytes"] == (minimum or 0)


def adverse(case,plan,store,minimum,temp):
    import copy
    flags={}
    def must_refuse(label,fn):
        try:fn()
        except (ValueError,OSError):flags[label]=True;return
        raise ValueError('adverse proposal accepted: '+label)
    bad=copy.deepcopy(plan);bad['requests'][0]['recipients'].append('outside')
    must_refuse('unapproved_receiver',lambda:fetch(case,bad,store,temp/'bad-scope',minimum))
    must_refuse('missing_interval',lambda:fetch(case,{'status':'complete','requests':[]},store,temp/'bad-missing',minimum))
    wrong=copy.deepcopy(case);wrong['budget_bytes']+=1
    must_refuse('stale_catalog_commitment',lambda:fetch(wrong,plan,store,temp/'bad-catalog',minimum))
    order=plan['requests'][0];offer=next(p for p in case['offers'] if p['id']==order['offer']);member=next(m for m in offer['members'] if order['offset']<=m['offset'] and m['offset']+m['length']<=order['offset']+order['length'])
    pack=store/'packs'/offer['id'];offset=member['offset'];original=pack.read_bytes()
    try:
        changed=bytearray(original);changed[offset]^=1;pack.write_bytes(changed)
        must_refuse('altered_actual_representation',lambda:fetch(case,plan,store,temp/'bad-payload',minimum))
    finally:pack.write_bytes(original)
    restored=fetch(case,plan,store,temp/'restored',minimum);flags['restored_physical_bytes_pass']=restored['classification']=='verified-complete'
    return flags


def execute(args):
    terms=contract();stage=args.stage;spec=terms['stages'][stage];assert stage in ('FC-D','FC-I','FC-C')
    require(file_hash(args.solver)==args.solver_sha256 and file_hash(args.manifest)==args.manifest_sha256,'locked solver/manifest changed')
    require(not args.output.exists(),'output already exists; preserve original run')
    require(file_hash(args.pin)==args.pin_sha256,'externally held native funding checkpoint mismatch')
    funded=data(args.funding);pin=data(args.pin);mission=data(args.mission)
    require(pin==funded['head'] and pin['height']==4 and funded['total_initial_escrow']==5500 and mission['evaluation']['contract_sha256']==CONTRACT_SHA,'incorrect actual funded mission/initial prefix')
    require(mission['evaluation']['populations'][stage]==terms['stage_population_sha256'][stage],'stage population not funded')
    if stage=='FC-C':
        require(args.registration and args.registration_sha256 and file_hash(args.registration)==args.registration_sha256,'separate prior actual native registration required')
        registration=data(args.registration); origin=args.output.parent/'FC-I/FC-I.json'
        require(registration['implementation_sha256']==args.solver_sha256 and registration['exact_funded_job']==funded['escrows']['origin-instrument']['job'] and registration['technical_decision_sha256']==file_hash(origin) and registration['owner_can_operate'] is True and registration['head']['chain_id']==pin['chain_id'] and registration['head']['height']>pin['height'] and registration['qualification']=='exact-settled-job','supplied native registered asset does not qualify this exact settled instrument')
    salt=args.salt.read_bytes();require(digest(salt)==terms['stage_population_sha256'][stage],'wrong sealed phase')
    out=args.output;out.mkdir(parents=True);out_start=time.time_ns()
    enroll={'stage':stage,'contract_sha256':CONTRACT_SHA,'population_commitment':terms['population_commitment'],'stage_population_sha256':digest(salt),'solver_sha256':args.solver_sha256,'manifest_sha256':args.manifest_sha256,'funded_checkpoint_sha256':args.pin_sha256,'funding_receipt_sha256':file_hash(args.funding),'external_registration_sha256':args.registration_sha256,'sealed_input_opened_utc_ns':out_start,'evaluator_source':args.evaluator_source,'joined_conventional_solver_sha256':file_hash(HERE/'conventional.py'),'small_exhaustive_solver_sha256':file_hash(HERE/'exact.py')}
    save(out/'stage-lock.json',enroll);shutil.copyfile(args.manifest,out/'constructor-manifest.json');shutil.copyfile(args.solver,out/'submitted-solver.py');shutil.copyfile(args.pin,out/'funded-head.json')
    sources=Sources(args.domain,args.populated);results=[];success=True
    with TemporaryDirectory(prefix='r01-heldout-') as work:
        for index in range(spec['positive']+spec['negative']):
            physical=Path(work)/str(index);case,prep=create_case(sources,stage,index,salt,physical); dest=out/'cases'/case['case_id'];dest.mkdir(parents=True)
            minimum=optimum(case);ref=conventional(case); candidate,runner=run(args.solver,case)
            row={'case_id':case['case_id'],'private_input_sha256':digest(canonical(case)),'minimum_billed_bytes':minimum,'source_preparation':prep,'execution':runner}
            require((minimum is not None)==(index<spec['positive']),'case class disagrees with fixed design; preserve invalid experiment')
            ref_result=fetch(case,ref,physical,Path(work)/('ref'+str(index)),minimum)
            require(ref_result['billed_bytes']==(minimum or 0),'independent exact methods disagree')
            try:
                require(candidate is not None,'candidate failed: '+runner.get('error',''));obs=fetch(case,candidate,physical,Path(work)/('candidate'+str(index)),minimum)
                row['physical']=obs;row['agrees_with_exact_wire']=matches_exact_wire(obs,minimum)
                require(row['agrees_with_exact_wire'],EXACT_WIRE_ERROR)
                if minimum is not None:
                    row['native_checkpoint_replay']=certify_recovered(physical,Path(work)/('candidate'+str(index)),case)
                    if not any(r.get('adverses') for r in results):row['adverses']=adverse(case,candidate,physical,minimum,Path(work)/'negatives')
                row['accepted']=True
            except (OSError,ValueError,KeyError,TypeError) as error:
                row.update(accepted=False,error=str(error));success=False
            save(dest/'case.json',case);save(dest/'candidate-plan.json',candidate);save(dest/'conventional-plan.json',ref);shutil.copyfile(physical/'lineage.json',dest/'origin.json');save(dest/'independent-meter.json',row);results.append(row)
    timing={'elapsed_ns':time.time_ns()-out_start,'original_full_hash_and_native_setup_ns':sources.setup_ns,'source_setup_paid_once':True,'raw_ledger':args.cost_sha256,'solver_process_cpu_ns':sum(r['execution']['cpu_ns'] for r in results),'case_cold_wire_bytes':sum(r.get('physical',{}).get('billed_bytes',0) for r in results),'modeled_link_only':True}
    report={'schema':'sovereign.civilization.independently-metered-stage.v1','stage':stage,'lock':enroll,'source_roots':{'domain':sources.native,'populated':sources.populated},'results':results,'complete_resource_usage':timing,'stage_reveal_hex':salt.hex(),'all_cases_passed':success,'common_organizational_control':True}
    save(out/'technical-report.json',report);delivery={'stage':stage,'case_outputs':[{'case':r['case_id'],'accepted':r['accepted'],'output_sha256':r.get('physical',{}).get('delivery_sha256')} for r in results]};save(out/'delivery.json',delivery)
    poss=sum(r['accepted'] and r['minimum_billed_bytes'] is not None for r in results);negs=sum(r['accepted'] and r['minimum_billed_bytes'] is None for r in results)
    receipt={'schema':'sovereign.civilization.evaluation-receipt.v1','stage':stage,'contract_sha256':CONTRACT_SHA,'population_commitment':terms['population_commitment'],'stage_population_sha256':digest(salt),'funding_checkpoint_sha256':args.pin_sha256,'reviewer_address':spec['role'],'instrument_sha256':args.solver_sha256,'parent_sha256':args.parent_sha256,'delivery_sha256':file_hash(out/'delivery.json'),'evaluation_sha256':file_hash(out/'technical-report.json'),'decision':'GO' if success else 'NO-GO','eligible':success,'correctness':{'complete_delivery':success and poss==spec['positive'],'verified_positive_orders':poss,'verified_impossible_orders':negs,'original_native_domain_height':5,'separately_rooted_state_height':4719},'complete_resource_usage':timing,'comparison':{'conventional_exact_agreement':all(r.get('agrees_with_exact_wire',False) for r in results),'independent_integer_oracle':True,'scope':'Feasible and physically correct under the listed provider model; no economic superiority decision.'},'matched_references':{'solver_manifest_sha256':args.manifest_sha256,'funding_receipt_sha256':file_hash(args.funding),'registration_sha256':args.registration_sha256,'lock_sha256':file_hash(out/'stage-lock.json')},'authority_scope':'Common organization; independent technical acceptance only. Native reviewer, customer order and all external authorization are separate.'}
    if stage=='FC-C':
        receipt['matched_references']['native_asset']=registration['native_asset']
        receipt['matched_references']['registration_height']=registration['head']['height']
        receipt['matched_references']['registered_owner']=registration['owner']
        if success:
            obs=results[0]['physical'];offers=sorted({r['provider'] for r in obs['ranges']});endpoint=next(iter(results[0]['native_checkpoint_replay']))
            receipt['productive_service']={'receiver':endpoint,'source_offers':offers,'source_offer_count':len(offers),'range_requests':obs['requests'],'body_bytes':obs['body_bytes'],'framing_bytes':obs['headers'],'total_wire_bytes':obs['billed_bytes'],'written_and_rehashed_output_bytes':obs['output_bytes'],'holding_bytes_rechecked':obs['initial_holding_bytes'],'genuine_service':obs['requests']>0 and obs['body_bytes']>0 and obs['output_bytes']>0}
        shutil.copyfile(args.registration,out/'registered-asset-receipt.json')
    save(out/(stage+'.json'),receipt);print(json.dumps({'stage':stage,'decision':receipt['decision'],'positive':poss,'negative':negs,'receipt':file_hash(out/(stage+'.json')),'complete_report':receipt['evaluation_sha256']}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--stage',required=True,choices=['FC-D','FC-I','FC-C'])
    for k in ('solver','manifest','funding','pin','mission','salt','domain','populated','output'):p.add_argument('--'+k,required=True,type=Path)
    for k in ('solver-sha256','manifest-sha256','pin-sha256','evaluator-source'):p.add_argument('--'+k,required=True)
    p.add_argument('--parent-sha256');p.add_argument('--cost-sha256');p.add_argument('--registration',type=Path);p.add_argument('--registration-sha256');execute(p.parse_args())
