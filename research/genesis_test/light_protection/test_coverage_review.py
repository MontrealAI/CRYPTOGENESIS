"""Exhaustive local delivery fault model. No AWS account, SDK, network or keys."""
from datetime import timedelta
from itertools import product
import json
import unittest

from test_window import END, HOSTS, Local, NOW, OLD, ROLE, START, records
from window import IN, OUT, STOP, bind, groups, time_of
from coverage_review import calendar, review

M = timedelta(minutes=1)
HALT = END + M
EXPIRES = HALT + 6*M
BUDGET = dict(active_free_plan=True, eligible_only=True, bounded=True, credits=100,
              unbilled=7, other_use=20, operation=60, cleanup=10, cash_due=0)


class Allowed(Local):
    def simulate_principal_policy(self, **kw):
        reply = super().simulate_principal_policy(**kw)
        reply["EvaluationResults"][0]["EvalDecision"] = "allowed"
        return reply


def audit(*, when=HALT, client=None, updated=None, change=None, **kwargs):
    jobs, rules = records(when)
    limits = dict.fromkeys(("controller", "gateway", "owner", "certificate", "stop",
                           "private", "https", "endpoint", "edge", "trust", "funding"), EXPIRES)
    limits.update(updated or {})
    args = dict(now=NOW, start=START, plan_expiry=EXPIRES, private_port=1111,
                temporary_ids=[r["SecurityGroupRuleId"] for r in rules],
                approved_stop=when, cost=BUDGET, deadlines=limits, earliest_interruption=when)
    if change:
        change(jobs, rules)
    return review(client or Allowed(), ROLE, jobs, rules, HOSTS, "test", "edge", "private",
                  "endpoint", **{**args, **kwargs})


def simulate(missed, stop_lost=False):
    jobs, rules = records(HALT)
    bind(jobs, rules, HOSTS, ROLE, "test", "edge", "private", "endpoint")
    saved = {r["SecurityGroupRuleId"]: r for r in rules}
    baseline = dict(rules[0], SecurityGroupRuleId="baseline", FromPort=9443, ToPort=9443)
    current = dict(saved, baseline=baseline)
    live = set(HOSTS)
    removed = []
    for index, job in sorted(enumerate(jobs), key=lambda pair: time_of(pair[1])):
        op = job["Target"]["Arn"].split(":")[-1]
        payload = json.loads(job["Target"]["Input"])
        if op == STOP:
            if not stop_lost:
                live.difference_update(payload["InstanceIds"])
            continue
        if missed[index - 1]:
            continue
        for name, rule in list(current.items()):
            if payload["GroupId"] != rule["GroupId"] or rule["IsEgress"] is not (op == OUT):
                continue
            if payload.get("SecurityGroupRuleIds") == [name] or payload.get("IpPermissions") == [groups(rule)]:
                removed.append(name)
                del current[name]
    # Model only final state. A no-op after primary success is not an execution receipt.
    return live, current, removed


class Coverage(unittest.TestCase):
    def test_complete_fault_matrix(self):
        counts = [0, 0]
        for missed in product((False, True), repeat=8):
            for lost in (False, True):
                live, remaining, removed = simulate(missed, lost)
                self.assertIn("baseline", remaining)
                self.assertEqual(len(set(removed)), len(removed))
                expected = {"test-rule-" + str(i) for i in range(4) if all(missed[2*i:2*i+2])}
                self.assertEqual(set(remaining) - {"baseline"}, expected)
                self.assertEqual(live, set(HOSTS) if lost else set())
                counts[lost] += int(not live and not expected)
        self.assertEqual(counts, [81, 0])
        print("PASS 512 delivery combinations, 81 clean, 431 incomplete. All primaries lost covered by backups.")

    def test_no_timer_only(self):
        self.assertEqual(calendar(START)["last_invocation_second"], "2026-12-31T00:03:59Z")
        result = audit(client=Local(), updated={"private": OLD + 6*M})
        self.assertEqual(result["observed_denials"], ["private", "private"])
        self.assertIn("private expiry", result["issues"])
        self.assertIn("earlier shutdown or cleanup", audit(earliest_interruption=OLD)["issues"])
        self.assertTrue(audit(when=END)["issues"])
        self.assertTrue(audit(when=OLD)["issues"])

    def test_deadline_boundaries(self):
        for field, seconds in (("private",179), ("controller",179), ("trust",179), ("funding",179),
                               ("stop",59), ("https",119), ("owner",0), ("gateway",0), ("certificate",0)):
            at = HALT + timedelta(seconds=seconds)
            with self.subTest(field=field):
                self.assertTrue(audit(updated={field:at})["issues"])
                self.assertFalse(audit(updated={field:at+timedelta(seconds=1)})["issues"])
        self.assertTrue(audit(plan_expiry=HALT+timedelta(seconds=179))["issues"])

    def test_unknown_cost(self):
        for budget in (None, {}, dict(BUDGET, bounded=False), dict(BUDGET, cash_due=1),
                       dict(BUDGET, credits=97), dict(BUDGET, operation=True), dict(BUDGET, unbilled=-5)):
            self.assertTrue(audit(cost=budget)["issues"])
        report = audit()
        self.assertEqual((report["issues"], report["qualified_seconds"], report["decision"]), ([],0,"HOLD"))

    def test_exact_scope(self):
        with self.assertRaises(ValueError):
            audit(private_port=443)
        with self.assertRaises(ValueError):
            audit(change=lambda j,r:r.append(dict(r[3],SecurityGroupRuleId="additional")))
        with self.assertRaises(ValueError):
            audit(temporary_ids=["no", "such", "active", "rule"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
