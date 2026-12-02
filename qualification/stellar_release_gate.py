"""Run the seven public valueless successor campaigns and verify their narrow evidence packages."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 'sovereign.stellar-scale.public-receipt.v1'
FRAME_SCHEMA = 'sovereign.stellar-scale.public-receipt.v2'
CASES = tuple(f'SS-{n:02}' for n in range(1,8))
SHA = re.compile('[0-9a-f]{40}')
HASH = re.compile('[0-9a-f]{64}')
PIN = re.compile('[0-9a-f]{96}:[0-9a-f]{96}')

# Only these measured integer counters may leave the temporary laboratory.
# Constant expectations describe these particular public fixtures.
COUNTERS = {
    'SS-01': {'native_concurrent_jobs':129,'funded_application_obligations':4097,'settled':2,'refunded':4095,
              'verified_inclusions':4097,'duplicate_controls_passed':1,'cold_blocks':18},
    'SS-02': {'signed_review_renewals':65,'archived':64,'hot':1,'portable_segment':4,'verified_through':64,
              'changed_packet_refused':1,'supply_conserved':1},
    'SS-03': {'native_assets':129,'operated_contract':129,'served_across_partitions':129,'partitions':9,
              'omitted_record_refused':1,'stale_or_revoked_refused':1,'sqlite_comparator_equivalence':1,'projection_rows':16384},
    'SS-04': {'licensed_uses':34,'stages':34,'verified_blocks':55,'structural_stages':1025,
              'terminal_warm_reads':0,'signed_delegates':2,'distinct_procurement_grants':2,'revocation_observed':1},
    'SS-05': {'native_accounts':1027,'signed_registrations':323,'certified_blocks':324,'authenticated_pages':65,
              'modified_balance_refused':1,'projected_accounts':131073,'projected_contracts':4097},
    'SS-06': {'opening_contract_capacity':48,'successor_contract_capacity':64,'verified_blocks':71,
              'escrow_preserved':15,'fully_settled':1,'conflicting_spends_finalized':1,
              'replayed_intent_refused':1,'operating_guards_passed':10},
    'SS-07': {'certified_deployments':2,'synchronous_depth':8,'ninth_frame_refused':1,
              'completed_read_only_steps':40,'restart_after_step':16,'measured_fuel':160,'canonical_root_preserved':1,
              'prague_successful_depths':3,'prague_peak_frames':12,'prague_nested_calls':11,'prague_application_cap':12,
              'prague_rejections_rolled_back':6,'prague_peak_events':24,'prague_state_total':178,'prague_supply_conserved':1},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    def unique(items):
        result = {}
        for name,value in items:
            require(name not in result, 'duplicate evidence field')
            result[name] = value
        return result
    with Path(path).open('rb') as fp:
        raw = fp.read(8*1024*1024+1)
    require(len(raw)<=8*1024*1024, 'oversized public evidence')
    def nonfinite(_):
        raise ValueError('nonfinite number')
    return json.loads(raw,object_pairs_hook=unique,parse_constant=nonfinite)


def dump(path, obj):
    with Path(path).open('x',encoding='utf-8') as fp:
        json.dump(obj,fp,sort_keys=True,indent=2,allow_nan=False)
        fp.write('\n')


def checksum(path):
    with Path(path).open('rb') as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()


def source(expected):
    require(bool(SHA.fullmatch(expected)), 'supply the exact independent source SHA')
    head = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    require(head==expected,'source checkout differs from requested immutable revision')
    subprocess.run(['git','diff','--quiet','HEAD','--'],cwd=ROOT,check=True)
    # Untracked Python modules could shadow the checked-out qualification logic.
    extra = subprocess.check_output(['git','ls-files','--others','--exclude-standard','--','qualification',
                                     'cryptogenesis','sovereign_compute','tests'],cwd=ROOT)
    require(not extra,'untracked files in executable source roots')
    return head


def pins(raw):
    head = {key:raw[key] for key in ('chain_id','height')}
    head['tip'] = raw.get('tip',raw.get('block_id'))
    head['root'] = raw.get('root',raw.get('state_root'))
    require(type(head['height']) is int and head['height']>0,'invalid certified height')
    require(all(type(head[key]) is str and PIN.fullmatch(head[key]) for key in ('chain_id','tip','root')),
            'malformed native checkpoint')
    return head


class Campaign:
    def __init__(self, directory):
        self.root = directory
        self.records = []
        self.prague_checkpoint = None

    def run(self, label, module, *args, report=None):
        command = [sys.executable, '-m', module, *map(str,args)]
        path = self.root/(label+'.stdout')
        # The subprocess receives argv directly. Only sanitized numeric outcomes and hashes are packaged.
        with path.open('xb') as output:
            subprocess.run(command,cwd=ROOT,stdout=output,check=True,timeout=2400)
        data = Path(report) if report else path
        self.records.append(checksum(data))
        return read(data)

    def unit(self, label, case):
        script = ("import sys,unittest; s=unittest.TestLoader().loadTestsFromName(sys.argv[1]); "
                  "r=unittest.TextTestRunner(verbosity=1).run(s); "
                  "sys.exit(0 if r.testsRun==1 and r.wasSuccessful() and not r.skipped else 1)")
        log = self.root/(label+'.stdout')
        with log.open('xb') as output:
            subprocess.run([sys.executable,'-c',script,case],cwd=ROOT,stdout=output,stderr=output,check=True,timeout=300)
        self.records.append(checksum(log))


def commissions(c, revision):
    c.unit('native-orders','tests.test_public_protocol_continuity.CertifiedContinuityTest.test_governed_growth_at_129_concurrent_funded_jobs')
    pool = c.root/'pool'
    initial = c.run('pool-certify','qualification.commission_pool_campaign','run',pool)
    cold = c.run('pool-replay','qualification.commission_pool_campaign','verify',pool,'--pins',pool/'pins.json')
    projected = c.run('index-scale','qualification.commission_index_scale',c.root/'index.sqlite')
    require(initial['source']==cold['source']==revision and initial['certified']==cold['certified'] and
            cold['accounts_conserved'] is True and cold['endowment_preserved'] is True and
            initial['comparison']['same_signed_instructions_verified']==17 and
            all(r['duplicate_refused'] is True for r in projected['rows']) and projected['rows'][-1]['commissions']==4097,
            'commission or conventional reconciliation incomplete')
    return cold['certified'],dict(native_concurrent_jobs=129, funded_application_obligations=cold['funded'],
        settled=cold['settled'],refunded=cold['refunded'],verified_inclusions=cold['individually_verified_paths'],
        duplicate_controls_passed=1,cold_blocks=cold['certified']['height'])


def evolution(c, revision):
    history = c.root/'history'
    built = c.run('renew','qualification.stellar_evolution',history)
    receipt = c.root/'segment.json'
    anchors = c.root/'anchors.json'
    # Export prints no result; this file is the actual bounded segment of the independent replay.
    c.run('extract','cryptogenesis.evolution_receipt','export',history,history/'pins.json',receipt,anchors,4,report=receipt)
    cold = c.run('check-segment','cryptogenesis.evolution_receipt','verify',receipt,history/'anchors.json')
    require(read(anchors)==read(history/'anchors.json') and checksum(receipt)==checksum(history/'segment.json'),
            'independently replayed segment or endpoints differ')
    c.unit('segment-controls','tests.test_stellar_evidence.EvolutionSegments.test_external_endpoints_bind_complete_order_and_chain')
    return built['pins'],dict(signed_review_renewals=built['synthetic_review_renewals'],archived=built['archive_count'],
        hot=built['hot_rows'],portable_segment=read(anchors)['segment'],verified_through=cold['count'],
        changed_packet_refused=1,supply_conserved=int(built['opening_supply_conserved'] is True))


def catalogue(c, revision):
    from sovereign_compute import capability_index as index
    history = c.root/'history'
    native = c.run('register','qualification.capability_capacity','certify',history)
    cold = c.run('native-replay','qualification.capability_capacity','verify',history,'--pins',history/'pins.json')
    require(native['trusted']==cold['trusted'] and all(cold['other_refusals'].values()),'discovery replay or page controls differ')
    db, anchor = c.root/'catalogue.sqlite', c.root/'checkpoint.json'
    c.run('build-index','sovereign_compute.capability_index','build',history,history/'pins.json',history/'descriptions',db,anchor,report=anchor)
    checkpoint = read(anchor)
    rows = sorted((f'hourly-cap-{25*n}-w',n) for n in range(1,130))
    count = parts = 0
    for first in range(0,len(rows),16):
        shard = c.root/f'range-{first}.sqlite'
        index.partition(db,checkpoint,first,16,shard)
        parts += 1
        for name,contract in rows[first:first+16]:
            page = index.find(shard,checkpoint,name=name)
            result = index.verify(checkpoint,page,name=name)
            require([r[1] for r in result['bindings']]==[contract], 'authenticated catalogue lookup incomplete')
            count += 1
    cost = c.run('index-costs','qualification.stellar_discovery',db,anchor)
    c.unit('revocation','tests.test_stellar_evidence.IndexedOperatingRights.test_revoked_dependency_and_incomplete_or_old_native_proofs')
    return cold['trusted'],dict(native_assets=cold['asset_records'],operated_contract=cold['operated_contract'],
        served_across_partitions=count, partitions=parts,omitted_record_refused=int(cold['omitted_result_refused'] is True),
        stale_or_revoked_refused=1,sqlite_comparator_equivalence=1,projection_rows=cost['structural_projections'][-1]['rows'])


def workflows(c, revision):
    stock, head = c.root/'stock',c.root/'stock-head.json'
    c.run('stock','qualification.public_commerce','run',stock,'--stage-size',1,'--pins',head)
    out = c.root/'recovered.json'
    restored = c.run('stages','qualification.workflow_recovery_gate','--history',stock,'--pins',head,'--budget',8,'--output',out,report=out)
    out = c.root/'structure.json'
    shape = c.run('structural','qualification.workflow_scale_gate','--stages',1025,'--per-session',16,'--output',out,report=out)
    mission, head2 = c.root/'mission',c.root/'mission-head.json'
    out = c.root/'mission-built.json'
    initial = c.run('charter','qualification.mission_composition_gate','--run','--history',mission,'--pins',head2,'--output',out,report=out)
    out = c.root/'mission-cold.json'
    cold = c.run('charter-replay','qualification.mission_composition_gate','--history',mission,'--pins',head2,'--output',out,report=out)
    require(initial==cold and restored['stage_ends']==list(range(1,35)) and restored['status']=='revoked' and
            cold['after_native_revocation']['status']=='revoked' and cold['external_commercial_receipts']==0 and
            cold['completed']['uses']==2 and len(set(cold['delegates']))==2,'hierarchical recovery, rights or revocation differs')
    return restored,dict(licensed_uses=restored['uses'],stages=len(restored['stage_ends']),verified_blocks=restored['height'],
        structural_stages=shape['stages'],terminal_warm_reads=restored['terminal_warm_reads'],signed_delegates=len(cold['delegates']),
        distinct_procurement_grants=2,revocation_observed=1)


def accounts(c, revision):
    path, head = c.root/'history',c.root/'pins.json'
    initial = c.run('register','qualification.account_capacity','certify',path,'--head',head)
    cold = c.run('native-replay','qualification.account_capacity','verify',path,'--head',head)
    require(pins(initial)==pins(cold['trusted_head']) and cold['wallet_balance']=='2','native funding or ownership differs')
    shape = c.run('partitions','qualification.partitioned_state',c.root/'projection','--accounts',131073,'--contracts',4097)
    return cold['trusted_head'],dict(native_accounts=cold['terminal_accounts'],signed_registrations=cold['registered_with_owner_proof'],
        certified_blocks=cold['certified_blocks'],authenticated_pages=cold['restored_pages'],
        modified_balance_refused=int(cold['modified_balance_rejected'] is True), projected_accounts=shape['counts']['accounts'],
        projected_contracts=shape['counts']['contracts'])


def contracts(c, revision):
    history = c.root/'storage'
    built = c.run('certify','qualification.storage_reservation',history)
    cold = c.run('cold','qualification.storage_reservation_replay',history,'--pins',history/'pins.json','--source',revision)
    require(cold['source']==built['source']==revision and cold['terminal']==built['terminal'] and
            cold['claim_outcomes']==['certified','nonce-consumed'] and cold['terminal_supply']==built['terminal_supply'] and
            len(set(built['refusals']))==len(built['refusals']), 'storage mapping or spend reconciliation differs')
    return cold['terminal'],dict(opening_contract_capacity=cold['expansion']['old_contract_limit'],successor_contract_capacity=cold['contracts'],
        verified_blocks=cold['verified_certificates'],escrow_preserved=cold['expansion']['preserved_escrow'],fully_settled=int(cold['job']=='settled'),
        conflicting_spends_finalized=cold['claim_outcomes'].count('certified'),replayed_intent_refused=cold['claim_outcomes'].count('nonce-consumed'),
        operating_guards_passed=len(built['refusals']))


def composition(c, revision):
    history = c.root/'history'
    built = c.run('deploy','qualification.stellar_composition','certify',history)
    cold = c.run('cold','qualification.stellar_composition','verify',history,'--pins',history/'pins.json')
    require(cold['native_pins']==built['native_pins'] and cold['accumulated']==40 and cold['charged_native_fees_for_read_only_steps']==0,
            'staged read-only execution differs')
    frames = c.root/'prague'
    signed = c.run('prague-certified','qualification.prague_frames','run',frames)
    replay = c.run('prague-replay','qualification.prague_frames','verify',frames,'--pins',frames/'pins.json')
    require(signed['source']==replay['source']==revision and signed['trusted']==replay['trusted'] and
            signed['schema']==replay['schema']=='sov.prague-bounded-frames.v1' and signed['messages']==replay['messages'],
            'Prague source, signed cases or terminal checkpoint differs after cold replay')
    accepted = [row for row in replay['messages'] if row.get('status')=='committed']
    require([row['frames_on_success'] for row in accepted]==[10,9,12] and replay['all_rejections_rolled_back'] is True,
            'Prague frame depths or atomic rollback differ')
    c.unit('trace-controls','tests.test_stellar_prague_frames.TraceEvidence.test_ordered_nested_returns_bound_depth_and_emitter')
    c.prague_checkpoint = pins(replay['trusted'])
    return cold['native_pins'],dict(certified_deployments=cold['certified_deployments'],synchronous_depth=cold['synchronous_frames_accepted'],
        ninth_frame_refused=int(cold['synchronous_nine_refused'] is True),completed_read_only_steps=cold['read_only_steps'],
        restart_after_step=cold['source_reloaded_after_step'],measured_fuel=cold['metered_fuel'],
        canonical_root_preserved=int(cold['native_state_preserved'] is True),
        prague_successful_depths=replay['successful_calls'],prague_peak_frames=replay['peak_successful_frames'],
        prague_nested_calls=replay['nested_external_calls'],prague_application_cap=replay['application_frame_cap'],
        prague_rejections_rolled_back=replay['rejected_calls'],prague_peak_events=accepted[-1]['ordered_events'],
        prague_state_total=replay['state_total'],prague_supply_conserved=int(replay['supply_conserved'] is True))


RUN = dict(zip(CASES,(commissions,evolution,catalogue,workflows,accounts,contracts,composition),strict=True))
OBSERVATIONS = dict(zip(CASES,(4,4,5,5,3,2,5),strict=True))


def validate(receipt, expected, case):
    fields = {'schema','source','case','native_checkpoint','effects','observations_sha256','resources'}
    frame_case = case=='SS-07'
    if frame_case:
        fields.add('prague_checkpoint')
    require(type(receipt) is dict and set(receipt)==fields and receipt['schema']==(FRAME_SCHEMA if frame_case else SCHEMA) and
            SHA.fullmatch(expected) and receipt['source']==expected and receipt['case']==case and case in CASES,
            'malformed, unapproved or wrong-source evidence')
    require(pins(receipt['native_checkpoint'])==receipt['native_checkpoint'],'noncanonical checkpoint')
    if frame_case:
        prague = pins(receipt['prague_checkpoint'])
        wasm = receipt['native_checkpoint']
        require(prague==receipt['prague_checkpoint'] and prague['height']==11 and wasm['height']==2 and
                prague['chain_id']!=wasm['chain_id'], 'two distinct expected native execution histories required')
    effects = receipt['effects']
    require(type(effects) is dict and all(type(x) is int for x in effects.values()) and effects==COUNTERS[case],
            'missing or unexpected acceptance effects')
    digests = receipt['observations_sha256']
    require(type(digests) is list and len(digests)==OBSERVATIONS[case] and all(type(x) is str and HASH.fullmatch(x) for x in digests),
            'missing or malformed observations')
    limits = receipt['resources']
    require(set(limits)=={'wall_ns','children_cpu_ns','largest_waited_child_rss_kib'} and all(type(x) is int and 0<x<2**63 for x in limits.values()),
            'unexpected public resource measurements')


def collect(case, expected, output):
    revision = source(expected)
    output.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory(prefix='ss-') as work:
        campaign = Campaign(Path(work))
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = perf_counter_ns()
        head, effects = RUN[case](campaign,revision)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        resources = {'wall_ns':perf_counter_ns()-started,'children_cpu_ns':round((after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)*1e9),
                     'largest_waited_child_rss_kib':after.ru_maxrss}
        receipt = {'schema':SCHEMA,'source':revision,'case':case,'native_checkpoint':pins(head),'effects':effects,
                   'observations_sha256':campaign.records,'resources':resources}
        if case=='SS-07':
            receipt.update(schema=FRAME_SCHEMA,prague_checkpoint=campaign.prague_checkpoint)
        validate(receipt,revision,case)
        dump(output/(case+'.json'),receipt)


def register(directory, expected, output):
    names = {case+'.json' for case in CASES}
    paths = list(directory.iterdir())
    require({p.name for p in paths}==names and all(p.is_file() and not p.is_symlink() for p in paths),'exactly seven regular public case receipts required')
    commitments = {}
    for case in CASES:
        path = directory/(case+'.json')
        validate(read(path),expected,case)
        commitments[case] = checksum(path)
    dump(output,{'schema':'sovereign.stellar-scale.campaign-register.v1','source':expected,'receipts_sha256':commitments})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action',required=True)
    run = sub.add_parser('run')
    run.add_argument('case',choices=CASES)
    run.add_argument('output',type=Path)
    check = sub.add_parser('register')
    check.add_argument('directory',type=Path)
    check.add_argument('output',type=Path)
    for command in (run,check):
        command.add_argument('--source',required=True,help='expected source from an independent release/change reference')
    args = parser.parse_args()
    if args.action=='run':
        collect(args.case,args.source,args.output)
    else:
        register(args.directory,args.source,args.output)


if __name__=='__main__':
    main()
