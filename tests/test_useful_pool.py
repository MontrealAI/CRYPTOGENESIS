"""Offline TEST coverage, accounting and no-promotion boundaries."""
from collections import Counter
from copy import deepcopy
from unittest import TestCase

from cryptogenesis import ledger
from qualification.federation_schedule import Profile
from scripts.scale_test import useful_pool as control
from scripts.scale_test import useful_pool_192 as runner


class UsefulPools(TestCase):
    def test_matched_populations_and_governed_limits(self):
        for n, members in runner.CASES:
            spec = control.layout(n, members, 5, 24)
            self.assertEqual(spec.members * spec.pools, 192)
            self.assertEqual(spec.count, 218)
        # Three is exclusively the offline screen. Do not relax the live profile.
        with self.assertRaises(ledger.LedgerError):
            Profile(3, members=64)
        for shape in ((2, 96, 5, 4), (2, 9, 9, 12), (4, 101, 5, 24),
                      (1, 9, 5, 24), (3, 64, 4, 24), (True, 9, 5, 24)):
            with self.subTest(shape=shape), self.assertRaises(ledger.LedgerError):
                control.layout(*shape)

    def test_duty_size_is_distinct_from_members_and_pools(self):
        for members in (9, 13):
            for n in (2, 4):
                self.assertEqual(control.layout(n, members, 4, 6).count, 32)
                self.assertEqual(control.layout(n, members, 6, 6).count, 44)

    def test_open_loop_balanced_classes(self):
        def requests(n):
            traces = list(runner.traces(n))
            self.assertEqual(len({t["seed"] for t in traces}), 6)
            self.assertEqual([t["span_ns"] // runner.S for t in traces], [12]*3 + [6]*3)
            for j, row in enumerate(traces):
                self.assertEqual([e["due"] for e in row["offers"]], list(range(0, row["span_ns"], row["span_ns"]//6)))
                self.assertEqual(Counter(e["kind"] for e in row["offers"]),
                                 dict(job=2, cross=j % 3+1, local=3-j % 3))
            self.assertEqual(Counter((e["kind"], e["source"]) for t in traces for e in t["offers"]),
                             {(k, i): 12//n for i in range(n) for k in ("cross", "local", "job")})
            return [[(e["kind"], e["due"]) for e in t["offers"]] for t in traces]
        self.assertEqual(requests(2), requests(3))
        self.assertEqual(requests(2), requests(4))

    def setUp(self):
        self.trace = next(runner.traces(2))
        self.events = [dict(**e, begin=e["due"], end=e["due"] + runner.S,
                            finality=[10**6]*{"local": 1, "cross": 3, "job": 5}[e["kind"]])
                       for e in self.trace["offers"]]

    def test_wrong_or_partial_service_is_rejected(self):
        for mutation in ("source", "kind", "due", "begin", "end", "finality"):
            events = deepcopy(self.events)
            events[0][mutation] = [] if mutation == "finality" else -1
            with self.subTest(mutation=mutation), self.assertRaises(ledger.LedgerError):
                runner.score(self.trace, events, runner.S)
        with self.assertRaises(ledger.LedgerError):
            runner.score(self.trace, self.events[:-1], runner.S)

    def test_tail_drain_backlog_and_budget(self):
        score = runner.score(self.trace, self.events, self.trace["span_ns"])
        self.assertEqual(score["flags"], [])
        self.assertEqual(sum(score["on_time"].values()), 6)
        self.events[-1]["end"] = self.trace["span_ns"] + 1
        late = runner.score(self.trace, self.events, runner.S)
        self.assertEqual(late["late"], 1)
        self.assertEqual(sum(late["on_time"].values()), 5)
        for event in self.events:
            event["end"] = self.trace["span_ns"] + 5*runner.S
            event["finality"][0] = runner.LIMITS["finality_ns"] + 1
        score = runner.score(self.trace, self.events, self.trace["span_ns"] + 1)
        self.assertEqual(set(score["flags"]), {"backlog", "growth", "cpu", "finality", "cross", "job"})
        self.assertEqual(score["on_time"], {})

    def test_refuse_invalid_job_count_before_bootstrap(self):
        for jobs in (True, 0, -1, 9):
            with self.assertRaises(ledger.LedgerError):
                control.run(None, None, None, None, jobs)
