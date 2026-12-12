from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stdout
from io import StringIO
from pathlib import Path
import sqlite3
import tempfile
import unittest

from cryptogenesis.codec import canonical, loads
from qualification import productive_cycle as cycle
from qualification.productive_cycle_discovery import compare_generators, discover, information, reconcile
from sovereign_compute import frontier_capture


class DiscoveryTests(unittest.TestCase):
    def test_material_change_and_external_observation(self):
        graph = {"deploy": ["quality", "quality", "cost"], "quality": ["deploy"], "cost": []}
        result = discover(graph, "deploy", [])
        self.assertEqual(result["cycles"], ["deploy", "quality"])
        self.assertEqual(result["questions"], ["cost"])
        self.assertTrue(discover(graph, "deploy", ["quality", "cost"])["resolved"])
        edited = discover(graph, "deploy", ["quality", "cost"], withdrawn=["quality"])
        self.assertEqual(edited["invalidated"], ["deploy", "quality"])
        self.assertFalse(edited["resolved"])

    def test_bounded_questions(self):
        graph = {"deploy": ["a", "b"], "a": [], "b": []}
        self.assertEqual(discover(graph, "deploy", [], budget=1)["unvisited"], ["a", "b"])
        with self.assertRaises(ValueError):
            discover({"a": ["x"]}, "a", [])

    def test_information_priorities_and_exact_arithmetic(self):
        split = [[1, 80, 10_000], [1, -60, 0]]
        self.assertEqual(information(split, 12), {"now": "10", "perfect": "40", "ceiling": "30",
                                                  "increment": "18", "decision": "experiment"})
        self.assertEqual(information(split, 31)["decision"], "defer")
        self.assertEqual(information([[1, 1, 5000], [2, -1, 5000]], 3)["increment"], "-3")
        self.assertEqual(information([[1, 1, 10000], [2, -1, 0]], 0)["increment"], "1/3")

    def test_regression_blocks_successor(self):
        r = cycle.requests()[0]
        first = cycle._case(r) | {"reported": r["expected"]}
        paired = compare_generators(first, cycle._case(r))
        self.assertTrue(paired["invariant_regression"])
        self.assertFalse(paired["promotion_authorized"])
        self.assertFalse(paired["transfer"]["G3-ablation"]["exact"])
        self.assertTrue(paired["transfer"]["G3"]["exact"])
        with self.assertRaises(ValueError):
            compare_generators(first, first | {"reported": first["reported"][::-1]})

    def test_stronger_comparator_counts(self):
        case = cycle._case(cycle.requests()[0])
        case["estimates"]["ordered-join"] = 500
        result = reconcile(**case)
        self.assertEqual(result["selected"], "ordered-join")
        self.assertFalse(result["alternatives"]["last-observation"]["exact"])
        self.assertEqual(result["discrepancies"], {"A1": ["duplicate"], "A2": ["conflict", "different"],
                                                   "A3": ["missing"], "A4": ["different"], "A5": ["unexpected"]})

    def test_boundary_batches(self):
        prices = dict.fromkeys(cycle.METHODS, 1)
        for n in (998, 999):
            self.assertEqual(reconcile([["i", 0]], [["i", 0]] * n, prices)["discrepancies"], {"i": ["duplicate"]})
        with self.assertRaises(ValueError):
            reconcile([["i", 0]], [["i", 0]] * 1000, prices)
        with self.assertRaises(ValueError):
            reconcile([["i", 0]] * 2, [], prices)


class CycleTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.first, self.second = cycle.requests()

    def test_transfer_and_native_jobs(self):
        results = cycle.demo(self.root)
        self.assertEqual(results, cycle.demo(self.root))
        self.assertEqual(cycle.replay(self.root, results["head"])["missions"], results["missions"])
        self.assertEqual([x["net"] for x in results["missions"]], [280, 35])
        a, b = results["missions"]
        self.assertEqual(b["predecessor"], a["retained"])
        self.assertEqual(b["baseline"], 740)
        self.assertEqual(b["reinvestment_ceiling"], 25)
        for row in (a, b):
            trial = row["native_rule_trial"]
            self.assertEqual(trial["job"], frontier_capture.job_id(trial["terms"]))
            self.assertEqual([step["status"] for step in trial["trace"]],
                             ["open", "submitted", "approved", "accepted", "settled"])
            self.assertEqual(trial["paid"], trial["terms"]["amount"])
            self.assertEqual(trial["outstanding"], 0)
            self.assertFalse(row["settlement_authorized"])
            self.assertFalse(trial["certified"])

    def test_reimport_single_source_and_overlapping_claim(self):
        first = cycle.run(self.root, self.first)
        alternate = self.first | {"id": "alt", "revision_of": self.first["id"], "sponsor": "another",
                                  "reported": self.first["reported"][::-1]}
        other = cycle.run(self.root, alternate)
        self.assertEqual(other["disposition"], "duplicate-benefit")
        self.assertEqual(other["native_rule_trial"]["paid"], 0)
        self.assertEqual(first["opportunity"], other["opportunity"])
        self.assertNotEqual(first["revision"], other["revision"])
        self.assertEqual(len(cycle.replay(self.root)["atlas"]), 1)

    def test_two_pools_race(self):
        requests = [self.first | {"id": k, "sponsor": k} for k in ("alice", "bob")]
        with ThreadPoolExecutor(max_workers=2) as workers:
            replies = list(workers.map(lambda request: cycle.run(self.root, request), requests))
        self.assertCountEqual([r["disposition"] for r in replies], ["review-only", "duplicate-benefit"])
        self.assertEqual(sum(r["native_rule_trial"]["paid"] for r in replies), 90)
        self.assertEqual(cycle.replay(self.root)["height"], 2)

    def test_changed_retry_and_journal_conflict(self):
        cycle.run(self.root, self.first)
        with self.assertRaises(ValueError):
            cycle.run(self.root, self.first | {"award": 10})
        with self.assertRaises(ValueError):
            cycle.replay(self.root, "wrong head")
        with closing(sqlite3.connect(self.root / "invoice-cycle.sqlite3")) as db:
            db.execute("UPDATE records SET head='unexpected'")
            db.commit()
        with self.assertRaises(ValueError):
            cycle.replay(self.root)

    def test_strict_hurdle_separates_discovery_and_earned_claims(self):
        row = cycle.run(self.root, self.first | {"hurdle": 280})
        self.assertEqual(row["disposition"], "below-hurdle")
        self.assertEqual(row["native_rule_trial"]["returned"], 90)
        for kind in ("FC-I", "FC-D"):
            case = cycle.run(self.root, self.first | {"id": kind, "reward_class": kind})
            self.assertEqual(case["disposition"], "separate-research")
            self.assertNotIn("native_rule_trial", case)

    def test_no_unrealized_or_rejected_award(self):
        for field in ("quote", "internal-transfer", "unverified"):
            row = cycle.run(self.root, self.first | {"observation": field, "id": field})
            self.assertEqual(row["disposition"], "unverified")
            self.assertEqual(row["reinvestment_ceiling"], 0)
        rejected = cycle.run(self.root, self.first | {"accepted": False})
        self.assertIsNone(rejected["retained"])
        with self.assertRaises(ValueError):
            cycle.run(self.root, self.second)

    def test_identical_transfer_and_expired_licence(self):
        cycle.run(self.root, self.first | {"rights": self.first["rights"] | {"through": 2}})
        with self.assertRaises(ValueError):
            cycle.run(self.root, self.second | cycle._case(self.first))
        cycle.run(self.root, self.first | {"id": "second-copy"})
        with self.assertRaises(ValueError):
            cycle.run(self.root, self.second)

    def test_refuse_missing_or_unsupported_terms(self):
        for change in [{"costs": {}}, {"rights": self.first["rights"] | {"sublicense": True}},
                       {"beneficiary": ""}, {"award": True}, {"escrow": 99}, {"schema": "production"}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                cycle.run(self.root, self.first | change)
        self.assertFalse((self.root / "invoice-cycle.sqlite3").is_file())

    def test_rollback_on_batch_failure(self):
        batch = self.root / "orders.json"
        batch.write_bytes(canonical([self.first, self.second | {"parent": "absent"}]))
        with self.assertRaises(ValueError):
            cycle.main([str(self.root), "--request", str(batch)])
        cycle.run(self.root, self.first | {"award": 89})
        self.assertEqual(cycle.replay(self.root)["height"], 1)

    def test_export_and_cli_recovery(self):
        def invoke(*args):
            with redirect_stdout(StringIO()) as out:
                cycle.main([str(self.root), *args])
            return loads(out.getvalue())

        batch = self.root / "orders.json"
        batch.write_bytes(canonical(invoke("--example")))
        result = invoke("--request", str(batch))
        self.assertEqual(invoke("--replay", "--head", result["head"]), result)

    def test_exact_splits(self):
        self.assertEqual(cycle.split(39, {"a": 1, "b": 2}), {"a": 13, "b": 26})
        with self.assertRaises(ValueError):
            cycle.split(11, {"a": 1, "b": 1})
        self.assertEqual(cycle.split(11, {"a": 1, "b": 1}, "a"), {"a": 6, "b": 5})
