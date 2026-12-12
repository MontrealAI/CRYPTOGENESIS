"""Synthetic capacity tables only. No operator, network or host registration."""

from unittest import TestCase

from scripts.scale_test import federation_capacity as capacity


def host(host_id, *pools):
    return {"host_id": host_id, "pool_ids": list(pools), "existing_authorized": True,
            "incremental_spend_cents": 0, "available_cpu_millicores": len(pools) * 6300,
            "available_pss_kib": len(pools) * 4194304, "available_workspace_bytes": len(pools) * 5442297856}


def trial(tip, growth=5_000_000_000):
    voters = sorted(f"operator-{i}" for i in range(100))
    return {"gate_pass": True, "checks": dict.fromkeys(capacity.CHECKS, True),
            "keyless_prefix_replay_height": 519,
            "metrics": {"mean_cpu_cores": 6.3, "peak_pss_kib": 4194304, "kernel_oom_kills": 0,
                        "peak_workspace_growth_bytes": growth, "workspace_free_bytes_minimum_sampled": 268435456,
                        "shared_pool_bytes": 335544320, "cold_recovery_ms": 30000,
                        "retirement_commands_us": [20000000] * 3, "p99_offer_to_retention_ms": 100000,
                        "duty_resource_cost": {"operators": {"processes": 100}, "samples": 200}},
            "duty_window": {"performed": voters, "common_synchronized": voters.copy(), "scheduled": voters.copy(),
                            "last_selection_epoch": 160, "selection_epoch_limit": 160,
                            "start_after_height": 200, "end_height": 516},
            "duty_audit": {"checkpoint": {"tip": tip, "height": 519}, "certified_duty_heights": 316,
                           "counts": {"without_matching_application_duty": 0,
                                      "scheduled_duties": 1578, "performed_duties": 1578}}}


def evaluate(hosts, trials=None, count=2):
    if trials is None:
        trials = [trial("first"), trial("second")]
    # This fixture simulates an upstream verifier, including authenticated adverse inputs.
    return capacity.evaluate(count, hosts, trials,
                             verified_hosts=set(map(capacity.fingerprint, hosts)),
                             verified_trials=set(map(capacity.fingerprint, trials)))


class CapacityTests(TestCase):
    def test_only_named_federation_stages(self):
        for count in (2, 4, 8, 10):
            result = evaluate([host("a", *range(count))], count=count)
            self.assertTrue(result["capacity_pass"])
            budget = result["required"]
            self.assertEqual(budget["pools"], count)
            self.assertEqual(budget["operators"], count * 100)
            self.assertEqual(budget["workspace_growth_bytes"], count * 5173862400)
            self.assertEqual(budget["proof_reservation_within_growth_bytes"], count * 335544320)
            self.assertEqual(budget["free_floor_bytes"], count * 268435456)
            self.assertEqual(budget["workspace_bytes"], count * (5173862400 + 268435456))
        for bad in (True, 1, 3, 6, 9, 100, 2.0, "4", -2):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                capacity.requirements(bad)

    def test_each_host_must_fit_its_own_assignment(self):
        for field in ("available_workspace_bytes", "available_pss_kib", "available_cpu_millicores"):
            hosts = [host("a", 0), host("b", 1)]
            hosts[0][field] -= 1
            hosts[1][field] += 2
            result = evaluate(hosts)
            self.assertFalse(result["capacity_pass"])
            self.assertEqual(result["hosts"][0]["headroom"][field.removeprefix("available_")], -1)
        self.assertTrue(evaluate([host("a", 0), host("b", 1)])["capacity_pass"])

    def test_higher_peak_on_either_repeat_raises_workspace_reservation(self):
        for order in (0, 1):
            trials = [trial("first"), trial("second")]
            trials[order]["metrics"]["peak_workspace_growth_bytes"] = 6_000_000_000
            result = evaluate([host("a", 0, 1)], trials)
            self.assertEqual(result["required"]["workspace_bytes"], 2 * (6000000000 + 268435456))
            self.assertFalse(result["capacity_pass"])

    def test_reject_unknown_or_overlapping_inventory(self):
        for hosts in ([], [host("a", 0)], [host("a", 0), host("a", 1)],
                      [host("a", 0), host("b", 0, 1)], [host("a", 0, 1, 1)],
                      [host("a", 0, True)], [host("a", 1, 2)], [host("a", 0, 1, -1)]):
            with self.subTest(hosts=hosts):
                self.assertFalse(evaluate(hosts)["capacity_pass"])

    def test_reject_unsigned_unavailable_paid_and_wrong_stage(self):
        for key, value in (("available_pss_kib", None), ("available_cpu_millicores", 12600.0),
                           ("existing_authorized", False), ("incremental_spend_cents", 1),
                           ("incremental_spend_cents", -1), ("incremental_spend_cents", False),
                           ("pool_count", 4), ("operators_per_pool", 99)):
            self.assertFalse(evaluate([{**host("a", 0, 1), key: value}])["capacity_pass"])
        records = [host("a", 0, 1)]
        trials = [trial("first"), trial("second")]
        pins = {"verified_hosts": [capacity.fingerprint(records[0])],
                "verified_trials": list(map(capacity.fingerprint, trials))}
        for name in pins:
            self.assertFalse(capacity.evaluate(2, records, trials, **{**pins, name: []})["capacity_pass"])
        records[0]["available_pss_kib"] += 1
        self.assertFalse(capacity.evaluate(2, records, trials, **pins)["capacity_pass"])

    def test_authenticated_incomplete_or_duplicate_trials_cannot_pass(self):
        hosts = [host("a", 0, 1)]
        for records in ([], [trial("a")], [trial("a"), trial("a", 4500000000)], [trial("a"), {}]):
            self.assertFalse(evaluate(hosts, records)["capacity_pass"])
        for section, key, val in (
            ("checks", "disjoint_handoff", False), ("checks", "keyless_replay", 1),
            ("metrics", "mean_cpu_cores", 6.301), ("metrics", "peak_pss_kib", 4194305),
            ("metrics", "kernel_oom_kills", 1), ("metrics", "shared_pool_bytes", 335544321),
            ("metrics", "workspace_free_bytes_minimum_sampled", 268435455),
            ("metrics", "cold_recovery_ms", 30001), ("metrics", "retirement_commands_us", [1, 2, 20000001]),
            ("duty_window", "last_selection_epoch", 159), ("duty_window", "performed", ["x"] * 100),
            ("duty_window", "end_height", 444),
        ):
            candidate = trial("second")
            candidate[section][key] = val
            with self.subTest(key=key):
                self.assertFalse(evaluate(hosts, [trial("first"), candidate])["capacity_pass"])
