"""Admission, accounting and failure propagation for local dual-family TEST rounds."""
from collections import Counter
from copy import deepcopy
from unittest import TestCase

from qualification import job_round
from scripts.scale_test import repeat_cost as trial


class PeerBanks(TestCase):
    def test_each_bank_failure_releases_the_waiter(self):
        for failed in (0, 1):
            def action(i, wait):
                wait()
                if i == failed:
                    raise OSError("journal unavailable")
                wait()
            with self.assertRaisesRegex(OSError, "journal unavailable"):
                job_round._together(action, None, Counter())

    def test_stop_at_each_boundary(self):
        records = [[], []]
        metrics = Counter()

        def action(i, wait):
            for phase in ("proposal", "prevotes", "precommits"):
                records[i].append(phase)
                wait()
                self.assertIn(phase, records[1-i])

        job_round._together(action, None, metrics)
        self.assertEqual(records[0], records[1])
        self.assertGreater(metrics["helper_cpu_ns"], 0)


class Matched(TestCase):
    def tearDown(self):
        trial.configure("short")

    def test_same_80_job_offers_and_reversed_extensions(self):
        trial.configure("control")
        old = trial.plan([7, 8], "wheel")
        self.assertEqual(old["offer_sha256"], "8acaae543b1e7db1cc7df44b8b7c2fd00971c280629a1c50ee2305da5b0fc317")
        trial.configure("extended1")
        left = trial.plan([7, 8], "wheel")
        trial.configure("extended2")
        right = trial.plan([7, 8], "wheel")
        self.assertNotEqual(left["offer_sha256"], right["offer_sha256"])
        self.assertEqual(left["order"], right["order"][::-1])
        self.assertEqual(left["waves"], 24)
        for key in ("cpus", "fault", "step_ns", "policy", "shape", "limits"):
            self.assertEqual(left[key], right[key])
            self.assertEqual(left[key], old[key])

    def test_full_cost_and_two_independent_deadlines(self):
        trial.configure("control")
        events = [dict(payout_ns=5, due_ns=0), dict(payout_ns=11*trial.S, due_ns=0),
                  dict(payout_ns=120*trial.S+1, due_ns=114*trial.S)]
        rows = [dict(admission_ns=1, ready_to_seal_ns=4, stage_ns=6, producer_off_cpu_ns=2,
                     relay=dict(compressed_bytes=30))]
        m = trial.extra(rows, events, dict(cutoff=2), 123, 456)
        self.assertEqual((m["on_time"], m["cutoff_backlog"]), (1, 1))
        self.assertEqual((m["service_cpu_ns_per_on_time"], m["full_cpu_ns_per_on_time"]), (123, 456))
        self.assertIsNone(trial.extra(rows, events[1:], dict(cutoff=1), 123, 456)["full_cpu_ns_per_on_time"])

    def test_relative_gates_are_not_averaged_away(self):
        trial.configure("control")
        stats = dict(p95=4, p99=5, maximum=6)
        a = dict(mode="parallel", width=1, recovery_ns=100, score=dict(flags=[], cpu_ns_per_confirmed=5,
                 block_ns=stats, scheduled_ns=dict(stats)), extra=dict(service_cpu_ns_per_on_time=5,
                 full_cpu_ns_per_on_time=10, on_time=80, ready_to_seal_ns=dict(stats)))
        z = deepcopy(a)
        z.update(width=2, recovery_ns=101)
        z["score"]["cpu_ns_per_confirmed"] = 3
        z["extra"]["service_cpu_ns_per_on_time"] = 3
        z["score"]["block_ns"]["p99"] = 6
        self.assertEqual(set(trial.assess([a,z])["parallel"]["flags"]),
                         {"block_ns_p99_regression","recovery_regression","full_cpu_ns_per_on_time"})
