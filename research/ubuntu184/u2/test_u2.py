"""Offline regression, corruption and sequencing controls. No dispatch."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import contract as c
import beacon
import l1
import native
import runner
from test_ethereum import fixture
from ethereum import audit


class Contract(unittest.TestCase):
    def test_whole_ladder(self):
        for n in c.RUNGS:
            cfg = c.config(n)
            cells = list(c.programme(cfg))
            self.assertEqual(len(cells),6 if n==7 else 24)
            self.assertTrue(all(row['category']=='smoke' for row in cells[:6]))
            self.assertEqual(cfg['comparison'],'NOT COMPARABLE')
            self.assertEqual(cfg['layouts'][0]['implemented'],n<=49)
            for a,b in zip(cells[::2],cells[1::2]):
                self.assertEqual(a['schedule'],b['schedule'])
                self.assertNotEqual(a['arm'],b['arm'])

    def test_alternation(self):
        cells=list(c.programme(c.config()))
        for kind in c.WORK:
            cases=[x for x in cells[6:] if x['kind']==kind]
            self.assertEqual([x['repeat'] for x in cases],[1,1,2,2,3,3])
            order=[x['arm'] for x in cases[::2]]
            self.assertTrue(order[0]!=order[1] and order[2]==order[0])
            self.assertEqual(len({x['schedule'] for x in cases}),3)

    def test_layout_separation(self):
        cfg=c.config(25,4,4,25,1)
        self.assertEqual(cfg['layouts'][0]['signer_map'],list(range(25)))
        self.assertEqual(cfg['layouts'][0]['stack_map'],[i%4 for i in range(25)])
        self.assertEqual(cfg['layouts'][1]['signer_map'],[0]*25)
        self.assertFalse(any(x['implemented'] for x in cfg['layouts']))
        self.assertEqual(cfg['comparison'],'NOT COMPARABLE')

    def test_limits(self):
        self.assertEqual(c.config()['limits']['memory'],96*2**30)
        self.assertEqual(c.config(ram=101)['limits']['memory'],101*2**30)
        for arg in ({'n':True},{'eth':0},{'native':26},{'ram':-1},{'native_signers':0}):
            with self.assertRaises(ValueError):
                c.config(**arg)

    def test_no_silent_change(self):
        for key in ['policy','builds','limits']:
            cfg=deepcopy(c.config())
            cfg[key]['extra']=True
            self.assertRaises(ValueError,c.validate,cfg)
        cfg=c.config()
        cfg['layouts'][0]['signer_map'][-1]=0
        self.assertRaises(ValueError,c.validate,cfg)
        self.assertRaises(ValueError,c.loads,'{"a":1,"a":2}')
        self.assertRaises(ValueError,c.loads,'{"t":NaN}')

    def test_roster_substitution(self):
        cfg=c.config()
        cell=next(c.programme(cfg))
        m=native.names(25)
        for roster in (m[:-1], m[:-1]+m[:1], []):
            self.assertRaises(ValueError,c.binding,cfg,cell,roster,{'id':'x'},list(range(1,26)))
        self.assertRaises(ValueError,c.binding,cfg,cell,m,{'id':'x'},[3]*25)
        self.assertIsNone(c.binding(cfg,cell,m,{'id':'x'},list(range(1,26)))['active_observed'])

    def test_serial(self):
        plan=dict(cells=list(c.programme(c.config())),config=c.config())
        records=[dict(start=2*i+1,end=2*i+2,cell=cell,plan=c.pin(plan),chain=str(i),host='a',
                      qualification='verified',active=25) for i,cell in enumerate(plan['cells'])]
        self.assertTrue(runner.campaign(plan,records)['complete'])
        self.assertFalse(runner.campaign(plan,records[:-1])['complete'])
        for key,val in [('host','b'),('active',24),('chain','0'),('cell',records[0]['cell']),
                        ('start',2),('qualification','pending')]:
            changed=deepcopy(records)
            changed[1][key]=val
            self.assertRaises(ValueError,c.ensure_serial,changed,plan)

    def test_ladder_gate(self):
        prior=dict(n=25,verified_arms=24,verified_repeats=3,replay_verified=True,complete=True)
        c.advance(prior,37)
        self.assertRaises(ValueError,c.advance,prior,64)
        self.assertRaises(ValueError,c.advance,dict(prior,verified_arms=23),37)
        self.assertRaises(ValueError,c.advance,dict(prior,n=512,headroom_ok=False),1024)

    def test_refunds_do_not_count(self):
        planned=c.offers('refund',1)
        row=dict(planned[0],sent_ns=1,final_ns=21,heights=[1,2],txs=['one','two'])
        m=c.ladder.metrics(planned,[row],256,123)
        self.assertEqual((m['controls'],m['on_time'],m['cpu_s_per_on_time']),(1,0,None))

    def test_incomplete(self):
        planned=c.offers('payment',1)
        m=c.ladder.metrics(planned,[],256,1)
        self.assertEqual((m['backlog_cutoff'],m['backlog_drain']),(32,32))
        self.assertEqual(len(c.offers('job',2)),8)

    def test_refuse_debian(self):
        from unittest.mock import patch
        with patch.object(runner.platform,'freedesktop_os_release',return_value={'ID':'debian'}):
            self.assertRaisesRegex(ValueError,'Ubuntu',runner.scope,Path('/'),c.config()['limits'])


class Ethereum(unittest.TestCase):
    def test_ethereum_generation(self):
        for n in c.RUNGS:
            with TemporaryDirectory() as tmp:
                path,gate,pins=l1.stage(Path(tmp),n)
                self.assertIn('COUNT = '+str(n)+'\n',path.read_text())
                self.assertIn("'--gcmode','archive'",path.read_text())
                self.assertIn("'--archive','--prune-payloads','false'",path.read_text())
                self.assertIn('len(active) == '+str(n)+' ',Path(gate.__file__).read_text())
                self.assertEqual(c.sha(path),pins['eth_net.py'])

    def test_deposit_roster(self):
        sample=fixture(25)
        ident=sample['pre']['identity']
        ident['pins']['binaries']=c.ETH_PINS
        self.assertEqual(len(l1.roster(sample['roster'],ident,25)),25)
        sample['roster'][0]['validator']['pubkey']='0x'+'ab'*48
        self.assertRaises(ValueError,l1.roster,sample['roster'],ident,25)

    def test_incomplete_duties(self):
        sample=fixture(25)
        sample['committees'][-1]['validators']=[]
        self.assertRaises(ValueError,audit,sample)
        sample=fixture(25)
        for b in sample['blocks']:
            b['attestations']=[]
        self.assertIsNone(audit(sample)['duties']['attest']['performed'])

    def test_ffg_unique_votes(self):
        votes={(2,3):set(range(17)),(3,4):set(range(18))}
        self.assertEqual(beacon.quorum_path(votes,25,2,3),17)
        for x in [set(range(16)),set(range(15))|{26,27},set()]:
            self.assertRaises(ValueError,beacon.quorum_path,{**votes,(2,3):x},25,2,3)
        self.assertRaises(ValueError,beacon.quorum_path,{(2,3):set(range(25))},25,2,3)

    def test_mainnet_reference_shuffle(self):
        # ethereum/consensus-spec-tests, mapping.yaml Git blob fcc9fe5a2fd228a69188bf6bbc1a648f8f45c206
        seed=bytes.fromhex('23bcd11624a07465b1c2fc1a0fe52996daae4bf87b0fb6bed45926096c644843')
        result=bytes(beacon.shuffle(i,100,seed) for i in range(100))
        self.assertEqual(beacon.h(result).hex(),'8a99cf392ff72dabcdcfb4a14025ee3296792418baa6f4528409236bed98335a')

    def test_merkle(self):
        h=beacon.h
        z=bytes(32)
        x=b'x'*32
        self.assertEqual(beacon.merkle([],4),h(h(z+z)*2))
        self.assertEqual(beacon.merkle([x],4),h(h(x+z)+h(z+z)))
        self.assertEqual(beacon.byte_list('0x',32),h(z+z))
        self.assertRaises(ValueError,beacon.merkle,[x,x],1)
        self.assertRaises(ValueError,beacon.byte_list,'0x11',0)

    def test_duty_schedule(self):
        for n in (7,25,37,64,100,256,512):
            rows=beacon.committee(n,3,bytes(32))
            self.assertEqual(sorted(i for row in rows.values() for i in row),list(range(n)))
            self.assertEqual(set(rows),set(range(96,128)))
            self.assertNotEqual(rows,beacon.committee(n,3,b'x'*32))

    def test_ssz_roster_binding(self):
        keys=['0x'+i.to_bytes(48,'big').hex() for i in range(1,26)]
        root=beacon.genesis_roster(keys)
        self.assertNotEqual(root,beacon.genesis_roster(keys[::-1]))
        self.assertNotEqual(root,beacon.genesis_roster(keys[:-1]))

    def test_domain_binding(self):
        root='0x'+'ab'*32
        self.assertNotEqual(beacon.signed(bytes(32),1,root),beacon.signed(bytes(32),7,root))
        self.assertNotEqual(beacon.signed(bytes(32),1,root),beacon.signed(bytes(32),1,'0x'+'cd'*32))


class Records(unittest.TestCase):
    def test_external_hash_and_substitution(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            for f in runner.FILES['ethereum']|runner.COMMON:
                c.write(p/f,{})
            table=runner.inventory(p,'ethereum')
            c.write(p/'index.json',table)
            self.assertEqual(table,runner.inventory(p,'ethereum',True))
            self.assertRaisesRegex(ValueError,'external',runner.replay,p,'0'*64)
            (p/'intent.json').write_text('{"n":25}')
            self.assertRaisesRegex(ValueError,'intent',runner.replay,p,c.sha(p/'index.json'))
            (p/'operator.key').touch()
            self.assertRaises(ValueError,runner.inventory,p,'ethereum',True)
            (p/'operator.key').unlink()
            (p/'rows.json').unlink()
            (p/'rows.json').symlink_to(p/'beacon.jsonl')
            self.assertRaises(ValueError,runner.inventory,p,'ethereum',True)

    def test_accounting(self):
        cfg=c.config()
        limits=cfg['limits']
        cell=next(c.programme(cfg))
        def sample(s):
            return dict(ns=s*c.NS,cpu_us=s*7000,writes=s*99,tx=s*4,io_pressure_us=s,
                        memory_current=10,memory_peak=20,free=100*2**30,io_devices=1,throttled_us=0,oom_kill=0)
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            c.write(p/'binding.json',dict(members=25))
            for name,s in zip(runner.STAGES,[0,5,69,133,168,199]):
                runner.append(p/'phases.jsonl',dict(sample(s),phase=name))
            for s in range(1,199):
                runner.append(p/'meter.jsonl',dict(sample(s),binding=c.sha(p/'binding.json')))
            deltas,peak,_,_=runner.accounting(p,cell,limits)
            self.assertEqual(peak,20)
            self.assertEqual(deltas['service']['cpu_us'],64*7000)
            self.assertEqual(deltas['drain']['writes'],35*99)
            (p/'binding.json').write_text('{}')
            self.assertRaises(ValueError,runner.accounting,p,cell,limits)

    def test_scope_construction(self):
        from unittest.mock import patch
        with TemporaryDirectory() as tmp,patch.dict('os.environ',{'CRYPTOGENESIS_BUNDLED_LIBCRYPTO':'/lib/provider'}):
            root=Path(tmp)
            path=root/'spec.json'
            spec={'config':c.config()}
            c.write(path,spec)
            cmd=runner.transient(root,path,spec,root/'wheel',root/'bins',list(range(16)),None)
            self.assertIn('--property=PrivateNetwork=yes',cmd)
            self.assertIn('--property=IOAccounting=yes',cmd)
            self.assertIn('--property=MemorySwapMax=0',cmd)
            self.assertIn('--property=MemoryMax='+str(96*2**30),cmd)
            self.assertIn('--no-ask-password',cmd)
            self.assertNotIn('sudo',cmd)
            self.assertRaises(ValueError,runner.transient,root,path,spec,root/'wheel',root/'bins',[0]*16,None)

    def test_guards(self):
        row=dict(ns=10,cpu_us=1,tx=2,writes=3,io_pressure_us=4,free=100*2**30,
                 oom_kill=0,memory_peak=100,throttled_us=0)
        for k,v in [('cpu_us',0),('tx',0),('free',1),('oom_kill',1),('memory_peak',96*2**30),
                    ('throttled_us',1)]:
            self.assertRaises(ValueError,runner.guard,row,{**row,k:v},c.config()['limits'])


if __name__=='__main__':
    unittest.main()
