"""Negative controls for offline measurements. No enrollment or live dispatch."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "scripts/scale_test"
sys.path.insert(0, str(TOOLS))
import pool_bench as bench
import pool_report as report
import pool_screen as screen


class ScreenTest(TestCase):
    def test_grid_and_controls(self):
        self.assertEqual(len(screen.GRID), 25)
        for n in (1,2,4,8):
            for m in (32,49,64,80,100):
                self.assertIn((n,m), screen.GRID)
        self.assertEqual([n*m for n,m in bench.GROUPS[:3]], [196,192,200])
        self.assertEqual([n*m for n,m in report.REPEATS[1:]], [192]*3)
        self.assertEqual(len({report.folder(c) for c in report.CASES}), 22)

    def test_one_pool_has_no_cross_work(self):
        self.assertTrue(all(j == ["local",0] for w in bench.workload(1,bench.SEEDS[0]) for j in w["jobs"]))

    def test_arrivals_matched_across_grouping_and_count(self):
        for seed in bench.SEEDS:
            def pattern(n):
                return [(w["period_ns"],[j[0] for j in w["jobs"]]) for w in bench.workload(n,seed)]
            for n in (3,4,8):
                self.assertEqual(pattern(n),pattern(2))
            self.assertEqual([x.count("cross") for _,x in pattern(2)], [0,2,4,6,2,2,2])

    def test_draws_reproduce_without_credit(self):
        spec = bench.Screen(3,64,160)
        a = screen.simulate(spec,bench.SEEDS[0],0)
        self.assertEqual((a["duties"],a["covered"],a["first_full_duty_epoch"]),(1578,64,15))
        self.assertEqual(a,screen.simulate(spec,bench.SEEDS[0],0))
        self.assertNotEqual(a,screen.simulate(spec,bench.SEEDS[1],0))
        with self.assertRaises(ValueError):
            bench.schedule.Profile(3,members=64)
        with self.assertRaises(ValueError):
            bench.Screen(3,64,committee=6)

    def test_wrong_rank_is_refused(self):
        with patch.object(screen.vr.ValidatorRegistry, "prove", return_value={}):
            with self.assertRaises(ValueError):
                screen.simulate(bench.Screen(4,49,160),bench.SEEDS[0],1)

    def test_incomplete_trace_and_wrong_pin(self):
        with self.assertRaises(ValueError):
            report.build(lambda name:b"{}")
        with self.assertRaises(ValueError):
            report.read(b'{"slots":2,"slots":1}')


class ReceiptTest(TestCase):
    def setUp(self):
        self.case = (2,49,bench.SEEDS[0])
        with ZipFile(TOOLS/"receipts/joint-screen.zip") as z:
            self.plan = report.read(z.read("2x49/plan.json"))
            self.data = report.read(z.read("2x49/receipt.json"))

    def test_shared_cost_includes_drain(self):
        result = report.audit(self.plan,self.data,self.case)
        row = result[-2]
        self.assertEqual((row["closed"],row["arrivals"],row["backlog"]), (3,4,1))
        self.assertGreater(row["required_cores"],1)
        self.assertGreater(row["drain_s"],0)
        self.assertGreaterEqual(row["cpu_s"],row["local_service_cpu_s"]+row["cross_service_cpu_s"])
        self.assertAlmostEqual(row["local_per_cpu_h"]+row["cross_per_cpu_h"],3*3600/row["cpu_s"])
        self.assertIsNone(row["wan_bytes_per_settlement"])
        self.assertFalse(row["rankable"])

    def test_no_scope_or_seed_escalation_even_with_rehashed_plan(self):
        for field, value in dict(rankable=True, operator_starts=1, live_credit=1, seed=bench.SEEDS[1],
                                 scope="live", wheel="0"*64, base="0"*40, libcrypto="0"*64,
                                 harness="0"*64, cpu=[1,2]).items():
            plan = dict(self.plan, **{field:value})
            with self.subTest(field=field), self.assertRaises(ValueError):
                report.audit(plan,dict(self.data,plan_sha256=bench.pin(plan)),self.case)

    def test_wrong_draw_or_duty(self):
        for field,value in dict(voters=48,duties=217,exit="p1-s2",included=50,refused=[]).items():
            r = deepcopy(self.data)
            r["proofs"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                report.audit(self.plan,r,self.case)
        for field in ("proofs","draws"):
            r = deepcopy(self.data)
            r[field][1] = r[field][0]
            with self.assertRaises(ValueError):
                report.audit(self.plan,r,self.case)

    def test_no_phantom_settlement_or_refund(self):
        for key in ("settled","pending","refunded"):
            r = deepcopy(self.data)
            r["terminal"]["entitlements"][key] += 1
            with self.assertRaises(ValueError):
                report.audit(self.plan,r,self.case)
        for step in ("isolated","opening","terminal"):
            r = deepcopy(self.data)
            r[step]["supply"] -= 1
            with self.assertRaises(ValueError):
                report.audit(self.plan,r,self.case)

    def test_offers_resources_and_latency(self):
        for field,value in dict(begin_ns=0,end_ns=2,cpu_ns=-1,relay_bytes=0,finality_ns=[]).items():
            r = deepcopy(self.data)
            r["windows"][1]["samples"][1][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                report.audit(self.plan,r,self.case)
        for key in ("samples","cpu_ns","wall_ns"):
            r = deepcopy(self.data)
            r["windows"][0][key] = [] if key == "samples" else 1
            with self.assertRaises(ValueError):
                report.audit(self.plan,r,self.case)
        plan = deepcopy(self.plan)
        plan["workloads"][1]["period_ns"] += 1
        with self.assertRaises(ValueError):
            report.audit(plan,dict(self.data,plan_sha256=bench.pin(plan)),self.case)

    def test_recovery_and_storage(self):
        for key in ("recovery_ns","peak_rss_kib","load_growth_bytes","campaign_cpu_ns"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                report.audit(self.plan,dict(self.data,**{key:0}),self.case)
