"""#184 C1 input and measurement checks. No external observation or dispatch."""
from copy import deepcopy
from unittest import TestCase

from scripts.scale_test import linked_192 as c1


class Linked192(TestCase):
    def test_reproduce_all_registered_trials_and_rotate_order(self):
        schedules = c1.schedules()
        self.assertEqual(len(schedules), 36)
        for name, row in schedules.items():
            n, work, level, repeat = name.split("/")
            self.assertEqual(row["measured_sha256"], c1.PINS[name])
            self.assertNotEqual(row["measured_sha256"], row["warmup_sha256"])
            self.assertEqual(c1.ORDERS[int(repeat)-1][row["position"]-1], int(n))
            self.assertEqual(row["span_ns"], (2400 if work == "pay" else 24000)*10**9//(2 if row["conditional"] else 1))
            self.assertEqual(row["conditional"], level == "double")

    def test_work_shared_across_shapes_and_routes(self):
        warm, base = c1.offers(2, "job", "base", 1)
        self.assertEqual((len(warm), len(base)), (120, 2400))
        self.assertEqual(len({e["id"] for e in warm + base}), 2520)
        for n in (3, 4):
            _, compare = c1.offers(n, "job", "base", 1)
            for a, b in zip(base, compare, strict=True):
                self.assertEqual([a[k] for k in ("id", "route", "amount", "due_ns")],
                                 [b[k] for k in ("id", "route", "amount", "due_ns")])
                self.assertEqual(b["dst"], (b["src"] + (b["route"] == "cross")) % n)
        for row in base[:2]:
            result = c1.delivery(row)
            self.assertGreaterEqual(c1.plan.deliver(result), 0)
            with self.assertRaises(ValueError):
                c1.plan.deliver(dict(result, verdict="different"))
        cross = next(e for e in base if e["route"] == "cross")
        with self.assertRaisesRegex(ValueError, "destination"):
            c1.commission(cross, expires=100)

    def test_size_single_repeat_without_increasing_supply(self):
        for n in (2, 3, 4):
            r = c1.storage_check(n)
            self.assertEqual(r["restored_open_rows"], 2520//n + 2)
            self.assertEqual(r["certified_outcomes"], 0)
            self.assertEqual(sum(r["balances"].values())*n, 120000)
            self.assertEqual(r["balances"]["inspector"], r["reserved_slots"]*3)
            self.assertGreater(r["jobs_per_pool"], r["legacy_slots"])
            self.assertEqual(r["legacy_review_budget"], 10)

    def test_only_unbound_test_fixtures(self):
        raw = dict(native_asset=dict(symbol="TEST", decimals=0), native_fees=dict(transfer=60),
                   native_compute=dict(profile=c1.native.PROFILE, base_fee=3, fuel_price=1),
                   accounts={k: dict(balance=v) for k,v in dict(alice=59940, bob=0, inspector=30, arbiter=30).items()})
        before = deepcopy(raw)
        new = c1.configure(raw, 2)
        self.assertEqual(raw, before)
        self.assertEqual(new["native_compute"]["profile"], c1.native.BATCH_PROFILE)
        self.assertEqual(new[c1.linked.FIELD], c1.linked.PROFILE)
        for other in (dict(raw, financial_authority="unused"), dict(raw, test_federation={}),
                      dict(raw, native_asset=dict(symbol="SOV", decimals=9)), new):
            with self.assertRaises(ValueError):
                c1.configure(other, 2)

    def test_breakdown_counts_drains_at_zero_credit(self):
        layout = c1.diagnose(2)
        self.assertEqual(layout["on_time"], 31)
        self.assertEqual(layout["cross_jobs"], 0)
        rows = layout["windows"]
        self.assertEqual([r["cpu_excess_ns"] for r in rows[3:]], [351671101, 79548598, 705316788])
        self.assertEqual(rows[-1]["last_cross"]["queue_ns"], 1216037781)
        for row in rows:
            self.assertEqual(row["cpu_ns"], row["residual_cpu_ns"]+sum(row["event_cpu_ns"].values()))
            self.assertEqual(6, len(row["drain"])+sum(row["on_time"].values()))
            self.assertEqual(row["pending_after_drain"], 0)

    def test_missing_admission_cannot_rank_or_double(self):
        report = c1.report()
        self.assertFalse(report["dispatch"])
        self.assertEqual(report["decision"], "HOLD")
        self.assertIsNone(report["ranking"])
        self.assertFalse(report["cases"][3]["pools_in_schedule_ladder"])
        for stage in report["independent"]["stages"].values():
            self.assertEqual(stage["eligible_costs"], [])
            self.assertIsNone(stage["lowest_cost_pools"])
        with self.assertRaisesRegex(ValueError, "externally accepted"):
            c1.scorecard.eligible({"active":192}, set())
