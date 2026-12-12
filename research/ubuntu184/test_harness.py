import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import types

import host
import ladder
import pilot

NS = ladder.NS
HERE = Path(__file__).resolve().parent


def completed(row, i, latency):
    n = dict(paid=5, refund=2).get(row['kind'], 1)
    return dict(row, sent_ns=row['due_ns']+1, final_ns=row['due_ns']+latency,
                txs=[f'{i}-{j}' for j in range(n)], heights=list(range(1, n+1)))


class Harness(unittest.TestCase):
    def test_u1_plan(self):
        path = pilot.W1/'ubuntu_ladder/ladder.py'
        self.assertEqual(host.sha(path),'522f1ee6ee830fc4fa9f348502b3e90b9d37c9940517375f549e0f1093ff15ac')
        spec = importlib.util.spec_from_file_location('u1',path)
        upstream = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(upstream)
        matrix = ladder.manifest()
        self.assertEqual(matrix, json.loads((HERE/'matrix.json').read_bytes()))
        for old, new in zip(upstream.matrix(),matrix['cells'],strict=True):
            self.assertEqual((old['identities'],old['logical_stacks'],old['mode'],old['status']),
                             (new['n'],new['stacks'],new['mode'],new['status']))
            self.assertEqual([[s.lower() for s in row] for row in old['run_order']], new['order'])
        self.assertEqual(len(matrix['cells']),25)
        self.assertEqual(len(matrix['traces']),36)
        self.assertIn('./plan.py', pilot.source_pins()['w1'])

    def test_jobs_and_load(self):
        for k in ('job','payment'):
            a = ladder.schedule(k,1)
            b = ladder.schedule(k,1,1)
            self.assertEqual(len(b),2*len(a))
            self.assertEqual([r['due_ns'] for r in a],[r['due_ns'] for r in b[::2]])
            self.assertEqual(len(set(r['id'] for r in b)),len(b))
            self.assertNotEqual(ladder.pin(a),ladder.pin(ladder.schedule(k,2)))
            self.assertTrue(all(x['due_ns'] < y['due_ns'] for x,y in zip(b,b[1:])))
        self.assertEqual(ladder.schedule('idle',1),[])

    def test_cutoff_boundary_drain_late_and_missing(self):
        rows = ladder.schedule('payment', 1, pilot=True)
        done = [completed(r,i,dt) for i,(r,dt) in enumerate(zip(rows,[64*NS,240*NS,240*NS+1]))]
        m = ladder.metrics(rows,done,64,1_000_000)
        self.assertEqual((m['on_time'],m['timely_in_window'],m['timely_in_drain'],m['late']),(2,1,1,1))
        self.assertEqual((m['backlog_cutoff'],m['backlog_drain']),(33,31))
        self.assertEqual(m['on_time_per_s'],1/64)
        self.assertEqual(m['cohort_timely_per_offer_s'],2/64)
        self.assertEqual(m['cpu_s_per_on_time'],.5)
        self.assertEqual(m['latency_p99_s'],240.000000001)
        self.assertFalse(m['scoring'])

    def test_duplicate_substitution_and_invalid_clock(self):
        rows = ladder.schedule('payment',1,pilot=True)
        a,b = [completed(row,i,NS) for i,row in enumerate(rows[:2])]
        for bad in (a,dict(b,txs=a['txs']),dict(b,amount=50),dict(b,sent_ns=0),
                    dict(b,final_ns=365*NS),dict(b,heights=[False]),dict(b,id='alien')):
            with self.assertRaises(ValueError):
                ladder.metrics(rows,[a,bad],64,1)

    def test_control_and_missing_payout(self):
        for k in ('job','refund'):
            rows = ladder.schedule(k,1,pilot=True)
            r = completed(rows[0],0,270*NS)
            m = ladder.metrics(rows,[r],64,500)
            self.assertEqual(m['on_time'],int(k=='job'))
            self.assertEqual(m['controls'],int(k=='refund'))
            self.assertEqual(m['timely_in_window'],0)
            self.assertEqual(m['on_time_per_s'],0 if k == 'job' else None)
            with self.assertRaises(ValueError):
                ladder.metrics(rows,[dict(r,txs=r['txs'][:-1])],64,500)

    def test_outages_only_assume_equal_full_voting_roster(self):
        for n in ladder.RUNGS:
            p = ladder.outages(n)
            self.assertLess(n-p['below_both'],min(p['native_threshold'],p['eth_threshold']))
            self.assertGreaterEqual(n-p['degraded'],max(p['native_threshold'],p['eth_threshold']))
        self.assertEqual([ladder.outages(n)['below_both'] for n in ladder.RUNGS],[3,9,13,22,34])

    def test_disk_stop_and_counters(self):
        a = dict(ns=3,cpu_us=100,tx=20,writes=10,free=50*host.GIB,oom_kill=0,memory_peak=2000)
        b = dict(a,ns=4)
        host.limits(a,b)
        for delta in (dict(writes=0),dict(cpu_us=99),dict(free=12*host.GIB),dict(free=18*host.GIB),
                      dict(memory_peak=8*host.GIB),dict(oom_kill=1),dict(tx=128*host.GIB+20)):
            with self.assertRaises(ValueError):
                host.limits(a,dict(b,**delta))

    def test_preflight_never_runs_on_other_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch('host.platform.freedesktop_os_release',return_value={'ID':'debian'}), \
                    patch('host.volume',return_value=50*host.GIB-1), patch('pilot.collect') as launch:
                x=host.screen(root)
                self.assertTrue({'ubuntu','initial_free'} <= set(x['holds']))
                with self.assertRaisesRegex(ValueError,'HOLD'):
                    pilot.pilot(types.SimpleNamespace(directory=root))
                self.assertFalse(list(root.iterdir()))
                launch.assert_not_called()

    def test_namespace_tx(self):
        content='header\nheader\n lo: 1 2 3 4 5 6 7 8 900 10 11 12 13 14 15 16\n'
        with patch.object(Path,'read_text',return_value=content):
            self.assertEqual(host.network_counters(),{'lo':900})
        with patch.object(Path,'read_text',return_value=content+content.splitlines()[2].replace('lo','eth0')):
            with self.assertRaises(ValueError):
                host.network_counters()

    def test_raw_accounting(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            rows=ladder.schedule('job',1,pilot=True)
            times=[0,10,74,138,145,155]
            points=[dict(phase=p,ns=t*NS,cpu_us=t*10**6,tx=t*100,writes=t,free=51*host.GIB-t,
                         memory_peak=2000,oom_kill=0,io_devices=1) for p,t in zip(pilot.PHASES,times)]
            pilot.write(root/'startup.json',{k:v for k,v in points[0].items() if k!='phase'})
            pilot.write(root/'stopped.json',{k:v for k,v in points[-1].items() if k!='phase'})
            pilot.write(root/'observed.json',[completed(rows[0],0,71*NS)])
            phase=root/'phases.jsonl'
            phase.write_bytes(b''.join(ladder.encode(p)+b'\n' for p in points[1:-1]))
            m=pilot.summary(root,'job')
            self.assertEqual(m['observations']['cpu_s_per_on_time'],71)
            self.assertEqual(m['phases']['drain']['tx'],700)
            phase.write_bytes(b'')
            with self.assertRaises(ValueError):
                pilot.summary(root,'job')


if __name__ == '__main__':
    unittest.main()
