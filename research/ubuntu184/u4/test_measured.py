"""Read-only and synthetic negative controls. No host dispatch."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import copy
import batch, contract as c, l1, operations, polling, runner, study


class Collection(TestCase):
    def setUp(self):
        self.names=[f'r{i:02}' for i in range(64)]
        self.pids=list(range(1000,1064))
        self.chain=SimpleNamespace(height=5,tip='head',_state={'validators':set(self.names[:5])})
        self.states={r:dict(pid=p,height=5,tip='head',active=i<5)
                     for i,(r,p) in enumerate(zip(self.names,self.pids))}

    def observer(self,k,fn=None):
        o=polling.Observer(fn or self.states.get,self.names,self.pids,k,BytesIO())
        self.addCleanup(o.close)
        return o

    def test_exact_snapshot(self):
        a,b=(self.observer(k) for k in (1,8))
        self.assertEqual(a.snapshot(self.chain),b.snapshot(self.chain))
        self.assertEqual(list(b.snapshot(self.chain)),self.names)
        for o in (a,b):
            for key,value in [('tip','fork'),('pid',999),('active',False),('height',4),('height',6)]:
                with self.subTest(k=o.width,key=key,value=value),patch.dict(self.states['r00'],{key:value}):
                    self.assertRaises(ValueError,o.snapshot,self.chain)
            del self.states['r00']
            self.assertRaises(ValueError,o.snapshot,self.chain)
            self.states['r00']=dict(pid=1000,height=5,tip='head',active=True)

    def test_bad_roster_or_width(self):
        for width in (0,-1,65,True):
            self.assertRaises(ValueError,self.observer,width)
        for roles,pids in [(self.names,self.pids[:-1]),(self.names,[1]*64),(['r']*64,self.pids)]:
            self.assertRaises(ValueError,polling.Observer,self.states.get,roles,pids,8,None)

    def test_pending_subset_retries(self):
        for width in (1,8):
            lagged=[]
            def read(r):
                if r=='r47' and not lagged:
                    lagged.append(r)
                    return {}
                return self.states[r]
            o=self.observer(width,read)
            def wait(fn,label):
                self.assertFalse(fn())
                self.assertTrue(fn())
            with o.event(5,'work',0) as x:
                o.wait(SimpleNamespace(wait=wait),5,'work')
                self.assertEqual((x['polls'],x['retries'],x['reads']),(2,1,65))
                self.assertEqual(len(o.snapshot(self.chain)),64)
                self.assertEqual(x['reads'],129)

    def test_timeout_failure_and_advanced_height(self):
        for width in (1,8):
            o=self.observer(width)
            with self.assertRaises((TimeoutError,ValueError)):
                o.gather(self.names,monotonic_ns()-1)
            with patch.dict(self.states['r02'],height=6),self.assertRaises(ValueError),o.event(5,'work',0):
                o.wait(SimpleNamespace(wait=lambda f,label:f()),5,'work')
            row=c.loads(o.trace.getvalue())
            self.assertFalse(row['complete'])
            self.assertEqual(row['errors'],1)

    def test_attribution(self):
        with TemporaryDirectory() as d:
            f=Path(d)/'collector.jsonl'
            phases={k:[1,1] for k in polling.PHASES}
            obs=dict(height=1,width=8,label='work',complete=True,errors=0,polls=1,retries=0,reads=128,
                     phases=phases,pending_reads=[0,0],submitted_ns=17,included_ns=24,verified_ns=26,tx='a')
            rows=[dict(heights=[1],sent_ns=15,due_ns=10,final_ns=29,txs=['a'],steps_ns=[29])]
            def read(**kw):
                f.write_bytes(c.encode(dict(obs,**kw))+b'\n')
                return polling.summarize(f,dict(width=8),rows,[('work',(0,None))],64)
            self.assertEqual([x['total_ns'] for x in read()['latency'].values()],[7,7,2,3])
            for change in (dict(width=1),dict(pending_reads=[2,0]),dict(verified_ns=23),dict(reads=127),dict(tx='b'),dict(submitted_ns=1)):
                self.assertRaises(ValueError,read,**change)


class Study(TestCase):
    def test_matching(self):
        rows=list(study.cells('pair'))
        self.assertEqual(len(rows),49)
        self.assertEqual(rows[-1]['method'],'loss')
        for i in range(0,48,2):
            a,b=rows[i:i+2]
            self.assertEqual({a['method'],b['method']},{'one','eth'} if i<24 else {'native','five'})
            for k in ('kind','repeat','interval_s','offered','schedule'):
                self.assertEqual(a[k],b[k])
            if a['repeat']<3:
                self.assertEqual(rows[i+6]['method'],b['method'])
        self.assertEqual(study.TOPOLOGY['one'],study.TOPOLOGY['eth'])
        self.assertEqual([x['width'] for x in study.cells('reads')],[1,8,8,1])
        self.assertEqual(study.profile('reads')['heights'],[184]*4)
        self.assertEqual(len({x['schedule'] for x in study.cells('reads')}),1)

    def test_schedule_refusal(self):
        a=study.freeze('reads',dict(proof=123,logical_cpus=8))
        self.assertEqual(study.entry(a,0)['offered'],34)
        for field in ('width','repeat','interval_s','schedule','method'):
            b=copy.deepcopy(a)
            b['cells'][0][field]=None
            self.assertRaises(ValueError,study.entry,b,0)

    def test_one_stack_ethereum_stage(self):
        with TemporaryDirectory() as d:
            script,_,_=l1.stage(Path(d),25,12)
            self.assertIn('COUNT = 25\n',script.read_text())
            self.assertIn("GOMAXPROCS='12'",script.read_text())

    def test_drift_not_a_quota(self):
        lim=batch.size(study.profile('reads'),100*c.GIB,800*c.GIB,12,[])
        check=lambda free:operations._capacity(64,lim,free,100*c.GIB,65536,[])
        self.assertEqual(check(800*c.GIB-4096),[])
        self.assertEqual(check(lim['min_free']),[])
        self.assertTrue(check(lim['min_free']-1))

    def test_single_placement(self):
        cfg=study.config('pair',dict(logical_cpus=8,proof=100))
        for cell in (list(study.cells('pair'))[1],list(study.cells('pair'))[25]):
            k=cell['method']
            n=3 if k=='eth' else 25
            roles=list(map(str,range(25)))
            self.assertEqual(c.binding(cfg,cell,roles,dict(id='x'),list(range(1,n+1)))['layout']['stacks'],
                             study.TOPOLOGY[k][0])
            self.assertRaises(ValueError,c.binding,cfg,cell,roles,dict(id='x'),[2]*n)


class Admission(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/'measured-reads'
        self.folder.mkdir()
        self.run=self.root/'measured-reads-000'
        self.claim=self.folder/'claim-000.json'
        self.limits=batch.size(study.profile('reads'),100*c.GIB,800*c.GIB,1,[])
        self.plan=study.freeze('reads',self.limits)
        self.cfg=self.plan['config']
        self.planpath=self.folder/'plan.json'
        batch.persist(self.planpath,dict(plan=self.plan,cpus=[1],device='test'))
        self.prior=c.sha(self.planpath)

    @staticmethod
    def ticks():
        # A two-second burst, then idle. The first full window fails, the next passes.
        return [dict(ns=i*c.NS,io=0,ram=100*c.GIB,
                     cpu={'cpu1':[min(2,i)*100,0,0,max(0,i-2)*100,0,0,0,0]})
                for i in range(32)]

    def sample(self):
        ticks=self.ticks()[1:]
        return dict(study.window(ticks,[1],self.limits,0),samples=ticks)

    def reserve(self):
        with patch.object(batch,'device',return_value='test'),patch.object(study,'volume',return_value=800*c.GIB), \
                patch.object(runner,'available',return_value=100*c.GIB):
            return study.reserve(self.root,self.run,self.plan,0,self.prior,dict(cpus=[1]))

    def test_stride_without_shortening(self):
        ticks=self.ticks()
        with patch.object(study.time,'sleep'), patch.object(study.time,'monotonic_ns',side_effect=[t['ns'] for t in ticks]), \
                patch.object(study,'volume',return_value=800*c.GIB),patch.object(runner,'available',return_value=100*c.GIB), \
                patch.object(runner.host,'pressure',return_value=0),patch.object(runner.host,'cpu_sample',side_effect=[t['cpu'] for t in ticks]):
            result=study.quiet(self.root,[1],self.cfg,0,self.folder)
        self.assertEqual(result,self.sample())
        self.assertEqual(result['duration_ns'],30*c.NS)
        self.assertEqual(result['finished_ns'],31*c.NS)
        self.assertEqual(len((self.folder/'pressure.jsonl').read_bytes().splitlines()),2)
        self.assertFalse(self.claim.exists())

    def test_reject_bad_evidence(self):
        for field,value in [('busy_pct',0),('index',1),('finished_ns',32*c.NS),('io_pct',1)]:
            bad=dict(self.sample(),**{field:value})
            self.assertRaises(ValueError,study.verify_sample,bad,[1],self.cfg,0)
        for field,value in [('ram',0),('io',800000),('ns',33*c.NS),('cpu',{})]:
            ticks=self.ticks()[1:]
            ticks[-1][field]=value
            with self.assertRaises(ValueError):
                row=study.window(ticks,[1],self.limits,0)
                study.verify_sample(dict(row,samples=ticks),[1],self.cfg,0)
        self.assertRaises(ValueError,study.window,self.ticks()[:30],[1],self.limits,0)

    def test_stale_before_claim_resamples_once(self):
        with patch.object(study,'quiet',return_value=self.sample()) as sample, \
                patch.object(study.time,'monotonic_ns',side_effect=[62*c.NS,63*c.NS]), \
                patch.object(study,'entry',return_value=self.plan['cells'][0]):
            # Second sample must have a new finish time.
            newer=self.sample()
            for tick in newer['samples']:
                tick['ns']+=32*c.NS
            newer['finished_ns']+=32*c.NS
            sample.side_effect=[self.sample(),newer]
            self.assertEqual(self.reserve(),newer)
            self.assertEqual(sample.call_count,2)
        self.assertEqual(c.read(self.claim)['admission'],c.pin(newer))
        self.assertEqual(c.read(self.run/'admitted.json'),newer)

    def test_stop_or_changed_predecessor_before_claim(self):
        with patch.object(study,'quiet',return_value=self.sample()):
            (self.root/'STOP').touch()
            self.assertRaisesRegex(ValueError,'operator stop',self.reserve)
            (self.root/'STOP').unlink()
            self.prior='changed'
            self.assertRaisesRegex(ValueError,'predecessor',self.reserve)
        self.assertFalse(self.claim.exists() or self.run.exists())

    def test_preflight_refusal_does_not_claim(self):
        with patch.object(runner,'scope',return_value=(None,dict(cpus=[1]))),patch.object(runner,'assets'), \
                patch.object(operations,'preflight',return_value=['no headroom']),patch.object(runner,'supervise') as start:
            self.assertRaisesRegex(ValueError,'headroom',runner.execute,self.root,self.run,self.plan,0,self.prior,None,None)
            start.assert_not_called()
        self.assertFalse(self.claim.exists() or self.run.exists())

    def test_postclaim_stop_never_spawns(self):
        noise=self.sample()
        with patch.object(study,'quiet',return_value=noise),patch.object(study.time,'monotonic_ns',return_value=32*c.NS):
            self.reserve()
            self.assertRaisesRegex(ValueError,'occupied',self.reserve)
        (self.run/'keyless').mkdir()
        (self.root/'STOP').touch()
        with patch.object(runner.host,'snapshot',return_value={}),patch.object(runner.subprocess,'Popen') as start:
            self.assertRaisesRegex(ValueError,'operator stop',runner.supervise,self.run,None,[],self.limits,noise)
            start.assert_not_called()
        self.assertTrue(self.claim.exists())

    def test_worker_evidence_is_mandatory(self):
        for case in ('reads','pair'):
            for cell in study.cells(case):
                self.assertIn('worker.json',runner.allowed_files(cell['arm'],cell))
        self.assertNotIn('worker.json',runner.allowed_files('sovereign'))

    def test_real_process_and_boundary_record(self):
        import os
        out=self.run/'keyless'
        out.mkdir(parents=True)
        (self.root/'cgroup.procs').write_text(str(os.getpid()))
        noise=self.sample()
        start=monotonic_ns()
        for tick in noise['samples']:
            tick['ns']+=start-31*c.NS
        noise['finished_ns']=start
        with patch.object(runner.host,'snapshot',return_value={'ns':start}),patch.object(runner,'guard'), \
                patch.object(runner,'available',return_value=100*c.GIB):
            runner.supervise(self.run,self.root,['/usr/bin/true'],self.limits,noise)
        end=monotonic_ns()
        witness=c.read(out/'worker.json')
        intent=dict(noise=noise,index=0,host=dict(cpus=[1]))
        runner.verify_boundary(intent,self.cfg,witness,start,end)
        for key,value in [('requested_ns',start+31*c.NS),('spawned_ns',start-1),
                          ('disposition','unknown'),('admission','other')]:
            self.assertRaises(ValueError,runner.verify_boundary,intent,self.cfg,dict(witness,**{key:value}),start,end)

    def test_archive_only_predecessor_and_sample_binding(self):
        from zipfile import ZipFile
        noise=self.sample()
        cell=self.plan['cells'][0]
        self.run.mkdir()
        intent=dict(prior=self.prior,noise=noise)
        proof=self.run/'proof.zip'
        with ZipFile(proof,'x') as z:
            for name in runner.allowed_files(cell['arm'],cell)|{'index.json'}:
                z.writestr(name,c.encode(intent if name=='intent.json' else {}))
        saved=dict(archive=c.sha(proof),prior=self.prior,active=64)
        c.write(self.run/'verified.json',saved)
        receipt=dict(zip=saved['archive'],prior=self.prior,result=c.sha(self.run/'verified.json'),
                     admission=c.pin(noise),evidence='fixture')
        with patch.object(runner,'replay',return_value=dict(active=64)) as replay:
            self.assertEqual(study.replay(self.run,receipt,self.plan,0,self.prior),saved)
            receipt['admission']='other'
            self.assertRaisesRegex(ValueError,'pressure',study.replay,self.run,receipt,self.plan,0,self.prior)
            replay.assert_called_once()
