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


def simulated_claim(root,run,plan,i,prior,cpus):
    noise={'index':i,'fixture':True}
    with (root/'dispatch.jsonl').open('ab') as journal:
        journal.write(b.claim_row(plan,i,prior,noise)+b'\n')
    run.mkdir()
    b.persist(run/'admitted.json',noise)
    return noise


def interrupted(*args):
    simulated_claim(*args)
    raise InterruptedError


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
             patch.object(b,'dispatch',side_effect=interrupted) as call:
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

    def test_archive_only_ladder_readback(self):
        import contextlib
        import io
        import verify
        from zipfile import ZipFile
        with TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()) as result, \
             patch.object(b,'predecessors'),patch.object(runner,'assets'):
            root=Path(tmp)
            c.write(root/'approval.json',dict(plan=c.sha(b.HERE/'plan.json'),cpus=[1]))
            digest=c.sha(root/'approval.json')
            ram,free=100*c.GIB,800*c.GIB
            limits=b.size(b.profiles()['profiles'][0],ram,free,1,[])
            c.write(root/'stage-64.json',dict(prior=digest,limits=limits,ram=ram,free=free))
            plan=c.freeze(c.config(64,limits))
            cell=plan['cells'][0]
            run=root/'arm-000'
            run.mkdir()
            host=dict(cpus=[1],limits=limits)
            with TemporaryDirectory(dir=root) as temp:
                out=Path(temp)
                c.write(out/'intent.json',dict(prior=digest,index=0,plan=plan,cell=cell,host=host,noise={'test':1}))
                for name in runner.allowed_files(cell['arm'],cell)-{'intent.json'}:
                    c.write(out/name,{})
                c.write(out/'index.json',runner.inventory(out,cell['arm'],cell=cell))
                with ZipFile(run/'proof.zip','x') as archive:
                    for path in out.iterdir():
                        archive.write(path,path.name)
                got=dict(plan=c.pin(plan),cell=cell,host=host,active=64,qualification='verified',
                         terminal_escrow=0,chain='fixture',start=1,end=2,duties={},tip='fixture',height=1,
                         metrics=dict(finalized=cell['offered'],backlog_drain=0,late=0,backlog_stable=True),
                         evidence=c.sha(out/'index.json'),phases={})
                saved=dict(got,prior=digest,archive=c.sha(run/'proof.zip'),peak_including_recovery=2,
                           restore_and_keyless_replay=dict(volume_growth=1))
                c.write(run/'verified.json',saved)
                c.write(root/'receipt-000.json',b.arm_receipt(run,plan,0,digest,digest,out))
            terminal=c.sha(root/'receipt-000.json')
            self.assertFalse(out.exists() or (run/'keyless').exists())
            with patch.object(runner,'replay',return_value=got) as replay:
                verify.verify(root,digest,terminal)
                self.assertEqual(c.loads(result.getvalue())['verified_arms'],1)
                saved['host']['cpus']=[3]
                (run/'verified.json').write_bytes(c.encode(saved))
                self.assertRaisesRegex(ValueError,'CPU selection',verify.verify,root,digest,terminal)
                replay.assert_called_once()

    def test_absent_worker_in_zip(self):
        import verify
        from zipfile import ZipFile
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for arm in c.SYSTEMS:
                path=root/arm
                with ZipFile(path,'x') as archive:
                    for name in runner.COMMON|runner.FILES[arm]|{'index.json'}:
                        archive.writestr(name,b'{}')
                self.assertRaisesRegex(ValueError,'foreign',verify.restore,path,root,arm)


