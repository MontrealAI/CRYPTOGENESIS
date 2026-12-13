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
        self.assertEqual(len(rows),50)
        self.assertEqual([x['method'] for x in rows[24:26]],['loss','fault'])
        self.assertEqual(rows[24]['schedule'],rows[25]['schedule'])
        del rows[24:26]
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
