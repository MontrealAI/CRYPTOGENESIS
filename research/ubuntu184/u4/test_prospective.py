"""Fault injection only in disposable workspaces. No physical operator actions."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import os
import admission
import batch
import contract as c
import outcomes
import runner
import study


class Boundary(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.folder,self.run,self.claim=admission.locations(self.root,'pair',0)
        self.stage=self.folder/'preparation'
        self.stage.mkdir(parents=True)
        self.plan=dict(config=dict(study='pair',limits=dict(memory=50,
            min_available_outside_budget=20,min_free=10)),cells=[dict(method='one')])
        self.host=dict(cpus=[1,2])
        self.sample=dict(index=0,busy_pct=1,io_pct=1,finished_ns=5,min_available=75)

    def commit(self):
        with patch.object(study,'quiet',return_value=self.sample):
            return admission.commit(self.root,self.stage,self.plan,0,'anchor',self.host,clock=lambda:10)

    def test_slow_immutable_check_precedes_screen(self):
        steps=[]
        def mark(name,result):
            def f(*a):
                steps.append(name)
                return result
            return f
        class SimulatedCrash(Exception): pass
        def crash(*args):
            steps.append('supervisor')
            raise SimulatedCrash()
        self.plan['config']['policy']=dict(max_background_busy_pct=5,max_io_pressure_pct=2)
        with patch.object(c,'plan_entry',return_value=self.plan['cells'][0]),patch.object(runner,'admit'),\
             patch.object(runner,'scope',side_effect=mark('scope',(None,self.host))),\
             patch.object(runner,'assets',side_effect=mark('assets',True)),\
             patch.object(runner.operations,'preflight',side_effect=mark('preflight',[])),\
             patch.object(study,'quiet',side_effect=lambda *a:mark('sample',dict(self.sample,
                  finished_ns=study.time.monotonic_ns()))()),patch.object(runner,'supervise',side_effect=crash):
            with self.assertRaises(SimulatedCrash):
                runner.execute(self.root,self.stage,self.plan,0,'anchor',None,None)
        self.assertEqual(steps,['scope','assets','preflight','sample','supervisor'])
        self.assertEqual(admission.disposition(self.run,self.claim),'ambiguous, no retry')
        with self.assertRaises(ValueError):
            self.commit()

    def test_stale_over_30_seconds_resamples_before_claim(self):
        later=40*c.NS
        with patch.object(study,'quiet',side_effect=[self.sample,dict(self.sample,finished_ns=later)]) as q:
            run,record=admission.commit(self.root,self.stage,self.plan,0,'anchor',self.host,clock=lambda:later+7)
        self.assertEqual(q.call_count,2)
        self.assertEqual(record['age_ns'],7)
        self.assertEqual(c.read(self.claim),record)
        self.assertTrue((self.stage/'expired.jsonl').is_file())
        self.assertFalse((run/'keyless').exists())

    def test_resource_drift(self):
        with patch.object(admission,'volume',return_value=9),self.assertRaises(ValueError):
            self.commit()
        with patch.object(runner,'available',return_value=69),self.assertRaises(ValueError):
            self.commit()
        self.assertEqual(admission.disposition(self.run,self.claim),'pre-worker only')
        self.commit()

    def test_stop_before(self):
        (self.root/'STOP').touch()
        self.assertRaises(ValueError,self.commit)
        self.assertFalse(self.claim.exists())

    def test_stop_after_durable_claim(self):
        save=batch.persist
        def stop(path,data):
            save(path,data)
            (self.root/'STOP').touch()
        with patch.object(batch,'persist',side_effect=stop):
            self.assertRaises(ValueError,self.commit)
        self.assertTrue(self.claim.exists())
        self.assertRaises(ValueError,self.commit)

    def test_partial_claim_never_reused(self):
        self.claim.with_suffix('.pending').touch()
        self.assertRaises(ValueError,self.commit)

    def test_worker_entry_fenced_and_bound(self):
        run,record=self.commit()
        out=run/'keyless'
        out.mkdir()
        intent=dict(plan=self.plan,index=0,prior='anchor',noise=self.sample,admission=record,host=self.host)
        admission.entered(self.root,run,intent)
        self.assertEqual(admission.disposition(run,self.claim),'worker entered')
        self.assertRaises(ValueError,self.commit)
        evidence=admission.readback(out,intent,11,study.time.monotonic_ns())
        self.assertEqual(evidence['age_ns'],5)
        self.assertEqual(evidence['claim'],c.pin(record))
        intent['admission']=dict(record,age_ns=1)
        self.assertRaises(ValueError,admission.readback,out,intent,11,study.time.monotonic_ns())

    def test_preflight_crash_before_claim(self):
        with patch.object(batch,'dispatch',side_effect=RuntimeError('fork failure')):
            self.assertRaises(RuntimeError,admission.attempt,self.root,self.plan,0,'anchor',[0])
        d,=self.folder.glob('preflight-*/disposition.json')
        self.assertEqual(c.read(d)['state'],'pre-worker only')
        self.commit()
        with patch.object(batch,'dispatch') as f:
            self.assertRaises(ValueError,admission.attempt,self.root,self.plan,0,'anchor',[0])
            f.assert_not_called()


class Measurements(TestCase):
    def test_status_choice(self):
        def row(width):
            t=100 if width==1 else 80
            return dict(collector=dict(width=width,latency=dict(scheduled_to_submit=dict(p99_ns=t))),
                metrics=dict(gate='PASS'),phases=dict(drain=dict(ns=10)),peak_including_recovery=100,
                outcomes=dict(latency=dict(due_to_final=dict(p99_ns=t+10)),backlog_cutoff=1,
                per_finalized=dict(cpu_us=10,disk_reads=5,writes=5,tx=6)))
        records=[row(w) for w in (1,8,8,1)]
        self.assertEqual(outcomes.decision(records)['width'],8)
        self.assertEqual(outcomes.decision(records[:-1])['gate'],'HOLD')
        for obj,kw in [(records[1]['phases']['drain'],dict(ns=11)),(records[2]['metrics'],dict(gate='HOLD')),
                (records[1]['outcomes']['per_finalized'],dict(cpu_us=11)),(records[2],dict(peak_including_recovery=101)),
                (records[2]['outcomes'],dict(backlog_cutoff=2)),
                (records[1]['collector']['latency']['scheduled_to_submit'],dict(p99_ns=100))]:
            with patch.dict(obj,kw):
                self.assertEqual(outcomes.decision(records)['width'],1)

    def test_separate_latency_and_work(self):
        rows=[dict(due_ns=0,sent_ns=1,included_ns=25,final_ns=40),
              dict(due_ns=100,sent_ns=102,included_ns=125,final_ns=65*c.NS)]
        cell=dict(method='eth',offered=2,interval_s=64,kind='payment')
        phases={k:dict(cpu_us=3,disk_reads=10,writes=40,tx=70,volume_growth=5)
                for k in ('startup','service','drain')}
        def calc():
            return outcomes.report(cell,rows,dict(finalized=2),phases,500,{})
        r=calc()
        self.assertEqual(r['finalized_per_s'],1/64)
        self.assertEqual((r['backlog_cutoff'],r['backlog_drain']),(1,0))
        self.assertEqual(r['latency']['due_to_inclusion']['p99_ns'],25)
        self.assertEqual(r['latency']['inclusion_to_final']['p99_ns'],65*c.NS-125)
        self.assertEqual(r['per_finalized']['cpu_us'],3)
        self.assertEqual(r['producer_per_finalized']['cpu_us'],4.5)
        self.assertEqual(r['peak_bytes_per_finalized'],250)
        rows[0]['included_ns']=41
        self.assertRaises(ValueError,calc)

    def test_physical_drills(self):
        a,b=list(study.cells('pair'))[24:26]
        self.assertEqual([a['method'],b['method']],['loss','fault'])
        self.assertEqual(study.TOPOLOGY['fault'],(5,25))
        self.assertEqual(runner.allowed_files(a['arm'],a),runner.allowed_files(b['arm'],b))
        self.assertIn('worker.json',runner.allowed_files(b['arm'],b))
        self.assertIn('finish.json',runner.allowed_files(b['arm'],b))


class QuorumSupplement(TestCase):
    def test_single_registered_arm(self):
        case='quorum'
        limits=study.capacity(case,100*c.GIB,800*c.GIB,12)
        self.assertGreater(limits['expected_growth'],4*17176032)
        self.assertGreater(limits['proof'],17176032)
        self.assertRaises(ValueError,study.capacity,case,400000000,800*c.GIB,12)
        plan=study.freeze(case,limits)
        self.assertEqual(plan['cells'],[list(study.cells('pair'))[25]])
        self.assertEqual(study.profile(case),dict(n=25,heights=[8]))
        self.assertEqual(set(plan['config']['layouts']),{'fault'})
        self.assertFalse(plan['score_eligible'])
        runner.admit(plan['config'])
        self.assertEqual(c.plan_entry(plan,0)['method'],'fault')
        self.assertRaises(ValueError,c.plan_entry,plan,1)
        plan['cells'][0]['method']='loss'
        self.assertRaises(ValueError,c.plan_entry,plan,0)

    def test_duplicate_plan_fence(self):
        with TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            other=root/'measured-pair'
            other.mkdir()
            self.assertRaises(ValueError,study.avoid_duplicate,root,'quorum')
            plan=other/'plan.json'
            c.write(plan,dict(plan=dict(cells=list(study.cells('pair')))))
            self.assertRaises(ValueError,study.avoid_duplicate,root,'quorum')
            plan.unlink()
            c.write(plan,dict(plan=dict(cells=[x for x in study.cells('pair') if x['method']!='fault'])))
            study.avoid_duplicate(root,'quorum')
            (root/'measured-quorum').mkdir()
            self.assertRaises(ValueError,study.avoid_duplicate,root,'pair')
            study.avoid_duplicate(root,'reads')

    def test_terminal_required(self):
        plan=study.freeze('quorum',dict(logical_cpus=8,proof=123))
        row=dict(plan=c.pin(plan),cell=plan['cells'][0],active=25,start=1,end=2,
            qualification='verified',score_eligible=False,height=8,terminal_escrow=0,
            metrics=dict(finalized=3,late=0,backlog_drain=0),outage=dict(height=3),
            settlements=dict(settled=1,refunded=1))
        study.compare(row,[],plan,0)
        for diff in (dict(height=7),dict(outage=None),dict(active=24),dict(terminal_escrow=1),
                     dict(settlements=dict(settled=2,refunded=0))):
            self.assertRaises(ValueError,study.compare,dict(row,**diff),[],plan,0)
