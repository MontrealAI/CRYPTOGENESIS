"""No host is reserved or measured here. All verdict inputs are synthetic."""
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/scale_test"))
import paired192_report as report
from paired192_report import host, audit, b, S, s
from paired192_inputs import NAMES, REPEATS, ORDER, roster, paired, sizing, schedule, ROOT


def make_rows():
    return [dict(seed=seed, layout=layout, cell=cell, per_paid=t/100, steady_ns=t*S,
                 charged_ns=t*S, charged_per_paid=t/100, ontime=100, lag_ns=0, setup=100,
                 idle=0, idle_wall=30, rate=1, pass_window=True, count_over_750=0,
                 flags=[], block100=750, block99=500, cross99=2000, queue=[1,0,0,1])
            for seed in REPEATS for layout,t in zip(report.LABELS,(95,100,110)) for cell in range(7)]


class PairedControls(TestCase):
    def test_names_and_operators_are_identical_but_not_keys(self):
        before = b.Screen(2,96,160).roles(0)
        with paired(2):
            self.assertEqual(len(set(v for k,v in roster())),192)
            for n, m in s.CASES:
                profile = b.Screen(n,m,160)
                self.assertEqual(sum((profile.roles(z) for z in range(n)),()), NAMES)
                for slot in (-1,n):
                    with self.assertRaises(ValueError):
                        profile.roles(slot)
        self.assertEqual(b.Screen(2,96,160).roles(0),before)

    def test_geometry_and_committed_inputs(self):
        d = schedule()
        self.assertEqual(len(d["histories"]),9)
        self.assertEqual(sum(len(h["cells"]) for h in d["histories"]),63)
        self.assertEqual(d["measured_ns"],15195324675348)
        self.assertEqual(b.pin(d),host.PIN)
        self.assertEqual((ROOT/"paired/inputs/schedule.json").read_bytes(),b.encode(d))
        self.assertEqual((ROOT/"paired/inputs/sizing.json").read_bytes(),b.encode(sizing()))

    def test_one_cpu_fresh_pairs_and_latin_order(self):
        with paired(5):
            self.assertEqual([a for r,a in ORDER],[0,1,2,1,2,0,2,0,1])
            for rep, arm in ORDER:
                d = s.declaration(rep,arm)
                self.assertEqual((d["seed"],d["core"]),("sustained192-same-"+REPEATS[rep],5))
                self.assertEqual(d["profile"]["epochs"],160)
                self.assertEqual(sum(len(s.trace(s.CASES[arm][0],rep,i)[0]) for i in range(7)),2400)

    def test_fails_closed_on_shared_paid_or_short_allocation(self):
        record = dict(cpu=2,monitor=4,offline_TEST_only=True,dedicated=True,quiet_siblings=True,
                      incremental_CAD=0,schedule=host.PIN,start=0,end=28800)
        host.validate(record,1)
        for change in (dict(cpu=4),dict(quiet_siblings=False),dict(dedicated=False),dict(schedule="GHI"),
                       dict(incremental_CAD=1),dict(incremental_CAD=False),dict(end=21600),
                       dict(offline_TEST_only=False),dict(start=100)):
            with self.assertRaises(ValueError):
                host.validate({**record,**change},1)

    def test_reservation_pin_checked_before_launch(self):
        with TemporaryDirectory() as tmp, patch.object(host.subprocess,"Popen") as spawn:
            path = Path(tmp)/"private"
            path.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                host.launch(SimpleNamespace(reservation=path,pin=""))
            spawn.assert_not_called()

    def test_cpu_throttle_or_missing_sample_preserves_hold(self):
        self.assertEqual(host.cpu_set("0,2-3,7"),[0,2,3,7])
        profile = dict(cpu=2,siblings=[2,3])
        first = dict(t=1,load=[1,2,3],busy_ticks=[[1]*8]*2,temperature_mC=40000,
                     nr_throttled=0,throttled_us=0,core_throttles=2)
        last = dict(first,t=S+1,busy_ticks=[[2]*8]*2)
        side = dict(start=100,end=S)
        self.assertEqual(report.telemetry([first,last],profile,side)["samples"],2)
        for diff in (dict(nr_throttled=1),dict(throttled_us=99),dict(core_throttles=3),
                     dict(t=4*S),dict(t=10)):
            with self.assertRaises(ValueError):
                report.telemetry([first,{**last,**diff}],profile,side)

    def test_guard_retains_single_spike_and_does_not_bridge_failed_step(self):
        rows = make_rows()
        for delay in (939.32,950.561748,759.464091):
            rows[2].update(block100=delay,count_over_750=1)
            choices, pairs, models = report.decisions(rows)
            heavy = [r for r in choices if r["share"]==75]
            self.assertEqual(heavy[0]["guarded_passes"]["2x96"],2)
            self.assertEqual(heavy[2]["guarded_passes"]["2x96"],3)
            self.assertTrue(all("2x96" not in r["contiguous"] for r in heavy))
            self.assertFalse(any("2x96" in (r["left"],r["right"]) and r["share"]==75 for r in pairs))

    def test_guard_withholds_one_bad_repeat(self):
        row = make_rows()[0]
        self.assertTrue(report.guarded(row))
        for diff in (dict(block100=750.000001),dict(flags=["CPU"]),dict(cross99=2000.000001),
                     dict(queue=[0,1,1,2]),dict(count_over_750=1),dict(pass_window=False)):
            self.assertFalse(report.guarded({**row,**diff}))

    def test_materiality_both_clocks_and_no_worse_deliveries(self):
        rows = make_rows()
        a,other = rows[0],rows[7]
        self.assertTrue(report.advantage(a,other))
        for d in (dict(steady_ns=a["steady_ns"]+1),dict(charged_ns=a["charged_ns"]+1),
                  dict(ontime=99)):
            self.assertFalse(report.advantage({**a,**d},other))
        self.assertFalse(report.advantage(a,{**other,"lag_ns":1}))

    def test_reversal_and_missing_cells(self):
        rows = make_rows()
        self.assertTrue(all(r["efficiency"]=="2x96" for r in report.decisions(rows)[0]))
        rows[21].update(steady_ns=110*S,charged_ns=110*S)
        self.assertEqual(report.decisions(rows)[0][2]["efficiency"],"inconclusive")
        for bad in (rows[:-1],rows+[rows[0]],rows[:-1]+[rows[0]]):
            with self.assertRaises(ValueError):
                report.decisions(bad)

    def test_crossover_projects_equal_volume_and_handles_dominance(self):
        a = dict(setup=100,rate=1,charged_per_paid=.4)
        bcase = dict(setup=200,rate=2,charged_per_paid=.3)
        result = report.amortization(a,bcase)
        self.assertAlmostEqual(result["crossover_payments"],1000)
        self.assertAlmostEqual(result["crossover_active_hours"],1000/3600)
        self.assertAlmostEqual(result["delta_s_1h"],260)
        self.assertIsNone(report.amortization(a,{**bcase,"charged_per_paid":.5})["crossover_payments"])
        self.assertIsNone(report.amortization(a,{**bcase,"charged_per_paid":.4})["crossover_payments"])

    def test_mock_controller_is_serial_and_does_not_resume(self):
        # No operating system counters, affinity changes or TEST processes in this fixture.
        from contextlib import redirect_stdout
        from io import StringIO
        events = []
        class Stub:
            def __init__(self, cmd, **kwargs):
                self.returncode = None
                self.folder = Path(cmd[5])
                events.append(("start",self.folder.name))
            def poll(self):
                return self.returncode
            def wait(self, timeout=None):
                events.append(("finish",self.folder.name))
                (self.folder/"receipt.json").write_bytes(b"fixture")
                (self.folder.parent/(self.folder.name+".json")).write_bytes(b"fixture")
                self.returncode = 0
        with TemporaryDirectory() as temp:
            disk = Path(temp)
            machine = dict(cpu=2,siblings=[2,3])
            now = int(host.time.time())
            proof = dict(cpu=2,monitor=0,offline_TEST_only=True,dedicated=True,quiet_siblings=True,
                         incremental_CAD=0,schedule=host.PIN,start=now-1,end=now+28800,binding=b.pin(machine))
            res = disk/"fixture"
            s.write(res,proof)
            args = SimpleNamespace(disk=disk,out=disk/"out",sensor=disk/"sensor",wheel="unused",
                                   reservation=res,pin=b.pin(proof))
            with (patch.object(host.os,"sched_setaffinity"),patch.object(host.os,"sched_getaffinity",return_value={0,2}),
                  patch.dict(host.os.environ,MALLOC_ARENA_MAX="2",CRYPTOGENESIS_BUNDLED_LIBCRYPTO="fixture"),
                  patch.object(host.shutil,"disk_usage",return_value=SimpleNamespace(free=8<<30)),
                  patch.object(host,"binding",return_value=(machine,disk)),patch.object(host,"sample",return_value={}),
                  patch.object(host.subprocess,"Popen",Stub),patch.object(b,"verify_install"),redirect_stdout(StringIO())):
                host.launch(args)
                with self.assertRaises(FileExistsError):
                    host.launch(args)
            self.assertEqual(events,[(event,f"{REPEATS[r]}-{a+2}") for r,a in ORDER
                                     for event in ("start","finish")])
            manifest = audit.read((args.out/"manifest.json").read_bytes())
            self.assertEqual(len(manifest["runs"]),9)
            with self.assertRaises(ValueError):
                report.replay(args.out,"incorrect")
            manifest["runs"][0]["host"]["cpu"] = 100
            (args.out/"manifest.json").write_bytes(b.encode(manifest))
            with self.assertRaises(ValueError):
                report.replay(args.out,b.pin(manifest))