class Restart(unittest.TestCase):
    """Simulated control plane only. Never synthesize dispatchable service evidence."""
    def test_cross_stage_overlap_or_reuse(self):
        boundary=b.advance(dict(start=1,end=10,chain='original'),(0,set()))
        for start,chain in [(10,'another'),(11,'original')]:
            self.assertRaisesRegex(ValueError,'cross-stage',b.advance,dict(start=start,end=20,chain=chain),boundary)

    def test_truncated_prefix_blocks_dispatch(self):
        with TemporaryDirectory() as d,patch.object(b,'verify',return_value={'cpus':[2,3]}), \
             patch.object(b,'dispatch') as call:
            root=Path(d)
            b.persist(root/'dispatch.jsonl',dict(approval='a'*64))
            for name in ('arm-002','receipt-002.json','pass-64.json'):
                path=root/name
                path.touch()
                self.assertRaisesRegex(ValueError,'orphan',b.controller,root,'a'*64)
                path.unlink()
            call.assert_not_called()


    def test_resume_all_and_recheck(self):
        import contextlib
        import io
        calls=[]
        def simulated(root,run,plan,i,prior,cpus):
            cfg=plan['config']
            cell=plan['cells'][i]
            n=cfg['n']
            calls.append((n,i))
            noise=simulated_claim(root,run,plan,i,prior,cpus)
            out=run/'keyless'
            out.mkdir()
            host=dict(cpus=cpus,limits=cfg['limits'])
            c.write(out/'intent.json',dict(prior=prior,index=i,plan=plan,cell=cell,host=host,noise=noise))
            for name in runner.allowed_files(cell['arm'],cell)-{'intent.json'}:
                c.write(out/name,{})
            c.write(out/'index.json',runner.inventory(out,cell['arm'],cell=cell))
            c.write(run/'proof.zip',{})
            c.write(run/'verified.json',dict(prior=prior,plan=c.pin(plan),host=host,cell=cell,
                    active=n,qualification='verified',terminal_escrow=0,chain=f'{n}-{i}',start=len(calls)*10+1,end=len(calls)*10+2,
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


class LadderAdmission(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.run=self.root/'arm-000'
        self.journal=self.root/'dispatch.jsonl'
        self.limits=b.size(b.profiles()['profiles'][0],100*c.GIB,800*c.GIB,1,[])
        self.plan=c.freeze(c.config(64,self.limits))
        b.persist(self.root/'approval.json',dict(cpus=[1],ssd='test'))
        self.digest=c.sha(self.root/'approval.json')
        b.persist(self.journal,dict(approval=self.digest))
        self.expected=c.sha(self.journal)
        b.persist(self.root/'stage-64.json',dict(limits=self.limits,prior=self.digest))

    def reserve(self):
        import study
        start=10*c.NS
        ticks=[dict(ns=start+j*c.NS,cpu={'cpu1':[0,0,0,j,0,0,0,0]},io=0,ram=100*c.GIB)
               for j in range(31)]
        noise=dict(study.window(ticks,[1],self.limits,0),samples=ticks)
        with patch.object(study,'quiet',return_value=noise),patch.object(b,'device',return_value='test'), \
             patch.object(b.time,'monotonic_ns',return_value=40*c.NS), \
             patch.object(b.host,'volume',return_value=800*c.GIB),patch.object(runner,'available',return_value=100*c.GIB):
            return b.reserve(self.root,self.run,self.plan,0,self.digest,dict(cpus=[1]),self.expected)

    def test_one_durable_claim(self):
        noise=self.reserve()
        self.assertEqual(b.read_journal(self.root)[1],b.claim_row(self.plan,0,self.digest,noise))
        self.assertEqual(c.read(self.run/'admitted.json'),noise)
        self.assertRaisesRegex(ValueError,'journal',self.reserve)
        self.assertEqual(len(b.read_journal(self.root)),2)

    def test_torn_record_and_missing_newline(self):
        self.journal.write_bytes(self.journal.read_bytes().rstrip())
        self.assertRaisesRegex(ValueError,'torn',self.reserve)
        self.assertFalse(self.run.exists())

    def test_changed_stage(self):
        path=self.root/'stage-64.json'
        corrupt=c.read(path)
        corrupt['limits']['proof']+=1
        path.write_bytes(c.encode(corrupt))
        self.assertRaisesRegex(ValueError,'allocation drift',self.reserve)
        self.assertEqual(c.sha(self.journal),self.expected)

    def test_stop_before_claim(self):
        (self.root/'STOP').touch()
        self.assertRaisesRegex(ValueError,'operator stop',self.reserve)
        self.assertEqual(c.sha(self.journal),self.expected)
        self.assertFalse(self.run.exists())

    def test_early_refusal_does_not_consume_arm(self):
        with patch.object(runner,'scope',return_value=(None,dict(cpus=[1]))), \
             patch.object(runner,'assets'),patch.object(operations,'preflight',return_value=['too busy']), \
             patch.object(runner,'supervise') as start:
            self.assertRaisesRegex(ValueError,'too busy',runner.execute,self.root,self.run,self.plan,0,
                                   self.digest,None,None,journal_pin=self.expected)
            start.assert_not_called()
        self.assertEqual(c.sha(self.journal),self.expected)
        self.assertFalse(self.run.exists())
        self.reserve()
        self.assertEqual(len(b.read_journal(self.root)),2)
