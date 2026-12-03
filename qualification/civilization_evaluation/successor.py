"""Blocked, rotated successor comparisons with independent physical execution and per-stage public cold replay."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import time

from .catalogs import Sources, create_case, certify_recovered
from . import checkpoints
from .common import CONTRACT_SHA, HERE, canonical, contract, data, digest, file_hash, require, save
from .conventional import solve
from .decision import summarize
from .exact import optimum
from .meter import fetch
from .ordinary_service import WarmService
from .runner import run


def arm_files(lockfile, destination=None):
    lock=data(lockfile);require(lock['schema']=='sovereign.civilization.successor-arm-lock.v1' and lock['contract_sha256']==CONTRACT_SHA,'wrong preregistration')
    require({'A','C','D','R'}<=lock['arms'].keys() and set(lock['arms'])<=set('ABCDER') and not(set(lock.get('unobserved_arms',{}))&set(lock['arms'])),'required engineering arms absent or ambiguous')
    home=lockfile.parent.resolve();result={}
    for name,r in lock['arms'].items():
        files={k:(r[k],r[k+'_sha256']) for k in ('manifest','ledger')};files['entry']=(r['entry'],r['sha256']);companions=r.get('companions',{})
        paths={}
        for k,(rel,pin) in list(files.items())+[(f'companion:{n}',(n,h)) for n,h in companions.items()]:
            path=(home/rel).resolve();require(path.is_relative_to(home) and path.is_file() and file_hash(path)==pin,'frozen source/ledger differs for '+name+' '+k)
            paths[k]=path
            if destination:
                target=destination/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
        if name in ('A','R'):
            require(file_hash(paths['entry'])==file_hash(HERE/'conventional.py'),'strong conventional scope changed')
            recorded=data(paths['manifest'])['sha256_by_runtime_or_receiver']
            expected={'conventional.py','exact.py'} if name=='A' else {'conventional.py','ordinary_service.py','warm_worker.py','runner.py','isolated.sh'}
            require(set(recorded)==expected and all(file_hash(HERE/member)==recorded[member] for member in expected),'executing ordinary source or meter differs from frozen per-method manifest')
        result[name]={'row':r,'files':paths,'ledger':data(paths['ledger'])}
    retained=lock['registered_parent_implementation_sha256']
    require(retained=='c3b7b2a877ead17c676248eb26a6afeacc512475f2f41ee62482c02ebd668535' and all(a['row'].get('parent_sha256')==(retained if n in ('D','E') else None) for n,a in result.items()),'misallocated retained-asset treatment')
    if 'C' in result and 'D' in result:require(result['C']['row']['constructor_method']==result['D']['row']['constructor_method'],'cold and inherited constructor procedures differ')
    if 'E' in result:require(result['E']['row']['constructor_method']!=result['D']['row']['constructor_method'],'procedure-improvement arm is mislabeled')
    return lock,result


def execute(args):
    resumed=args.output.exists()
    require(not resumed or (args.resume and not (args.output/'FC-S.json').exists()),'this existing registered or completed outcome cannot be overwritten')
    lock,arms=arm_files(args.lock)
    require(set(arms)==set('ABCDER') and not lock.get('unobserved_arms'), 'this commissioned cohort requires six genuinely frozen arms before the sealed population is opened')
    terms=contract();salt=args.salt.read_bytes();req=terms['stage_population_sha256']['FC-S'];require(digest(salt)==req,'wrong post-sale protected cohort')
    require(file_hash(args.pin)==lock['funding_checkpoint_sha256'] and file_hash(args.funding)==lock['native_funding_receipt_sha256'],'actual native successor registration differs')
    funded=data(args.funding);pin=data(args.pin);require(isinstance(pin,dict) and pin['height']>20 and all(k in pin for k in ('chain_id','block_id','state_root')),'an actual later native funded head is required')
    require(args.external_sale_sha256==file_hash(args.sale) and lock.get('sale_sha256')==args.external_sale_sha256,'separately retained actual productive sale/rollover differs')
    require(file_hash(args.lock)==args.lock_sha256 and args.reviewed_funding_job==funded['native_job'] and args.reviewed_funding_job.startswith('capital.') and funded['funded_principal']==3200 and funded['native_terms']['reviewer']=='reviewer-3' and funded['head']==pin,'unregistered constructor roster or native sale-derived capital entitlement')
    independent_prefix=data(args.native_prefix);require(file_hash(args.native_prefix)==lock['native_prefix_sha256'] and independent_prefix['actual_native_job']==args.reviewed_funding_job and independent_prefix['funding_checkpoint_sha256']==lock['funding_checkpoint_sha256'] and independent_prefix['escrow_open'] and independent_prefix['current_roles']['scientific']=='reviewer-1' and independent_prefix['current_roles']['native_counter']=='reviewer-3','independent native prefix or prospective dual-role enrollment differs')
    out=args.output;out.mkdir(parents=True,exist_ok=resumed)
    records={args.lock:'arm-lock.json',args.pin:'funded-head.json',args.funding:'successor-funding.json',args.sale:'prior-sale.json',args.native_prefix:'independent-native-prefix.json'}
    if resumed:
        for f,name in records.items():require(file_hash(out/name)==file_hash(f),'an immutable partial run input differs')
        arm_files(out/'arm-lock.json')
    else:
        for f,name in records.items():shutil.copyfile(f,out/name)
        arm_files(args.lock,out)

    sources=Sources(args.domain,args.populated); cases=[]; rows=[]; receipts={name:[[] for _ in range(24)] for name in arms}; startup=[]
    ledgers={name:dict(a['ledger']) for name,a in arms.items()};prepared=0;total_start=time.perf_counter_ns();roots=[]
    with TemporaryDirectory(prefix='sealed-civil-successor-') as d:
        work=Path(d)
        for idx in range(24):
            root=work/('custody-'+str(idx));case,prep=create_case(sources,'FC-S',idx,salt,root);bound=optimum(case);registry=out/'cases'/case['case_id'];registry.mkdir(parents=True,exist_ok=resumed)
            require((bound is not None)==(idx<18),'preregistered feasible/infeasible count mismatch')
            plan=solve(case);ref=fetch(case,plan,root,work/('baseline-'+str(idx)),bound,local_stream=True);require(ref['billed_bytes']==(bound or 0),'exact independent verification disagrees with specialist')
            native={}
            if bound is not None:native=certify_recovered(root,work/('baseline-'+str(idx)),case)
            save(registry/'case.json',case);save(registry/'exact-plan.json',plan);shutil.copyfile(root/'lineage.json',registry/'origin.json')
            record={'id':case['case_id'],'minimum_wire':bound,'expected_delivery':ref['delivery_sha256'],'positive_native':native,'preparation':prep,'registered_case_sha256':digest(canonical(case))};
            if (registry/'exact-result.json').exists():
                original=data(registry/'exact-result.json');require(all(original[k]==record[k] for k in record if k!='preparation'),'recreated exact registered case differs before resumption');record=original
            else:save(registry/'exact-result.json',record)
            rows.append(record);cases.append(case);roots.append(root);prepared+=record['preparation']['prepared_ns']
        prepfile=out/'source-preparation.json'
        if not prepfile.exists():save(prepfile,{'complete_source_verification_ns':sources.setup_ns,'case_preparation_ns':prepared})
        original_prep=data(prepfile)
        for name in ledgers:ledgers[name]['shared_source_setup_ns']=original_prep['complete_source_verification_ns']+prepared
        save(out/'registered-cases.json',rows); ordered=sorted(arms)
        for repetition in range(7):
            prior=checkpoints.completed(out,repetition,ordered,[r['id'] for r in rows])
            if prior:
                startup.append(prior['warm_start_ns'])
                for idx,case in enumerate(cases):
                    for arm in ordered:
                        raw=out/'cases'/case['case_id']/'trials'/arm/f'{repetition}.json';receipts[arm][idx].append(data(raw)['trial'])
                continue
            checkpoints.preserve_partial(out,repetition)
            service=WarmService();startup.append(service.setup_ns);save(out/'measurement-starts'/f'{repetition}.json',{'repeat':repetition,'warm_start_ns':service.setup_ns})
            try:
                for j in range(24):
                    # Every case is seen once per independent reusable server; every arm rotates position.
                    idx=(j+repetition*5)%24;case=cases[idx];spec=rows[idx];root=roots[idx];where=out/'cases'/case['case_id'];shift=(idx+repetition)%len(ordered)
                    for arm in ordered[shift:]+ordered[:shift]:
                        who=arms[arm];entry=who['files']['entry'];companions=[v for k,v in who['files'].items() if k.startswith('companion:')];started=time.perf_counter_ns();candidate=None;info={};meter={};error=None;dest=work/'delivery'
                        try:
                            if arm=='R': candidate,info=service.run_once(case)
                            else: candidate,info=run(entry,case,companions)
                            require(candidate is not None,'solver did not supply plan: '+info.get('error',''));meter=fetch(case,candidate,root,dest,spec['minimum_wire'],local_stream=True)
                            require(meter['delivery_sha256']==spec['expected_delivery'],'different verified payload or refusal')
                        except (ValueError,RuntimeError,OSError,TypeError,KeyError) as exc:error=f'{type(exc).__name__}: {exc}'
                        elapsed=time.perf_counter_ns()-started
                        if dest.exists():shutil.rmtree(dest)
                        trial={'arm':arm,'repeat':repetition,'case_id':spec['id'],'qualified':error is None,'case_sha256':spec['registered_case_sha256'],'plan_sha256':digest(canonical(candidate)),'elapsed_ns':elapsed,'solver':info,'wire_bytes':meter.get('billed_bytes',0),'requests':meter.get('requests',0),'meter':meter,'declared_error':error}
                        trialfile=where/'trials'/arm/f'{repetition}.json';save(trialfile,{'trial':trial,'plan':candidate});receipts[arm][idx].append(trial)
            finally:service.close()
            checkpoints.seal(out,repetition,ordered,[r['id'] for r in rows],service.setup_ns)
            save(out/'progress.json',{'completed_repetitions':repetition+1,'closed_case_trials':sum(len(v) for group in receipts.values() for v in group),'fixed_repetitions':7,'state':'measurement-in-progress'})
    interrupted={}
    for restored_attempt in sorted((out/'interrupted-attempts').glob('*/interruption.json')):
        prior_cost=data(restored_attempt);interrupted[restored_attempt.relative_to(out).as_posix()]=file_hash(restored_attempt)
        for arm,amount in prior_cost['known_failed_effort_ns'].items():ledgers[arm]['attributed_setup_ns']=(ledgers[arm].get('attributed_setup_ns') or 0)+amount
        for ledger in ledgers.values():ledger.setdefault('unmeasured_material_inputs',[]).append('An in-flight interrupted measurement may have additional unobserved effort; original partial attempts preserved.')
    analysis=summarize(rows,receipts,ledgers,startup);save(out/'comparison.json',analysis);delivery={'case_outputs':{n:[{'case':r['id'],'expected_delivery':r['expected_delivery'],'full_physical':analysis['arms'][n]['cases'][i]['physical_correct']} for i,r in enumerate(rows)] for n in arms}};save(out/'delivery.json',delivery)
    report={'schema':'sovereign.civilization.successor-evaluation.v1','stage':'FC-S','contract_sha256':CONTRACT_SHA,'stage_reveal_hex':salt.hex(),'stage_population_sha256':req,'independent_preparation_ns':original_prep['complete_source_verification_ns']+prepared,'interrupted_attempts_sha256':interrupted,'measurement_checkpoints_sha256':{p.name:file_hash(p) for p in sorted((out/'measurement-checkpoints').glob('*.json'))},'cases':rows,'arm_lock_sha256':args.lock_sha256,'attribution':ledgers,'warm_ordinary_start_ns':startup,'trial_file_sha256':{p.relative_to(out).as_posix():file_hash(p) for p in sorted((out/'cases').glob('*/trials/*/*.json'))},'comparison_sha256':file_hash(out/'comparison.json'),'elapsed_ns':time.perf_counter_ns()-total_start,'unobserved_arms':lock.get('unobserved_arms',{}),'common_organization':True};save(out/'technical-report.json',report)
    d=arms['D'];receipt={'schema':'sovereign.civilization.evaluation-receipt.v1','stage':'FC-S','contract_sha256':CONTRACT_SHA,'population_commitment':terms['population_commitment'],'stage_population_sha256':req,'funding_checkpoint_sha256':file_hash(args.pin),'reviewer_address':'reviewer-1','instrument_sha256':d['row']['sha256'],'parent_sha256':lock['registered_parent_implementation_sha256'],'delivery_sha256':file_hash(out/'delivery.json'),'evaluation_sha256':file_hash(out/'technical-report.json'),'decision':analysis['decision'],'eligible':analysis['decision']=='GO','correctness':{'complete_delivery':analysis['arms']['D']['physical_pass'],'optimal_wire':analysis['arms']['D']['all_exact_wire'],'positive_orders':18,'negative_orders':6,'repetitions_per_arm':7},'complete_resource_usage':{'comparison_sha256':report['comparison_sha256'],'fully_measured_by_arm':{k:r['complete_cost_measured'] for k,r in analysis['arms'].items()},'elapsed_ns':report['elapsed_ns']},'comparison':{'primary':analysis['primary_causal_C_vs_D'],'alternative_competitive':analysis['no_more_expensive_than_alternative'],'decision_basis':analysis['reason'],'procedure_E':analysis['separate_procedure_E_vs_D']},'matched_references':{'arm_lock_sha256':args.lock_sha256,'seller_receipt_sha256':args.external_sale_sha256,'native_funding_job':args.reviewed_funding_job,'native_reviewer_countersign':'reviewer-3','prior_refusal_sha256':independent_prefix['actual_prior_refusal_sha256'],'authority_amendment_sha256':independent_prefix['actual_prospective_amendment_sha256'],'independent_native_prefix_sha256':file_hash(args.native_prefix)},'authority_scope':'Independently implemented evaluator under common organization, separately controlled synthetic test credentials, no external financial authority.'};save(out/'FC-S.json',receipt);save(out/'progress.json',{'completed_repetitions':7,'closed_case_trials':sum(len(v) for a in receipts.values() for v in a),'state':'complete'});print(json.dumps({'receipt':file_hash(out/'FC-S.json'),'decision':analysis['decision'],'arms':ordered,'physical':receipt['correctness']}))


def verify_successor_replay(folder,sources,*,rerun_solvers=False):
    report=data(folder/'technical-report.json');receipt=data(folder/'FC-S.json');expected=data(folder/'comparison.json');lock,arms=arm_files(folder/'arm-lock.json');require(file_hash(folder/'arm-lock.json')==report['arm_lock_sha256'] and file_hash(folder/'comparison.json')==report['comparison_sha256'],'source lock or primary comparison altered')
    salt=bytes.fromhex(report['stage_reveal_hex']);require(digest(salt)==contract()['stage_population_sha256']['FC-S'],'successor reveal differs');trials={n:[[] for _ in range(24)] for n in arms};cache=set();raw=len(report['trial_file_sha256']);executed=0
    require(len(report['cases'])==24 and set(arms)==set('ABCDER') and raw==24*7*len(arms),'full registered competitor panel or original timed roster incomplete')
    with TemporaryDirectory(prefix='r01-recipient-s-') as dir:
        temp=Path(dir)
        for idx,row in enumerate(report['cases']):
            root=temp/str(idx);case,_=create_case(sources,'FC-S',idx,salt,root);where=folder/'cases'/case['case_id'];bound=optimum(case);require(canonical(case)==(where/'case.json').read_bytes() and bound==row['minimum_wire'],'changed authoritative successor case or optimum');orig=fetch(case,data(where/'exact-plan.json'),root,temp/'output',bound,local_stream=True);require(orig['delivery_sha256']==row['expected_delivery'],'independent reference delivery differs')
            if bound is not None:require(certify_recovered(root,temp/'output',case)==row['positive_native'],'independent end-to-end reference root differs')
            for n,a in arms.items():
                for k in range(7):
                    f=where/'trials'/n/f'{k}.json';require(file_hash(f)==report['trial_file_sha256'][f.relative_to(folder).as_posix()],'original timed trial digest differs');x=data(f);t=x['trial'];p=x['plan'];require(digest(canonical(p))==t['plan_sha256'],'plan digest differs');trials[n][idx].append(t)
                    key=(case['case_id'],t['plan_sha256'],t['qualified'],t['wire_bytes'],t['requests'])
                    if key in cache:continue
                    try:m=fetch(case,p,root,temp/'output',bound,local_stream=True);ok=m['delivery_sha256']==row['expected_delivery']
                    except (ValueError,KeyError,TypeError,OSError):m={};ok=False
                    require(ok==t['qualified'] and (not ok or m['billed_bytes']==t['wire_bytes'] and m['requests']==t['requests']),'portable replay disagrees with actual qualified/failed trial');cache.add(key);executed+=1
                if rerun_solvers and n!='R':
                    p,_=run(a['files']['entry'],case,[v for k,v in a['files'].items() if k.startswith('companion:')]);require(digest(canonical(p)) in {t['plan_sha256'] for t in trials[n][idx]},'fresh repeated solver produces unobserved plan')
    result=summarize(report['cases'],trials,report['attribution'],report['warm_ordinary_start_ns']);require(canonical(result)==canonical(expected) and result['decision']==receipt['decision'],'preregistered paired decision failed reconstruction')
    return {'stage':'FC-S','decision':receipt['decision'],'cases':24,'arm_count':len(arms),'registered_timing_trials':raw,'distinct_actual_plan_readbacks':executed,'native_heights':[5,4719],'receipt_sha256':file_hash(folder/'FC-S.json')}


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('lock','pin','funding','sale','salt','domain','populated','native-prefix','output'):p.add_argument('--'+k,type=Path,required=True)
    for k in ('lock-sha256','external-sale-sha256','reviewed-funding-job'):p.add_argument('--'+k,required=True)
    p.add_argument('--resume',action='store_true');execute(p.parse_args())
