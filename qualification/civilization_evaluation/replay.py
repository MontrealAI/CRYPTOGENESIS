"""Cold-reconstruct genuine paid/refused outputs using only public corpus, registered entropy reveals and artifacts."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from .assess import EXACT_WIRE_ERROR, adverse, matches_exact_wire
from .catalogs import create_case, certify_recovered
from .common import CONTRACT_SHA, canonical, contract, data, digest, file_hash, require
from .conventional import solve
from .exact import optimum
from .meter import fetch
from .portable_sources import open_projection
from .runner import run


def replay_candidate(case, plan, execution, root, destination, minimum, controls):
    physical = None
    try:
        require(plan is not None, 'candidate failed: ' + execution.get('error', ''))
        physical = fetch(case, plan, root, destination, minimum)
        require(matches_exact_wire(physical, minimum), EXACT_WIRE_ERROR)
        if minimum is not None:
            certify_recovered(root, destination, case)
            if controls:
                adverse(case, plan, root, minimum, destination.parent / (destination.name + '-controls'))
    except (ValueError, KeyError, OSError, TypeError) as error:
        return physical, str(error)
    return physical, None


def verify_observation(observed, physical, error):
    require(observed['accepted'] is (error is None) and observed.get('error') == error,
            'recorded candidate outcome differs from recovered outcome')
    original = observed.get('physical')
    require((original is None) == (physical is None), 'recorded candidate delivery presence differs')
    if physical is not None:
        require(observed['agrees_with_exact_wire'] is matches_exact_wire(physical, observed['minimum_billed_bytes']),
                'recorded exact wire agreement differs from recovered outcome')
        for field in ('delivery_sha256', 'billed_bytes', 'body_bytes', 'output_bytes', 'ranges'):
            require(physical.get(field) == original.get(field), 'original paid ranges or recovered bytes differ')


def verify_stage(folder, sources, *, rerun_solvers=False, alternative=None):
    stage=folder.name;receipt=data(folder/(stage+'.json'));report=data(folder/'technical-report.json');terms=contract();spec=terms['stages'][stage]
    require(receipt['stage']==stage and receipt['contract_sha256']==CONTRACT_SHA and receipt['population_commitment']==terms['population_commitment'],'receipt not bound to registered phase')
    require(file_hash(folder/'technical-report.json')==receipt['evaluation_sha256'] and file_hash(folder/'delivery.json')==receipt['delivery_sha256'] and file_hash(folder/'funded-head.json')==receipt['funding_checkpoint_sha256'],'report, initial funding or delivery digest differs')
    if stage=='FC-X':
        salt=bytes.fromhex(report['stage_entropy_hex']);require(digest(salt)==terms['stage_population_sha256'][stage],'wrong zero-source reveal')
        import hashlib
        n=1+int.from_bytes(hashlib.sha256(salt+b'\0'+b'0').digest(),'big')%5
        c=data(folder/'case.json');raw=sources.raw['seal'+str(n)];p=data(folder/'plan.json');h=digest(raw)
        require(c['targets']==[{'id':'seal-'+str(n),'bytes':len(raw),'sha256':h}] and c['budget_bytes']==0 and not c['receivers'][0]['have'],'registered zero-source order differs')
        witnessed=report['native_history']; expected_chain=sources.native['states']
        require(len(witnessed)==len(expected_chain)==6 and all(set(a)=={'height','tip'} and set(b)=={'height','block'} and a['height']==b['height']==i and a['tip']==b['block'] for i,(a,b) in enumerate(zip(witnessed,expected_chain,strict=True))),'independent actual six-height native ancestry differs')
        require(solve(c)==p and optimum(c) is None and receipt['decision']=='NO-GO' and receipt['eligible'] is False,'false adverse original')
        positive=dict(c,budget_bytes=len(raw)+32);require(solve(positive)==data(folder/'positive-control-plan.json') and optimum(positive)==len(raw)+32 and report['positive_control_response_sha256']==h,'changed positive counterpart')
        return {'stage':stage,'decision':'NO-GO','cases':1,'physically_verified_bytes':len(raw),'native_heights':[5],'receipt_sha256':file_hash(folder/(stage+'.json'))}
    if stage=='FC-S':
        from .successor import verify_successor_replay
        return verify_successor_replay(folder,sources,rerun_solvers=rerun_solvers)
    salt=bytes.fromhex(report['stage_reveal_hex']);require(digest(salt)==terms['stage_population_sha256'][stage]==receipt['stage_population_sha256'],'stage reveal differs')
    require(len(report['results'])==spec['positive']+spec['negative'] and file_hash(folder/'submitted-solver.py')==receipt['instrument_sha256'] and file_hash(folder/'constructor-manifest.json')==report['lock']['manifest_sha256'],'submitted solver, manifest or sample cardinality differs')
    total=0;response=0;per_case=[];all_ok=True
    controls_checked = False
    delivery = []
    positive = infeasible = 0
    with TemporaryDirectory(prefix='r01-cold-receiver-') as d:
        workspace=Path(d)
        for i,observed in enumerate(report['results']):
            root=workspace/str(i);case,_=create_case(sources,stage,i,salt,root);stored=folder/'cases'/case['case_id'];require(canonical(case)==(stored/'case.json').read_bytes(),'public catalog fails deterministic reconstruction')
            require((root/'lineage.json').read_bytes()==(stored/'origin.json').read_bytes(),'independent native holders differ')
            bound=optimum(case);ordinary=data(stored/'conventional-plan.json');ref=fetch(case,ordinary,root,workspace/('ref'+str(i)),bound);require(ref['billed_bytes']==(bound or 0),'conventional oracle result differs')
            require(observed['case_id'] == case['case_id'] and observed['private_input_sha256'] == digest(canonical(case))
                    and observed['minimum_billed_bytes'] == bound
                    and data(stored/'independent-meter.json') == observed, 'original case observation differs')
            actual=data(stored/'candidate-plan.json')
            execution = observed['execution']
            fresh_execution = None
            if alternative or rerun_solvers:
                fresh, fresh_execution = run(alternative or folder/'submitted-solver.py', case)
                if not alternative:
                    require(fresh == actual, 'fresh solver emitted different enrolled plan')
                    if fresh is None:
                        require(fresh_execution['exit_code'] == execution['exit_code'],
                                'fresh solver failed with a different exit status')
                else:
                    actual, execution = fresh, fresh_execution
            physical, error = replay_candidate(case, actual, execution, root, workspace/('verified'+str(i)),
                                               bound, not alternative and not controls_checked)
            passed = error is None
            if not alternative:
                verify_observation(observed, physical, error)
                delivery.append({'case':case['case_id'], 'accepted':passed,
                                 'output_sha256':physical and physical['delivery_sha256']})
            if passed:
                controls_checked |= bound is not None
                positive += bound is not None
                infeasible += bound is None
            if physical is not None:
                total += physical['output_bytes']
                response += physical['billed_bytes']
            all_ok &= passed
            per_case.append({'case_id':case['case_id'],'passed':passed,
                             'wire':physical['billed_bytes'] if physical is not None else None,'minimum_wire':bound,
                             'fresh_execution':fresh_execution,'error':error})
    decision = 'GO' if all_ok else 'NO-GO'
    if not alternative:
        require(data(folder/'delivery.json') == {'stage':stage, 'case_outputs':delivery},
                'recorded deliveries differ from recovered outcomes')
        require(report['all_cases_passed'] is all_ok and receipt['eligible'] is all_ok
                and receipt['decision'] == decision, 'declared technical decision differs')
    return {'stage':stage,'decision':decision,'cases':len(per_case),'qualifying_positive':positive,'verified_infeasible':infeasible,'physically_verified_bytes':total,'wire':response,'receipt_sha256':file_hash(folder/(stage+'.json')),'native_heights':[5,4719],'results':per_case}


def verify_packet(packet, rerun_solvers=False, stages=None):
    packet=Path(packet);sources=open_projection(packet/'corpus');folders=sorted(d for d in (packet/'stages').iterdir() if d.is_dir() and (stages is None or d.name in stages));require(folders,'no released stage was supplied')
    if stages is not None:require(set(stages)=={p.name for p in folders},'requested stage is absent')
    return {'schema':'sovereign.civilization.public-cold-readback.v1','contract_sha256':CONTRACT_SHA,'master_seed_used':False,'external_organizations':0,'stages':[verify_stage(d,sources,rerun_solvers=rerun_solvers) for d in folders]}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--packet',required=True,type=Path);p.add_argument('--rerun-solvers',action='store_true');p.add_argument('--stage',action='append');p.add_argument('--output',type=Path);a=p.parse_args();out=canonical(verify_packet(a.packet,a.rerun_solvers,a.stage));
    if a.output:a.output.write_bytes(out)
    else:print(out.decode(),end='')
