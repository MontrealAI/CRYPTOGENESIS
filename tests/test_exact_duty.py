"""Offline only. No real committee decisions, operator starts, or qualifying receipts."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import patch

from tests.test_exact_ladder import proposal, synthetic, local
from cryptogenesis import codec
import exact_duty as duty


def draw(host):
    stage = host['stage']
    events = synthetic(host)['duty_audit']['verified_elections']
    for row in events:
        row['tip'] = codec.digest('offline-unit-test', row['epoch'])
    return dict(scope="disposable TEST proposal forecast only, no votes or certificates",
                generated_at_ms=1, chain_id='test', disjoint_required=True, disjoint=True,
                eligible=sorted(f'seat-{i}' for i in range(stage['operators'])),
                rotations=events, missing=[], last_epoch=stage['epochs'])


class ExactDuty(TestCase):
    def test_draw_coverage_excludes_final_incoming(self):
        for n in (256,512,1024,2048,4096):
            p = proposal(n)
            forecast = draw(p)
            start, end, roster, duties = duty.schedule(forecast, p['stage'])
            self.assertEqual((start+1,end+3,sorted(duties),duties.total()),
                             (2*n+1,p['stage']['terminal'],roster,p['stage']['duties']))
            self.assertEqual(duties, Counter(key for row in forecast['rotations'][2:]
                                             for key in row['outgoing']*2))
            forecast['rotations'][-1]['incoming'] = roster[-5:]
            self.assertEqual(duty.schedule(forecast,p['stage'])[-1], duties)

    def test_no_missing_role_or_short_draw(self):
        p = proposal()
        base = draw(p)
        for mutate in (
            lambda d: d.update(missing=['seat-0']),
            lambda d: d['eligible'].pop(),
            lambda d: d['rotations'].pop(),
            lambda d: d['rotations'][0].update(height=508),
            lambda d: d['rotations'][1].update(incoming=d['rotations'][0]['outgoing']),
            lambda d: d['rotations'][-1].update(tip='a'*64),
            lambda d: d['rotations'][90]['outgoing'].pop(),
            lambda d: d.update(disjoint_required=False),
            lambda d: d.update(generated_at_ms=False)):
            f = deepcopy(base)
            mutate(f)
            with self.assertRaises(ValueError):
                duty.schedule(f,p['stage'])

    def test_publication_once_before_first_start(self):
        host = proposal()
        forecast = draw(host)
        stage = host['stage']
        with TemporaryDirectory() as tmp:
            native = Path(tmp)
            output, log = native/'output', native/'log'
            path = native/'rotation-preflight.json'
            tips = [None]*(stage['last']+1)
            for r in forecast['rotations']:
                tips[r['height']] = r['tip']

            def preflight(peers):
                path.write_text(json.dumps(forecast))
                return NS(tips=tips), None

            def first_start(peers, role):
                pin = sha256(path.read_bytes()).hexdigest()
                self.assertEqual(output.read_text(), 'draw='+pin+'\n')
                self.assertIn(pin, log.read_text())
                self.assertEqual(duty.require_draw(native,stage,pin)[0],forecast)
                return role

            campaign = NS(Peers=NS(start=first_start), preflight=preflight)
            peers = NS(roles=forecast['eligible'],chain=NS(height=0,chain_id='test'),archive=native,peers={})
            with log.open('wb') as stream, patch.dict(os.environ,EXACT_LOG_FD=str(os.dup(stream.fileno())),
                                                      GITHUB_OUTPUT=str(output)):
                with local.pin_first_draw(native, campaign, stage):
                    with self.assertRaisesRegex(ValueError,'publication'):
                        campaign.Peers.start(peers,'seat-1')
                    campaign.preflight(peers)
                    self.assertEqual(campaign.Peers.start(peers,'seat-1'),'seat-1')
                    with self.assertRaisesRegex(ValueError,'repeated'):
                        campaign.preflight(peers)
            self.assertIs(campaign.preflight, preflight)
            pin = duty.digest(path)
            for invalid in ('0'*64,None):
                with self.assertRaises(ValueError):
                    duty.require_draw(native,stage,invalid)
            path.write_bytes(path.read_bytes()+b'\n')
            with self.assertRaises(ValueError):
                duty.require_draw(native,stage,pin)

    def test_disallow_second_call_after_adverse_draw(self):
        def failed(peers):
            raise ValueError('retained adverse draw')
        campaign = NS(Peers=NS(start=None),preflight=failed)
        peers = NS(chain=NS(height=0),archive=Path('unused'),peers={})
        with self.assertRaisesRegex(ValueError,'repeated'):
            with local.pin_first_draw(peers.archive,campaign,proposal()['stage']):
                with self.assertRaisesRegex(ValueError,'retained adverse draw'):
                    campaign.preflight(peers)
                campaign.preflight(peers)

    def test_preserve_outbox_without_double_counting(self):
        ids = ['a','b','c','d','e']
        block = dict(height=13,outgoing=ids,checkpoint=dict(tip='t'),application_signers=ids[:4])
        votes = dict(height=13,parent='p',proposal='t',scheduled=ids,included=ids[:4],
                     without_matching_application_duty=[],performed_outbox={k:list(duty.FAMILIES) for k in ids})
        parent = dict(head=dict(block_id='p'))
        self.assertEqual(duty.vote_set(votes,block,parent), (set(ids[:4]), {'e'}))
        for bad in ({}, {'e':['ml-dsa-65']}, {'e':list(duty.FAMILIES),'z':list(duty.FAMILIES)}):
            with self.assertRaises(ValueError):
                duty.vote_set(dict(votes,performed_outbox=bad),block,parent)

    def test_process_generation_and_clock(self):
        pids = dict(a=2,b=3)
        cost = dict(samples=2,first_ms=7,last_ms=8,operators=dict(processes=2))
        frames = [dict(observed_at_ms=i,processes=[dict(pid=k,start_ticks=k+4) for k in (1,2,3)])
                  for i in (7,8)]
        check = lambda f:duty.simultaneous(f,pids,6,9,cost)
        self.assertEqual(check(frames)['simultaneous_samples'],2)
        for op in (lambda f:f[1]['processes'].pop(),
                   lambda f:f[1]['processes'][1].update(start_ticks=900),
                   lambda f:f[1].update(observed_at_ms=7),
                   lambda f:f[1]['processes'][2].update(pid=2)):
            altered=deepcopy(frames)
            op(altered)
            with self.assertRaises(ValueError):
                check(altered)

    def test_per_role_misattribution_and_unverified_counts(self):
        host=proposal()
        forecast=draw(host)
        stage=host['stage']
        _,_,roles,assigned=duty.schedule(forecast,stage)
        table=[[r,assigned[r],assigned[r],assigned[r]-1,1] for r in roles]
        counts=dict(scheduled_duties=assigned.total(),performed_duties=assigned.total(),
                    without_matching_application_duty=0,certificate_included_duties=assigned.total()-len(roles))
        ids=dict(scheduled=roles,performed=roles,certificate_included=roles)
        audit=dict(duty_identities=ids,counts=counts,checkpoint={},verified_elections=forecast['rotations'])
        receipt=dict(duty_audit=audit,campaign_export=dict(report_sha256='r'),
                     metrics=dict(duty_resource_cost=dict(samples=2)))
        result=dict(source=host['source'],tree=host['tree'],draw_sha256='d',plan_sha256='p',
                    report_sha256='r',checkpoint_sha256=duty.fp({}),receipt_sha256='v',
                    terminal_height=831,epochs=160,first_height=513,last_height=828,roles=table,
                    scheduled=256,performed=256,concurrent_workers=256,missed=0,certificate_included=256,
                    simultaneous_samples=2,roles_sha256=duty.fp(table),verified_outside_certificate=256,
                    admission_authorized=False,stage_credit_granted=False,**counts)
        verify=lambda row:duty.require_account(row,host,receipt,'p','d')
        verify(result)
        for name,value in dict(terminal_height=819,first_height=514,epochs=159,missed=1,
                               concurrent_workers=255,performed=255,certificate_included=254,
                               plan_sha256='other',draw_sha256='other',admission_authorized=True,
                               verified_outside_certificate=257,stage_credit_granted=True).items():
            with self.assertRaises(ValueError):
                verify(dict(result,**{name:value}))
        # Preserve aggregate counts and recompute the table hash. The per-seat attribution must still fail.
        for i,delta in enumerate((1,-1)):
            table[i][1]+=delta
            table[i][2]+=delta
            table[i][3]+=delta
        with self.assertRaises(ValueError):
            verify(dict(result,roles_sha256=duty.fp(table)))

    def test_duplicate_keys_invalid(self):
        with self.assertRaises(ValueError):
            duty.parse(b'{"a":1,"a":2}')


class HistoryTests(TestCase):
    def test_json_compatible_with_ordered_random_access(self):
        from exact_history import HistoryWriter, read
        meta = {'terminal':{'height':831},'opening':{'text': "row,\nwith quotes \" and brackets ]}"}}
        rows = [dict(height=i, after=dict(balances={'amount':-i}), notes=[i]) for i in range(1,832)]
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'history'
            with path.open('wb') as out:
                writer = HistoryWriter(out,meta)
                for row in rows:
                    writer.append(row)
                writer.finish()
            self.assertEqual(json.loads(path.read_bytes()), dict(meta,transitions=rows))
            view = read(path,831)
            self.assertEqual(view['terminal'],meta['terminal'])
            stream = view['transitions']
            self.assertEqual(len(stream),831)
            self.assertEqual(stream[509],rows[509])
            self.assertEqual(stream[-4:],rows[-4:])
            self.assertEqual(list(stream),rows)

    def test_partial_and_changed_transitions_refused(self):
        from exact_history import HistoryWriter, read
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'history'
            with path.open('wb') as out:
                writer = HistoryWriter(out,dict(terminal=dict(height=2)))
                with self.assertRaises(ValueError):
                    writer.append(dict(height=2))
                writer.append(dict(height=1))
                with self.assertRaises(ValueError):
                    writer.finish()
                writer.append(dict(height=2))
                writer.finish()
            original = path.read_bytes()
            with self.assertRaises(ValueError):
                read(path,1)
            for broken in (original+b'\n',original[:-3],original[:-7],
                           original.replace(b'{"height":1}',b'{"height":2}'),
                           original.replace(b'{"height":1}',b'{"height":0,"height":1}')):
                path.write_bytes(broken)
                with self.assertRaises(ValueError):
                    read(path,2)

    def test_phase_coverage_tracks_application_certificates_only(self):
        before = dict(committee_roles=list('abcde'),quorum=4,head=dict(block_id='p'),selection_epoch=1)
        after = dict(committee_roles=list('fghi'),head=dict(height=1,block_id='t',state_root='s',chain_id='c'),
                     selection_epoch=2)
        fields = dict(prevote_signers=list('abcd'), precommit_signers=list('abce'),
                      application_signers=list('abde'))
        block = dict(height=1,outgoing=list('abcde'),resulting=list('fghi'),election_epoch=2,
                     checkpoint=dict(height=1,tip='t',chain_id='c',state_root='s'),**fields)
        ordered = ('prevote','precommit','application_certificate')
        seen = [dict(height=1,block_id='t',chain_id='c',parent='p',validator=role,committee_epoch=1,
                     credentials=dict.fromkeys(duty.FAMILIES,'x'),proof_sha256={
                         k:'x' for k,group in zip(ordered,fields.values(),strict=True) if role in group})
                for role in 'abcde']
        tx = dict(included_duties=seen,height=1)
        duty.coherent_roles(block,before,after,tx,1,'c')
        seen[2]['proof_sha256']['application_certificate']='x'
        with self.assertRaises(ValueError):
            duty.coherent_roles(block,before,after,tx,1,'c')

    def test_exact_reader_requires_matching_envelope(self):
        from exact_ladder import validate
        host=proposal()
        validate(host,256,host['source'],host['tree'])
        for key,value in (('schema','docket-184-shared-v1'),('source','c'*40),
                          ('tree','d'*40),('hold',['busy']),('stage',dict(host['stage'],epochs=159)),
                          ('runtime',dict(host['runtime'],public_proof_reservation_bytes=320*1024**2))):
            with self.assertRaises(ValueError):
                validate(dict(host,**{key:value}),256,host['source'],host['tree'])


class CrossReaderTest(TestCase):
    """Generated accounting inputs only. No seals, signing, executable stage or credit."""
    def test_accounting_reads_full_stream_and_refuses_seat_loss(self):
        import gzip
        from exact_history import HistoryWriter, read
        with TemporaryDirectory() as tmp:
            stage = Path(tmp)
            native = stage / 'native'
            (native/'duties').mkdir(parents=True)

            def put(path,value):
                path.write_text(json.dumps(value))
                return duty.digest(path)

            host = proposal()
            schedule = draw(host)
            pin = put(stage/'stage-plan.json',host)
            dp = put(native/'rotation-preflight.json', schedule)
            _,_,roles,assigned = duty.schedule(schedule,host['stage'])
            start, end, last = 512,828,831
            events = {r['height']:r for r in schedule['rotations']}
            rotated = events[end]['incoming'][0]
            retired = next(r for r in roles if r not in events[end]['incoming'])
            ids={r:i+10 for i,r in enumerate(roles)}

            def snapshot(h,active,epoch,tip):
                return dict(head=dict(height=h,chain_id='test',block_id=tip,state_root='unit'),
                            committee_roles=active, selection_epoch=epoch,quorum=2*len(active)//3+1,
                            balances={'alice':633,'bob':67,'fees':0,'payee-'+retired:300},escrow=0)

            blocks = []
            included = Counter()
            before = snapshot(0,[f'seat-{i}' for i in range(4)],0,'opening')
            meta = dict(opening=before,test_supply=1000,terminal=snapshot(
                last,events[end]['incoming'],160,str(last))['head'])
            with (native/'reconciliation.json').open('wb') as out, (
                    native/'local-runtime-samples.jsonl').open('w') as samples:
                writer = HistoryWriter(out,meta)
                for h in range(1,last+1):
                    old = before['committee_roles']
                    event = events.get(h,{})
                    active = event.get('incoming',old)
                    tip = event.get('tip',str(h))
                    epoch = event.get('epoch',before['selection_epoch'])
                    after = snapshot(h,active,epoch,tip)
                    checkpoint = dict(height=h,chain_id='test',tip=tip,state_root='unit')
                    in_window = start < h <= end
                    cert = old[:before['quorum']] if in_window else old
                    block = dict(checkpoint=checkpoint,operation='offline',height=h,eligible=256 if h<=end else 255,
                                 submission_to_retention_ms=1,outgoing=old,resulting=active,election_epoch=epoch,
                                 prevote_signers=old,precommit_signers=old,application_signers=cert)
                    blocks.append(block)
                    entries = []
                    for key in old:
                        phases = dict(prevote='x', precommit='x')
                        if key in cert:
                            phases['application_certificate']='x'
                        entries.append(dict(height=h,parent=before['head']['block_id'],block_id=tip,
                                            chain_id='test',committee_epoch=before['selection_epoch'],
                                            validator=key,proof_sha256=phases,credentials=sorted(duty.FAMILIES)))
                    writer.append(dict(height=h,after=after,balance_changes={'bob':17 if h==510 else 0},
                                       included_duties=entries))
                    workers = {}
                    if in_window:
                        included.update(cert)
                        workers={r:dict(height=h,pid=ids[r],tip=tip,active=r in active) for r in roles}
                        put(native/'duties'/f'{h:08}.json',dict(height=h,parent=before['head']['block_id'],
                            proposal=tip,scheduled=old,included=cert,without_matching_application_duty=[],
                            performed_outbox={r:sorted(duty.FAMILIES) for r in old if r not in cert}))
                    print(json.dumps(dict(observed_at_ms=h,height=h,tip=tip,runtimes=workers,
                                          operation='offline',submission_to_retention_ms=1)), file=samples)
                    before=after
                writer.finish()
            report = dict(blocks=blocks,checkpoint=checkpoint,source=host['source'],tree=host['tree'],
                          test_supply=1000,permanently_exited=retired,rotated_active_role=rotated,
                          retirement_retained_paid_reward=300)
            members = dict(scheduled=roles, performed=roles, certificate_included=sorted(included))
            counts = dict(scheduled_duties=assigned.total(),performed_duties=assigned.total(),
                          certificate_included_duties=included.total(),without_matching_application_duty=0)
            audit = dict(handoff=dict(height=509,disjoint=True),queued_17_test=[510],
                         verified_elections=schedule['rotations'],observed_heights=list(range(513,829)),
                         certified_duty_heights=316,checkpoint=checkpoint,duty_identities=members,counts=counts,
                         exit_events=[[829,retired]],key_events=[[830,rotated]],successor_signed={rotated:True})
            window = dict(start_utc_ms=start,end_utc_ms=end,start_after_height=start,end_height=end,
                          selection_epoch_limit=160,last_selection_epoch=160,common_synchronized=roles,
                          without_verified_duty=[],**members)
            binding = dict(envelope=duty.fp(host),schedule=duty.fp(schedule),roster=duty.fp(roles),
                           diagnostic=False,report_sha256=put(stage/'campaign-stdout.json',report))
            cost = dict(samples=2,first_ms=start,last_ms=end,operators=dict(processes=256))
            receipt = dict(checks={'unit':True},gate_pass=True,campaign_export=binding,duty_audit=audit,
                           duty_window=window,metrics=dict(duty_resource_cost=cost))
            put(native/'verified-local-stage.json',receipt)
            put(native/'cold-proof-recovery.json',dict(checkpoint=blocks[start-1]['checkpoint'],
                corrupt_proof_refused=True,refetched_seals=2,recovery_ms=11))
            put(native/'keyless-reconstruction.json',dict(checkpoint=checkpoint,native_signer=False))
            put(native/'parked-restart.json',dict(height=end,indexed_verified=end,tip=events[end]['tip'],
                role=retired,signing_keys_loaded=False,unchanged_journals=1))
            with gzip.open(stage/'profile-samples.jsonl.gz','wt') as frames:
                for t in (start,end):
                    print(json.dumps(dict(observed_at_ms=t,processes=[
                        dict(pid=i,start_ticks=i) for i in [1,*ids.values()]])),file=frames)
            history = read(native/'reconciliation.json',last)
            result = duty.account(stage,host,pin,dp,report,receipt,history)
            duty.require_account(result,host,receipt,pin,dp)
            self.assertEqual((result['performed_duties'], result['certificate_included_duties'],
                              result['verified_outside_certificate'],result['missed']),(1578,1262,316,0))
            self.assertFalse(result['stage_credit_granted'])
            final = native/'duties'/'00000828.json'
            put(final,dict(duty.read(final),performed_outbox={}))
            with self.assertRaisesRegex(ValueError,'duty mismatch at 828'):
                duty.account(stage,host,pin,dp,report,receipt,history)


class TimingTests(TestCase):
    def test_job_log_cannot_contaminate_deterministic_receipt(self):
        from io import StringIO
        from contextlib import redirect_stderr, redirect_stdout
        from exact_clock import phase
        stdout,log=StringIO(),StringIO()
        with redirect_stderr(log), redirect_stdout(stdout), patch.dict(os.environ,EXACT_N='256'):
            with phase("installed_bridge"):
                print("receipt")
            with self.assertRaises(ValueError), phase("inflate_and_rebuild"):
                raise ValueError("adverse check")
        self.assertEqual(stdout.getvalue(),"receipt\n")
        measurements = [json.loads(row.removeprefix("TEST readback ")) for row in log.getvalue().splitlines()]
        self.assertEqual([row["completed"] for row in measurements],[True,False])
        self.assertTrue(all(row["elapsed_ns"]>0 and row["operators"]==256 for row in measurements))

    def test_legacy_has_no_new_clock_output(self):
        from io import StringIO
        from contextlib import redirect_stderr
        from exact_clock import phase
        log=StringIO()
        with redirect_stderr(log), patch.dict(os.environ,clear=True), phase('installed_bridge'):
            pass
        self.assertEqual(log.getvalue(),'')


class RouteBindingTest(TestCase):
    def test_producer_after_host_upload(self):
        import route_budget as budget
        from tests.test_route_gate import observation
        host=proposal()
        p=host['projection']
        h=host['host']
        r=observation()
        route=budget.estimate(r,r['previous'])
        h.update(budget.producer(h,p,route,90))
        with patch.dict(os.environ,GITHUB_RUN_ID=str(h['run']),SCALE_STOP_AT=str(h['stop_at'])):
            edge = (h['stop_at'] - host['projected_seconds'])*10**9
            local.before_launch(host,edge)
            with self.assertRaisesRegex(ValueError,'short by 1 s'):
                local.before_launch(host,edge+1)
            with patch.dict(os.environ,GITHUB_RUN_ID='99'),self.assertRaisesRegex(ValueError,'unbound'):
                local.before_launch(host,edge)
            with patch.dict(os.environ,SCALE_STOP_AT=str(h['stop_at']+1)),self.assertRaisesRegex(ValueError,'unbound'):
                local.before_launch(host,edge)

    def test_unique_published_draw_and_nested_timings(self):
        from grouped_history import participation_log
        host = proposal()
        pin = '4'*64
        logs = [(1.,'bash scripts/scale_test/installed.sh "stage-$N"'),
                (2.,'Pre-worker TEST draw SHA-256 '+pin+' scheduled=256 duties=1578'),
                (3.,'index="$(python -IB scripts/scale_test/ladder_index.py scale-public)"')]
        phases = [(i+1.,'TEST readback '+json.dumps(dict(phase=key,completed=True,operators=256,
                   start_utc_ns=1+i if i<4 else 1,elapsed_ns=1 if i<4 else 4))) for i,key in enumerate(
            ('restore_and_verify_subsets','copy_and_replay','participation_and_terminal',
             'inflate_and_rebuild','installed_bridge'))]
        verdict=dict(draw_sha256=pin,participation=dict(draw_sha256=pin))
        check=lambda p,v: participation_log(p,v,host,verdict)
        result=check(logs,phases)
        self.assertEqual(result['draw_sha256'],pin)
        for bad in (logs[:1]+logs[2:],logs+logs[1:2],logs[1:2]+logs[:1]+logs[2:],
                    [logs[0],logs[2],logs[1]],[logs[0],(2.,logs[1][1].replace(pin,'5'*64)),logs[2]]):
            with self.assertRaises(ValueError):
                check(bad,phases)
        for bad in (phases[1:],phases[:-1],phases+phases,
                    [(i,s.replace('true','false')) for i,s in phases],
                    [(i,s.replace('elapsed_ns": 4','elapsed_ns": 3')) for i,s in phases]):
            with self.assertRaises(ValueError):
                check(logs,bad)
