"""Synthetic capacity tables only. No operator, network or host registration."""

from unittest import TestCase

from cryptogenesis import codec
from scripts.scale_test import federation_capacity as capacity


def host(host_id, *pools):
    return {"host_id": host_id, "pool_ids": list(pools), "existing_authorized": True,
            "incremental_spend_cents": 0, "reserved": True, "available_cpu_millicores": len(pools) * 6300 + 300,
            "available_pss_kib": len(pools) * 4194304 + 3000,
            "available_workspace_bytes": len(pools) * 7058329600 + 3000000,
            "support_reserve": {k: dict(cpu_millicores=100, pss_kib=1000, workspace_bytes=1000000)
                                for k in ("relay", "witness", "archive")}}


def trial(tip, growth=5_000_000_000):
    voters = sorted(f"operator-{i}" for i in range(100))
    committees = [voters[:4], voters[:5], voters[5:9]]
    committees += [voters[i % 20 * 5:i % 20 * 5 + 5] for i in range(158)]
    draws = [dict(epoch=i, height=h, outgoing=committees[i-1], incoming=committees[i])
             for i, h in enumerate([194, 197, *range(202, 517, 2)], 1)]
    draws[-1]["tip"] = "last-draw"
    trace = dict(unchanged_journals=3, role=voters[0], signing_keys_loaded=False, active=False, store_reused=True,
                 tip="last-draw", height=516, discovered_height=516, proof_count=516, start_to_visible_ms=56000,
                 tip_visible_ns=55000000000, native_open_ns=20000000000, discovery_ns=2500000, proof_load_ns=500000000,
                 round_install_ns=30000000000, journal_set_sha256="d"*64, retained_manifest_sha256="f"*64)
    trace.update(pid=32, worker_pid=32, indexed_verified=516, wallet_calls=0, verification_ns=29000000000,
                 open_inclusive_ns=50500000000, bind_ns=500000, tip_observed_ns=55100000000,
                 receipt_observed_ns=55200000000, receipt_read_ns=4000, receipt_write_ns=1000000,
                 publication_observed_ns=55300000000, publication_read_ns=3000, unchanged_history_sha256="a"*64)
    def costs(processes):
        return dict(processes=processes, pss_kib_at_combined_peak=100000,
                    sampled_cpu_seconds=10, sampled_write_bytes=2000)
    checkpoint = dict(tip=codec.digest("test-tip", tip), height=519, chain_id=codec.digest("test-chain", tip),
                      state_root=codec.digest("test-state", tip))
    # Synthetic upstream bindings for arithmetic and stage refusal tests only.
    return {"scope": "one site, group and administration, development stage only",
            "campaign_export": dict(source="a"*40, tree="b"*40, diagnostic=False,
                                    report_sha256=capacity.fingerprint(tip),
                                    checkpoint_sha256=capacity.fingerprint(checkpoint)),
            "gate_pass": True, "checks": dict.fromkeys(capacity.CHECKS | {"parked_restart"}, True), "parked_restart":trace,
            "keyless_prefix_replay_height": 519, "certified_common_positions": list(range(201,517)),
            "metrics": {"mean_cpu_cores": 6.3, "cpu_seconds": 5000, "peak_pss_kib": 4194304, "kernel_oom_kills": 0,
                        "peak_workspace_growth_bytes": growth, "workspace_free_bytes_minimum_sampled": 268435456,
                        "shared_pool_bytes": 335544320, "cold_recovery_ms": 30000, "loopback_bytes": 50000,
                        "same_subsets_legacy_bytes": 470000000, "bytes_per_checkpoint": 335544320/519,
                        "bytes_per_duty_rotation": 1000000, "disk_io_bytes_lower_bound": dict(read_bytes=1,write_bytes=5000),
                        "retirement_commands_us": [20000000] * 3, "p95_offer_to_retention_ms": 50000,
                        "p99_offer_to_retention_ms": 100000,
                        "duty_resource_cost": dict(operators=costs(100), driver_and_launcher=costs(2), samples=200,
                                                   first_ms=1000, last_ms=101000, peak_ms=5000,
                                                   loopback_rx_bytes=20000, peak_sampled_pss_kib=200000)},
            "duty_window": {"performed": voters, "common_synchronized": voters.copy(), "scheduled": voters.copy(),
                            "last_selection_epoch": 160, "selection_epoch_limit": 160, "without_verified_duty": [],
                            "start_utc_ms": 900, "end_utc_ms": 101500, "certificate_included": voters.copy(),
                            "start_after_height": 200, "end_height": 516},
            "duty_audit": {"checkpoint": checkpoint, "certified_duty_heights": 316,
                           "duty_identities": {k: voters.copy() for k in ("performed", "scheduled", "certificate_included")},
                           "verified_elections": draws, "handoff": dict(height=197, disjoint=True), "queued_17_test": [198],
                           "observed_heights": list(range(201,517)), "exit_events": [[517, voters[0]]],
                           "key_events": [[518, committees[-1][0]]], "successor_signed": {committees[-1][0]: True},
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
    def test_repinning_does_not_qualify_unbound_mixed_or_same_chain_receipts(self):
        hosts = [host("a", 0), host("b", 1)]
        for field in ("diagnostic", "fixture", "missing", "source", "tree",
                      "report", "stale_checkpoint", "same_chain", "absent_chain", "invalid_root"):
            first, second = trial("first"), trial("second")
            binding = second["campaign_export"]
            checkpoint = second["duty_audit"]["checkpoint"]
            if field == "diagnostic":
                binding["diagnostic"] = True
            elif field == "fixture":
                second["scope"] = "offline fixture"
            elif field == "missing":
                del second["campaign_export"]
            elif field in ("source", "tree"):
                binding[field] = "c" * 40
            elif field == "report":
                binding["report_sha256"] = first["campaign_export"]["report_sha256"]
            elif field == "stale_checkpoint":
                binding["checkpoint_sha256"] = "c" * 64
            else:
                if field == "same_chain":
                    checkpoint["chain_id"] = first["duty_audit"]["checkpoint"]["chain_id"]
                elif field == "invalid_root":
                    checkpoint["state_root"] = "incorrect"
                else:
                    del checkpoint["chain_id"]
                binding["checkpoint_sha256"] = capacity.fingerprint(checkpoint)
            with self.subTest(field=field):
                checked = evaluate(hosts, [first, second])
                self.assertFalse(checked["capacity_pass"])
                self.assertEqual(checked["accepted_trial_count"], 1)
                self.assertIsNone(checked["measured_pool_cpu_millicores"])

    def test_parked_worker_must_publish_both_records_from_the_relaunched_process(self):
        for key, bad in (("worker_pid", 33), ("indexed_verified", 515), ("wallet_calls", 1),
                         ("tip_observed_ns", 100000000001), ("receipt_write_ns", 0), ("receipt_read_ns", None),
                         ("verification_ns", 0), ("unchanged_history_sha256", "0"*64)):
            for omit in (False, True):
                row = trial("first")
                trace = row["parked_restart"]
                if omit:
                    trace.pop(key)
                else:
                    trace[key] = bad
                with self.subTest(key=key, omit=omit), self.assertRaises((TypeError, KeyError, ValueError)):
                    capacity._trial(row)

    def test_only_named_federation_stages(self):
        for count in (2, 4, 8, 10):
            result = evaluate([host("a", *range(count))], count=count)
            self.assertTrue(result["capacity_pass"])
            budget = result["required"]
            self.assertEqual(budget["pools"], count)
            self.assertEqual(budget["operators"], count * 100)
            self.assertEqual(budget["workspace_growth_bytes"], count * 6789894144)
            self.assertEqual(budget["proof_reservation_within_growth_bytes"], count * 335544320)
            self.assertEqual(budget["free_floor_bytes"], count * 268435456)
            self.assertEqual(budget["workspace_bytes"], count * (6789894144 + 268435456) + 3000000)
        for bad in (True, 1, 3, 6, 9, 100, 2.0, "4", -2):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                capacity.requirements(bad)

    def test_adverse_growth_survives_both_smaller_windows_and_support_is_additive(self):
        self.assertEqual(capacity.requirements(2)["workspace_bytes"], 14_116_659_200)
        trials = [trial("first", 6_775_377_920), trial("second", 6_773_551_104)]
        hosts = [host("a", 0), host("b", 1)]
        boundary = evaluate(hosts, trials)
        self.assertTrue(boundary["capacity_pass"])
        self.assertEqual(boundary["required"]["workspace_bytes"], 14_116_659_200 + 6_000_000)
        self.assertEqual([r["headroom"]["workspace_bytes"] for r in boundary["hosts"]], [0, 0])
        hosts[0]["available_workspace_bytes"] -= 1
        hosts[1]["available_workspace_bytes"] += 1
        denied = evaluate(hosts, trials)
        self.assertFalse(denied["capacity_pass"])
        self.assertEqual(denied["reasons"], ["insufficient_host_capacity"])
        self.assertEqual(denied["hosts"][0]["headroom"]["workspace_bytes"], -1)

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
            trials[order]["metrics"]["peak_workspace_growth_bytes"] = 7_000_000_000
            result = evaluate([host("a", 0, 1)], trials)
            self.assertEqual(result["required"]["workspace_bytes"], 2 * (7000000000 + 268435456) + 3000000)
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

    def test_measured_pair_and_explicit_operating_reserves(self):
        for first, second in ((2.1, 3.6501), (3.6501, 2.1)):
            pair = [trial("a"), trial("b")]
            for row, cpu in zip(pair, (first,second)):
                row["metrics"]["mean_cpu_cores"] = cpu
            hosts = [{**host(name, i), "available_cpu_millicores": 4000} for i,name in enumerate(("a", "b"))]
            result = evaluate(hosts, pair)
            self.assertTrue(result["capacity_pass"])
            self.assertEqual(result["measured_pool_cpu_millicores"], 3651)
            self.assertEqual(result["hosts"][0]["headroom"]["cpu_millicores"], 49)
            pair[0]["metrics"]["duty_resource_cost"]["operators"]["sampled_cpu_seconds"] = 361
            self.assertFalse(evaluate(hosts, pair)["capacity_pass"])
            self.assertIsNone(evaluate(hosts, pair[:1])["measured_pool_cpu_millicores"])

    def test_support_and_complete_reservation_are_required(self):
        for key in ("relay", "witness", "archive"):
            h = host("one", 0, 1)
            del h["support_reserve"][key]
            self.assertFalse(evaluate([h])["capacity_pass"])
        self.assertFalse(evaluate([{**host("a", 0, 1), "reserved":False}])["capacity_pass"])
        plan = dict(run_id="test-184", valid_from_ms=100, expires_ms=500, profile={"pools":2})
        h = dict(run_id="test-184", pool_count=2, measured_at_ms=90, measurement_valid_until_ms=150, reserved_from_ms=100, reserved_until_ms=500)
        capacity.reservation_window([h], plan)
        for key, val in dict(run_id="wrong", pool_count=4, measured_at_ms=101, measurement_valid_until_ms=100, reserved_from_ms=101,
                             reserved_until_ms=499).items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                capacity.reservation_window([{**h, key:val}], plan)

    def test_green_but_inconsistent_receipts_never_admit(self):
        from scripts.scale_test.receipt_bridge import refuse_mutations
        self.assertEqual(refuse_mutations(trial("a"), capacity._trial), 70)
        for path,val in [
            ("parked_restart.active", True), ("parked_restart.signing_keys_loaded", True),
            ("parked_restart.tip", "stale"), ("parked_restart.start_to_visible_ms", 100001),
            ("parked_restart.proof_count", 515), ("parked_restart.unchanged_journals", 0),
            ("duty_audit.counts.performed_duties", 1577), ("duty_audit.counts.scheduled_duties", 1577),
            ("duty_audit.handoff.disjoint", False), ("duty_audit.queued_17_test", [198,199]),
            ("duty_audit.observed_heights", list(range(200,516))),
            ("duty_audit.key_events", [[517, "other"]]), ("duty_audit.exit_events", [[518,"other"]]),
            ("metrics.duty_resource_cost.first_ms", 899), ("metrics.duty_resource_cost.peak_ms", 101001),
            ("metrics.duty_resource_cost.driver_and_launcher.pss_kib_at_combined_peak", 99999),
            ("metrics.duty_resource_cost.operators.processes", 99), ("metrics.shared_pool_bytes", 335544319),
            ("metrics.same_subsets_legacy_bytes", 335544320), ("metrics.duty_resource_cost.last_ms", 101501),
        ]:
            candidate = trial("second")
            row = candidate
            *parts, key = path.split(".")
            for part in parts:
                row = row[part]
            row[key] = val
            with self.subTest(path=path):
                self.assertFalse(evaluate([host("a",0,1)], [trial("first"),candidate])["capacity_pass"])
