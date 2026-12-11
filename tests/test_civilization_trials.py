"""Valueless scale, recovery and paired benchmark controls."""
from copy import deepcopy
from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis.codec import canonical, loads
from qualification import civilization_trials as trials
from qualification import civilization_trials_comparison as paired
from qualification import civilization_trials_delay as delay


class SimulationTests(TestCase):
    def test_exact_address_round_trip_through_partial_cohort(self):
        model = trials.layout(1027, 80, 100, 100_000)
        addresses = [trials.locate(model, i) for i in range(1027)]
        self.assertEqual(len(set(addresses)), 1027)
        self.assertEqual([trials.identify(model, *a) for a in addresses], list(range(1027)))
        with self.assertRaises(ValueError):
            trials.identify(model, 1, 321)
        with self.assertRaises(ValueError):
            trials.locate(model, 1027)
        with self.assertRaises(ValueError):
            trials.layout(100, 101, 1, 100)
        with self.assertRaises(ValueError):
            trials.layout(100, 100, 1, 1)

    def test_nominal_100t_and_wider_layout(self):
        model = trials.layout(10**14, 80, 100, 100_000)
        self.assertEqual(model["domains"], 160_020_000_000)
        self.assertEqual(model["offered_per_minute"], 480_020_000_000_000_000)
        huge = trials.layout(10**20, 99, 100, 100_000)
        for index in (0, 99 * 10**18 - 1, 99 * 10**18, 10**20 - 1):
            self.assertEqual(trials.identify(huge, *trials.locate(huge, index)), index)

    def test_delivery_oracle_and_backlog(self):
        for n in (1, 3, 1201):
            for slots, review in ((0, n), (n, 0), (n // 2, n), (n, n)):
                for seed in (0, 1, 71):
                    settings = dict(slots=slots, review_slots=review, seed=seed)
                    row = trials.productivity(n, **settings)
                    self.assertEqual(row, trials.productivity(n, explicit=True, **settings))
                    self.assertEqual(row["failed"] + row["accepted"] + row["pending"] + row["uncommissioned"], n)
        with self.assertRaises(ValueError):
            trials.productivity(10001, explicit=True, slots=0, review_slots=0, seed=0)

    def test_registry_and_churn_are_not_active_service(self):
        first, _, last = trials.coverage()["sweeps"]
        self.assertEqual(first["rows"][1]["seat_assignments_minimum"], 770)
        self.assertTrue(first["rows"][1]["assignment_budget_sufficient"])
        self.assertFalse(last["rows"][1]["assignment_budget_sufficient"])
        self.assertEqual(last["rows"][-1]["registered"], 10**12)
        self.assertTrue(all(x["active_observed"] == 0 for x in last["rows"]))

    def test_smoke_canonical_reproducibility(self):
        a = trials.run()
        self.assertEqual(canonical(a), canonical(trials.run()))
        self.assertEqual(a["comparison"]["result"]["decision"], "FAIL")
        self.assertFalse(a["production_authorized"])
        self.assertEqual(a["delayed"]["after_replay"], {"source": 60, "recipient": 40, "held": 0})


class DelayTests(TestCase):
    def setUp(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        self.origin = directory / "origin"
        self.remote = directory / "remote"

    def test_rounding_storage_and_contact_end(self):
        row = delay.contact([65536, 65536], opens_ms=0, closes_ms=120_000, bits_s=8000,
                            propagation_ms=500_000, storage_bytes=131072)
        self.assertEqual(row["capacity_bytes"], 120000)
        self.assertEqual(row["sent"][0]["arrival_ms"], 565536)
        self.assertEqual(row["pending"], [65536])
        row = delay.contact([1, 1], opens_ms=3, closes_ms=6, bits_s=3000, propagation_ms=1, storage_bytes=2)
        self.assertEqual(row["sent"], [{"bytes": 1, "start_ms": 3, "arrival_ms": 7}])
        with self.assertRaises(ValueError):
            delay.contact([2], opens_ms=3, closes_ms=6, bits_s=3000, propagation_ms=1, storage_bytes=1)

    def test_disconnected_upgrade_conflicts_and_late_evidence(self):
        with delay.domain(self.origin, "a", 100) as a, delay.domain(self.remote, "b", 0) as b:
            packet = delay.grant(a, "b", "old", 40)
            self.assertEqual(packet, delay.grant(a, "b", "old", 40))
            with self.assertRaises(ValueError):
                delay.grant(a, "b", "old", 40, profile=2)
            with self.assertRaises(ValueError):
                delay.grant(a, "b", "next", 61)
            with self.assertRaises(ValueError):
                delay.reconcile(a, b, canonical({"id": "old"}))
            with self.assertRaises(ValueError):
                delay.decide(b, a, packet, "TIMEOUT")
            use = delay.decide(b, a, packet, "USE")
            self.assertEqual(use, delay.decide(b, a, packet, "USE"))
            second = delay.grant(a, "b", "new", 50, profile=2)
            returned = delay.decide(b, a, second, "RETURN")
        with delay.domain(self.origin, "a", 100) as a, delay.domain(self.remote, "b", 0) as b:
            self.assertEqual(delay.balances(a), dict(source=10, recipient=0, held=90))
            self.assertEqual(delay.reconcile(a, b, returned), dict(source=60, recipient=0, held=40))
            with self.assertRaises(ValueError):
                delay.reconcile(a, b, use, profiles=(2,))
            with self.assertRaises(ValueError):
                delay.reconcile(a, b, canonical(dict(loads(use), decision="RETURN")))
            self.assertEqual(delay.balances(a)["held"], 40)
            self.assertEqual(delay.reconcile(a, b, use), dict(source=60, recipient=40, held=0))
            self.assertEqual(delay.reconcile(a, b, use), delay.reconcile(a, b, returned))
            with self.assertRaises(ValueError):
                delay.decide(b, a, packet, "RETURN")
        with self.assertRaises(ValueError), delay.domain(self.origin, "a", 101):
            self.fail("rewrote the initial supply")

    def test_delivery_limit_and_wrong_domain(self):
        with (delay.domain(self.origin, "a", 100, limit=2) as a,
              delay.domain(self.remote, "b", 0, limit=1) as b):
            packet = delay.grant(a, "b", "first", 1)
            receipt = delay.decide(b, a, packet, "USE")
            with self.assertRaises(ValueError):
                delay.decide(b, a, canonical(dict(loads(packet), amount=99)), "USE")
            with self.assertRaises(ValueError):
                delay.decide(b, a, canonical(dict(loads(packet), target="c")), "RETURN")
            with self.assertRaises(ValueError):
                delay.decide(b, a, delay.grant(a, "b", "other", 1), "RETURN")
            with self.assertRaises(ValueError):
                delay.grant(a, "b", "third", 1)
            self.assertEqual(receipt, delay.decide(b, a, packet, "USE"))
            self.assertEqual(delay.reconcile(a, b, receipt), dict(source=98, recipient=1, held=1))


class ComparisonTests(TestCase):
    def setUp(self):
        data = paired.example()
        self.plan, self.pairs = data["plan"], data["pairs"]
        self.pin = paired.digest(self.plan)

    def assess(self):
        return paired.assess(self.plan, self.pin, self.pairs)

    def test_losing_site_and_inconclusive_results_preserved(self):
        result = self.assess()
        self.assertEqual(result["decision"], "FAIL")
        self.assertFalse(result["overall_superiority"])
        self.assertEqual([r["savings_ppm"] for r in result["strata"]], ["200000", "-150000"])
        for pair in self.pairs:
            pair["candidate"]["costs"]["delivery"] = 75 if pair["block"] % 2 else 95
        self.assertEqual(self.assess()["decision"], "ABSTAIN")
        for pair in self.pairs:
            pair["candidate"]["costs"]["delivery"] = 75
        passed = self.assess()
        self.assertEqual(passed["decision"], "PASS")
        self.assertFalse(passed["production_authorized"])
        self.assertFalse(passed["independence_verified"])
        self.pairs.pop()
        self.assertEqual(self.assess()["decision"], "BLOCKED")

    def test_registration_and_trace_deduplication(self):
        self.pairs.append(self.pairs.pop(0))
        self.assertEqual(self.assess()["decision"], "FAIL")
        self.pairs[0]["first"] = "different"
        with self.assertRaises(ValueError):
            self.assess()
        self.pairs = paired.example()["pairs"]
        self.pairs[0]["candidate"]["trace_sha256"] = self.pairs[0]["baseline"]["trace_sha256"]
        with self.assertRaises(ValueError):
            self.assess()
        self.pairs = paired.example()["pairs"]
        self.plan["seed"] += 1
        with self.assertRaises(ValueError):
            self.assess()

    def test_parity_and_failed_work(self):
        self.pairs[0]["baseline"]["conditions_sha256"] = "c" * 64
        self.assertEqual(self.assess()["decision"], "ABSTAIN")
        self.pairs = paired.example()["pairs"]
        for change in (dict(accepted=0, pending=1), dict(timeouts=1), dict(cold_recovery=False),
                       dict(effects_sha256="3"*64), dict(p95_ms=46)):
            original = deepcopy(self.pairs[0]["candidate"])
            self.pairs[0]["candidate"].update(change)
            result = self.assess()
            self.assertEqual(result["failures"], [["fixture-east", "job-refund", 0]])
            self.assertEqual(result["totals"]["candidate"]["cost"], 1560)
            self.pairs[0]["candidate"] = original
        self.pairs[0]["baseline"]["offered"] = 7
        with self.assertRaises(ValueError):
            self.assess()

    def test_cli_pinned_comparison(self):
        command = [sys.executable, "-B", "-m", "qualification.civilization_trials"]
        data = subprocess.check_output(command+["example"], timeout=10)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "observations.json"
            path.write_bytes(data)
            result = subprocess.check_output(command + ["compare", str(path), self.pin], timeout=10)
            self.assertEqual(json.loads(result), self.assess())
            bad = subprocess.run(command + ["compare", str(path), "f"*64], capture_output=True, timeout=10)
            self.assertNotEqual(bad.returncode, 0)


class PragueReplayTests(TestCase):
    def test_full_effect_and_expected_word(self):
        from hashlib import sha256
        from qualification.civilization_trials_prague import _compare

        query = {"message": {"to": "contract"}}
        result = {"balances": {"1": 7}, "records": {"contract": {"storage": {"slot": "value"}}},
                  "receipt": {"gas_used": 100, "outcome": "success", "output": f"{16:064x}"}}
        expected = {"case": "example", "reference_sha256": sha256(canonical(result)).hexdigest(),
                    "reference_gas": 100, "outcome": "success"}
        row = _compare(query, result, expected, expected_word=16, expected_storage={"slot": "value"})
        self.assertTrue(row["matched"])
        self.assertFalse(_compare(query, result, expected, expected_word=15)["matched"])
        self.assertFalse(_compare(query, result, expected, expected_storage={})["matched"])
        result["balances"]["1"] += 1
        row = _compare(query, result, expected)
        self.assertTrue(row["checks"]["gas"])
        self.assertFalse(row["checks"]["full_effect"])
        self.assertFalse(row["matched"])

    def test_prague_archive_must_match_pinned_reference(self):
        from qualification.civilization_trials_prague import replay
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "prague-comparison.json"
            path.write_bytes(b'{"all_matched": true}')
            with self.assertRaisesRegex(ValueError, "16479538975"):
                replay(path)
