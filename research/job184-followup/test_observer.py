"""Pure controls. No reservations, cryptographic material, runtime or duties."""
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import threading
import unittest
from unittest.mock import patch
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import observer as ob
import paired


class Test(unittest.TestCase):
    def test_order(self):
        arms = [ob.selection(i) for i in range(1,37)]
        self.assertEqual(Counter(x['build'] for x in arms),{'A':12,'B':12,'D':12})
        for p in paired.LONG:
            cases = [a for a in arms if a['profile']==p and a['build']=='B']
            self.assertEqual({(c['slot_to_lane'][0],c['slot_to_cpu'][0]) for c in cases},
                             {(0,7),(0,8),(1,7),(1,8)})
            for axis in ('slot_to_lane','slot_to_cpu'):
                self.assertEqual(len(set((c[axis][0],c['order'].index('B')<c['order'].index('D'))
                                         for c in cases)),4)
        for bad in (0,37,True):
            self.assertRaises(ValueError,ob.selection,bad)

    def test_incomplete(self):
        with TemporaryDirectory() as d:
            f = Path(d)/'cpu.stat'
            f.write_text('usage_usec 1\n')
            self.assertRaises(ValueError,ob.capture,[Path(d)])
            f.write_text('usage_usec 2\nnr_throttled 1\nthrottled_usec 20\n')
            (Path(d)/'cpu.max').write_text('max 100000\n')
            a = ob.capture([Path(d)])
            f.write_text('usage_usec 3\nnr_throttled 2\nthrottled_usec 120\n')
            b = ob.capture([Path(d)])
            self.assertEqual(ob.diff(a,b)[0]['throttled_usec'],100)
            self.assertRaises(ValueError,ob.diff,b,a)
            (Path(d)/'cpu.max').write_text('30000 100000\n')
            self.assertRaises(ValueError,ob.diff,b,ob.capture([Path(d)]))

    def test_no_counter_reset(self):
        self.assertRaises(ValueError,ob.diff,dict(at_ns=10,levels=[]),dict(at_ns=20,levels=[]))

    def test_driver(self):
        # Reuse each original plan and script pin. Emulate only the thread handoff
        # with local counters and affinities. No installed TEST operation executes.
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            g = base/'leaf'
            g.mkdir()
            (g/'cpu.max').write_text('max 100000\n')
            (g/'cpu.stat').write_text('usage_usec 2\nnr_throttled 1\nthrottled_usec 10\n')
            local = threading.local()
            def affinity(tid):
                return getattr(local,'mask',{7,8})
            def test_lane(offers,*args):
                return offers[0]['src']
            for i in range(1,37):
                case = ob.selection(i)
                profile,key = case['profile'],case['build']
                mode = 'A' if key=='A' else 'B'
                dest = base/str(i)
                raw = dest/'raw'/(profile+'-'+mode)
                raw.mkdir(parents=True)
                with ZipFile(paired.ROOT/(profile+'-'+key+'.zip')) as z:
                    plan = z.read('raw/'+raw.name+'/plan.json')
                (raw/'plan.json').write_bytes(plan)
                arm = SimpleNamespace(CPUS=[7,8],__file__='driver',lane=test_lane,
                                      ThreadPoolExecutor=ob.ThreadPoolExecutor)
                clocks = SimpleNamespace(arm=arm,__file__='tracer')
                peers = [SimpleNamespace(cores=arm.CPUS) for _ in range(2)]
                def fake_digest(value):
                    return SimpleNamespace(hexdigest=lambda: {b'driver':ob.SOURCE,b'tracer':ob.CLOCK,
                        b'wheel':case['wheel']}.get(value,paired.digest(value)))
                original_read = Path.read_bytes
                def read(f):
                    return str(f).encode() if str(f) in ('driver','tracer','wheel') else original_read(f)
                args = ['driver',profile,mode,str(dest),'wheel',case['wheel']]
                with patch.object(ob.os,'sched_getaffinity',affinity), patch.object(
                        ob,'hierarchy',return_value=[g]), patch.object(Path,'read_bytes',read), patch.object(
                        ob,'sha256',fake_digest), ob.observe(clocks,i,args,dest/'trace.json'):
                    with arm.ThreadPoolExecutor(max_workers=2) as pool:
                        for wave in range(case['seconds']//6):
                            def drive(slot):
                                local.mask={arm.CPUS[slot]}
                                try:
                                    return arm.lane([dict(src=slot)],peers,None,None,0,wave,profile)
                                finally:
                                    local.mask={7,8}
                            self.assertEqual(pool.map(drive,[0,1]),[0,1])
                self.assertEqual(arm.CPUS,[7,8])
                self.assertIs(arm.lane,test_lane)
                meta=json.loads((dest/'trace.json').read_bytes())
                self.assertTrue(meta['observation_complete'])
                self.assertFalse(meta['qualification'])

    def test_interruption(self):
        arm=SimpleNamespace(CPUS=[7,8])
        with patch.object(ob.os,'sched_getaffinity',return_value={7,8}):
            with self.assertRaises(ValueError):
                with ob.Workers(arm,ob.selection(10),lambda:None,[]) as pool:
                    pool.map(None,[1,0])
        self.assertEqual(arm.CPUS,[7,8])


if __name__=='__main__':
    unittest.main()
