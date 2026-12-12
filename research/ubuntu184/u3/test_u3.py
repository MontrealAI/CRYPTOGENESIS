"""Offline controls. Synthetic observation fields can only exercise the arm reader, never issue a receipt."""
from copy import deepcopy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import contract as c
import native
import rotating
import runner


class Topology(unittest.TestCase):
    def test_planned_series(self):
        cfg=c.config(extend=[4096])
        for profile in cfg['series']:
            x=c.config(**profile,extend=[4096])
            runner.admit(x)
            self.assertEqual(cfg['series'],x['series'])
            self.assertEqual(x['comparison'],'NOT COMPARABLE')
            self.assertEqual(x['topology']['pool_sizes'],[profile['n']])
            self.assertEqual(x['topology']['operator_domains'],1)
        self.assertRaises(ValueError,c.config,extend=[5000])
        self.assertRaises(ValueError,c.config,extend=[2049,2048])
        x=c.config(8192,adapter='rotating',proof_bytes=1<<30,extend=[4096,8192])
        self.assertRaisesRegex(ValueError,'committee per slot',runner.admit,x)

    def test_unsupported(self):
        for params,message in [
          (dict(n=64),'full TEST genesis'),(dict(n=25,eth=2),'EL/BN'),
          (dict(n=25,native_signers=3),'custody'),(dict(n=25,pool_sizes=[11,14]),'multi-pool'),
          (dict(n=25,adapter='rotating'),'reservation'),
          (dict(n=64,adapter='rotating',committee=14,proof_bytes=1<<30),'5..13'),
          (dict(n=7,adapter='rotating',proof_bytes=1<<30),'disjoint'),
          (dict(n=50,adapter='rotating',proof_bytes=1<<30),'unregistered')]:
            self.assertRaisesRegex(ValueError,message,runner.admit,c.config(**params))
        self.assertRaisesRegex(ValueError,'partition',c.config,25,pool_sizes=[12,12])
        self.assertRaises(ValueError,c.config,64,adapter='rotating',proof_bytes=0)

    def test_schedule(self):
        full=c.config(25)
        for n in (25,64,100,256,512,1024,2048):
            for k in (5,9,13):
                cfg=c.config(n,adapter='rotating',proof_bytes=1<<30,committee=k)
                runner.admit(cfg)
                self.assertEqual(list(c.programme(cfg)),list(c.programme(full)))
                cell=next(c.programme(cfg))
                events=list(rotating.schedule(cfg,cell))
                self.assertEqual(sum(kind=='work' for kind,_ in events),cell['offered'])
                self.assertEqual(sum(kind=='register' for kind,_ in events),n-4)
                draws=[size for kind,size in events if kind=='commit']
                self.assertEqual(draws[:2],[k,4])
                self.assertEqual(len(draws),3+(n-4+k-1)//k)

    def test_nondefault_inputs(self):
        cfg=c.config(25,adapter='rotating',committee=7,proof_bytes=1<<28)
        changed=deepcopy(cfg)
        changed['topology']['adapter']='full'
        self.assertRaisesRegex(ValueError,'drift',c.validate,changed)
        import l1
        with TemporaryDirectory() as d:
            path,_,_=l1.stage(Path(d),53,12)
            self.assertIn("GOMAXPROCS='12'",path.read_text())
            self.assertIn('COUNT = 53',path.read_text())

    def test_exploration_requires_resources(self):
        limits=c.config()['limits']
        self.assertFalse(runner.room([],limits))
        phase=dict(ns=10*c.NS,cpu_us=1000,tx=333,writes=22)
        record=dict(phases={'service':phase},restore_and_keyless_replay=phase,peak_bytes=5)
        self.assertTrue(runner.room([record],limits))
        self.assertFalse(runner.room([{**record,'peak_bytes':limits['memory']//2}],limits))
        for key,number in [('volume_growth',limits['growth']),('cpu_us',10**10),('writes',limits['writes']),
                           ('tx',limits['tx'])]:
            self.assertFalse(runner.room([{**record,'phases':{'service':dict(phase,**{key:number})}}],limits))


class SignedAdapter(unittest.TestCase):
    def test_projection_roundtrip(self):
        import overlap as o
        library=Path(os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO'])
        self.assertEqual(c.sha(library),c.pilot.PROVIDER)
        # Smallest disjoint 5+4 shape, deliberately outside the live ladder.
        n=9
        roles=native.names(n)
        cfg=c.config(n,adapter='rotating',proof_bytes=1<<30)
        cell=next(x for x in c.programme(cfg) if x['arm']=='sovereign' and x['kind']=='job')
        endpoints={r:o.Endpoint('127.0.0.1',8800+i,r,o.sha256(r.encode()).hexdigest()) for i,r in enumerate(roles)}
        tls=o.CommitteeTestTransport(endpoints,[e.pin for e in endpoints.values()])
        ctx=rotating.material(n,5,library,tls)
        chain,keys=ctx[:2]
        with TemporaryDirectory() as tmp:
            stub=SimpleNamespace(private=Path(tmp),chain=chain,tls=tls)
            self.assertRaisesRegex(ValueError,'signature floor',rotating.stage,stub,ctx,
                                   c.config(n,adapter='rotating',proof_bytes=1),cell)
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            plan,events=rotating.stage(SimpleNamespace(private=root,chain=chain,tls=tls),ctx,cfg,cell)
            self.assertEqual(chain.height,0)
            c.write(root/'genesis.json',chain.genesis)
            rows=c.offers('job',0)
            rows[0].update(heights=[],txs=[])
            placeholders=list(range(1,n+1))
            with (root/'certificates.jsonl').open('xb') as f:
                for label,data in events:
                    if label=='work' and not rows[0]['txs']:
                        c.write(root/'binding.json',rotating.inventory(chain,cfg,cell,placeholders))
                    intent=plan.intent(chain)
                    s=o.seal(chain,keys,intent)
                    extras=o.outboxes(chain,keys,s)
                    proof={**extras,s['proposal']['validator']:[s['proposal'],*extras.get(s['proposal']['validator'],[])]}
                    self.assertEqual(native.supplement(s,proof),extras)
                    chain=o.verify_certified(chain,s)
                    plan.check(chain)
                    if label=='work':
                        rows[0]['heights'].append(chain.height)
                        rows[0]['txs'].append(c.pin(intent))
                    states={r:[i,chain.height,chain.tip,r in chain._state['validators']]
                            for r,i in zip(roles,placeholders)}
                    f.write(c.encode(dict(seal=s,states=states,outboxes=extras))+b'\n')
            c.write(root/'rows.json',rows)
            receipt=rotating.replay(root,cfg,cell)
            self.assertEqual((receipt['terminal_escrow'],receipt['active'],receipt['simultaneous_seats']),(0,9,5))
            self.assertRaises(ValueError,runner.admit,cfg)
            self.assertRaises(ValueError,runner.inventory,root,'sovereign')
            first=c.read(root/'binding.json')
            first['members'][0]='substitute'
            (root/'binding.json').write_bytes(c.encode(first))
            self.assertRaisesRegex(ValueError,'binding',rotating.replay,root,cfg,cell)


if __name__=='__main__':
    unittest.main()
