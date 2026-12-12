import copy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import batch as b
import contract as c
import l1
import runner
import operations


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan=b.profiles()
        cls.profile=cls.plan['profiles'][0]
        cls.limits=b.size(cls.profile,100*c.GIB,800*c.GIB,14,[])
        cls.cfg=c.config(64,cls.limits)

    def test_all_profiles(self):
        self.assertEqual([x['n'] for x in self.plan['profiles']],[64,128,256,512,1024,2048])
        for x in self.plan['profiles']:
            self.assertEqual(x['arms'],24)
            self.assertEqual(x['comparison'],'NOT COMPARABLE')
            self.assertIsNone(x['observed'])
            self.assertEqual(x['programme'],self.profile['programme'])
            with TemporaryDirectory() as d:
                path,_,_=l1.stage(Path(d),x['n'],14)
                self.assertIn(f"COUNT = {x['n']}\n",path.read_text())

    def test_no_fallback(self):
        self.assertRaises(ValueError,c.config,100,self.limits)
        self.assertTrue(operations.assess(64,64,1,64,1,'full'))
        self.assertTrue(operations.assess(64,1,1,64,1,'rotating'))
        self.assertTrue(operations.assess(64,64,64,64,1,'rotating'))

    def test_resource_scaling(self):
        larger=b.size(self.profile,150*c.GIB,1200*c.GIB,24,[])
        for key in ('logical_cpus','memory','proof','growth'):
            self.assertGreater(larger[key],self.limits[key])
        self.assertGreater(larger['proof'],32*c.GIB)
        self.assertRaisesRegex(ValueError,'SSD',b.size,self.profile,100*c.GIB,100,14,[])
        prev=dict(n=64,archive_bytes=100,max_height=190,growth=100,peak=52*c.GIB)
        self.assertRaisesRegex(ValueError,'RAM',b.size,self.plan['profiles'][1],100*c.GIB,800*c.GIB,14,[prev])

    def test_substitution(self):
        p=c.freeze(self.cfg)
        for key in ('arm','kind','offered','schedule','repeat'):
            x=copy.deepcopy(p)
            x['cells'][0][key]=None
            self.assertRaises(ValueError,c.plan_entry,x,0)
        for mutation in ('builds','layouts','policy','topology'):
            x=copy.deepcopy(p)
            x['config'][mutation]={}
            self.assertRaises(ValueError,c.plan_entry,x,0)

    def test_claim_fence(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            run=root/'arm-000'
            self.assertRaises(ValueError,b.safe_resume,run,True)
            b.safe_resume(run,False)
            run.mkdir()
            self.assertRaises(ValueError,b.safe_resume,run,False)
            b.checkpoint(root,'done.json',dict(done=True))
            self.assertRaises(ValueError,b.checkpoint,root,'done.json',dict(done=False))

    def test_interrupted_before_receipt(self):
        with TemporaryDirectory() as d, patch.object(b,'verify',return_value={'cpus':[1,2]}), \
             patch.object(b,'read',side_effect=lambda p:self.plan if p==b.HERE/'plan.json' else c.read(p)), \
             patch.object(b.host,'volume',return_value=800*c.GIB), \
             patch.object(runner,'available',return_value=100*c.GIB), \
             patch.object(b,'dispatch',side_effect=InterruptedError) as call:
            root=Path(d)
            self.assertRaises(InterruptedError,b.controller,root,'a'*64)
            self.assertEqual(call.call_count,1)
            self.assertRaisesRegex(ValueError,'unresolved',b.controller,root,'a'*64)
            self.assertEqual(call.call_count,1)

    def test_host_boundary(self):
        with TemporaryDirectory() as d:
            self.assertRaises(ValueError,runner.scope,Path(d),self.limits)

    def test_duty_uniqueness(self):
        import beacon
        votes={(1,2):set(range(43)),(2,3):set(range(43))}
        self.assertEqual(beacon.quorum_path(votes,64,1,2),43)
        votes[1,2].pop()
        self.assertRaises(ValueError,beacon.quorum_path,votes,64,1,2)

    def test_operator_stop(self):
        with TemporaryDirectory() as d, patch.object(b,'verify',return_value={'cpus':[1,2]}), \
             patch.object(b,'read',side_effect=lambda p:self.plan if p==b.HERE/'plan.json' else c.read(p)), \
             patch.object(b.host,'volume',return_value=800*c.GIB), \
             patch.object(runner,'available',return_value=100*c.GIB),patch.object(b,'dispatch') as call:
            root=Path(d)
            (root/'STOP').touch()
            self.assertRaisesRegex(ValueError,'operator stop',b.controller,root,'a'*64)
            call.assert_not_called()

class Archives(unittest.TestCase):
    def test_foreign_archive_member(self):
        import verify
        from zipfile import ZipFile
        with TemporaryDirectory() as d:
            path=Path(d)/'proof.zip'
            with ZipFile(path,'x') as z:
                for name in runner.COMMON|runner.FILES['sovereign']|{'index.json','unexpected'}:
                    z.writestr(name,b'{}')
            self.assertRaisesRegex(ValueError,'foreign',verify.restore,path,Path(d),'sovereign')

    def test_prior_receipt_changed(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            for arm in c.SYSTEMS:
                path=root/'u2'/arm
                path.mkdir(parents=True)
                for name in runner.COMMON|runner.FILES[arm]:
                    c.write(path/name,{})
                c.write(path/'index.json',runner.inventory(path,arm))
            with patch.object(b,'U2',{a:c.sha(root/'u2'/a/'index.json') for a in c.SYSTEMS}):
                b.predecessors(root)
                (root/'u2/ethereum/beacon.jsonl').write_bytes(b'altered')
                self.assertRaisesRegex(ValueError,'drift',b.predecessors,root)

    def test_serial_check(self):
        cfg=c.config(64,dict(logical_cpus=2,proof=1))
        plan=c.freeze(cfg)
        rows=[dict(plan=c.pin(plan),cell=cell,start=i*10+1,end=i*10+5,chain=str(i),
                   host='same',qualification='verified',active=64) for i,cell in enumerate(plan['cells'])]
        self.assertEqual(c.ensure_serial(rows,plan),24)
        for key,val in [('chain','0'),('start',2),('qualification','failed'),('host','different'),('active',63)]:
            bad=copy.deepcopy(rows)
            bad[1][key]=val
            self.assertRaises(ValueError,c.ensure_serial,bad,plan)

class Restart(unittest.TestCase):
    """Simulated control plane only. Never synthesize dispatchable service evidence."""
    def test_resume_all_and_recheck(self):
        import contextlib
        import io
        calls=[]
        def simulated(root,run,plan,i,prior,cpus):
            cfg=plan['config']
            cell=plan['cells'][i]
            n=cfg['n']
            calls.append((n,i))
            out=run/'keyless'
            out.mkdir()
            host=dict(cpus=cpus,limits=cfg['limits'])
            c.write(out/'intent.json',dict(prior=prior,index=i,plan=plan,cell=cell,host=host))
            for name in (runner.COMMON|runner.FILES[cell['arm']])-{'intent.json'}:
                c.write(out/name,{})
            c.write(out/'index.json',runner.inventory(out,cell['arm']))
            c.write(run/'proof.zip',{})
            c.write(run/'verified.json',dict(prior=prior,plan=c.pin(plan),host=host,cell=cell,
                    active=n,qualification='verified',terminal_escrow=0,chain=str(i),start=i*10+1,end=i*10+2,
                    metrics=dict(finalized=cell['offered'],backlog_drain=0,late=0,backlog_stable=True),
                    evidence=c.sha(out/'index.json'),archive=c.sha(run/'proof.zip'),duties={},tip='fixture',
                    height=1,peak_including_recovery=2,phases={},restore_and_keyless_replay=dict(volume_growth=1)))
            if len(calls)==1:
                (root/'STOP').touch()
        with TemporaryDirectory(dir='/tmp') as d,contextlib.redirect_stdout(io.StringIO()), \
             patch.object(b,'verify',return_value={'cpus':[2,3]}),patch.object(b.host,'volume',return_value=800*c.GIB), \
             patch.object(runner,'available',return_value=100*c.GIB),patch.object(b,'dispatch',side_effect=simulated), \
             patch.object(b,'max_height',return_value=200):
            root=Path(d)
            self.assertRaisesRegex(ValueError,'operator stop',b.controller,root,'a'*64)
            (root/'STOP').unlink()
            b.controller(root,'a'*64)
            self.assertEqual(calls,[(n,i) for n in c.RUNGS for i in range(24)])
            b.controller(root,'a'*64)
            self.assertEqual(len(calls),144)
            self.assertEqual(len(list(root.glob('pass-*.json'))),6)
            (root/'arm-024/keyless/rows.json').write_bytes(b'changed')
            self.assertRaisesRegex(ValueError,'archive changed',b.controller,root,'a'*64)
            self.assertEqual(len(calls),144)
