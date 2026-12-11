"""Exercise evidence bindings with synthetic records and no running validators."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis.codec import canonical
from qualification import validator_population_evidence as population


def dual(hex_digit):
    return f"{hex_digit * 96}:{hex_digit * 96}"


def fingerprint(domain, number):
    return sha256(f"{domain}-{number}".encode("ascii")).hexdigest()


class PopulationEvidenceTests(TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.plan_path, self.result_path, self.stream_path = (root / name for name in ("plan", "result", "active"))
        chain = dual("1")
        self.plan = {
            "schema": population.PLAN,
            "scope": {"network": "TEST", "campaign": "fixture", "source": "a" * 40,
                      "tree": "b" * 40, "chain_id": chain, "execution_profile": dual("6"), "release": None},
            "window": {"plan_at_ms": 100, "campaign_start_ms": 1000, "active_from_ms": 1200,
                       "active_through_ms": 2200, "campaign_end_ms": 3000, "max_gap_ms": 250},
            "limits": {"active_validators": 10000, "sites": 2, "operator_groups": 2,
                       "administrative_domains": 2, "max_active_per_committee": 100,
                       "minimum_settlement_milli_tps": 10000, "minimum_committee_epochs": 2,
                       **{metric: 10_000_000 for metric in population.METRIC_LIMITS},
                       "p95_finality_ms": 100, "p99_finality_ms": 200, "recovery_ms": 8000},
            "funding_review_sha256": "c" * 64, "observer_policy_sha256": "d" * 64,
            "lifecycle_targets": {"fault_domain": "zone-0", "provider_group": "provider-1", "validator": "validator-0"},
        }
        self.report = {
            "schema": population.RESULT, "scope": dict(self.plan["scope"]), "recorded_at_ms": 3001,
            "observer_policy_sha256": self.plan["observer_policy_sha256"],
            "first": {"chain_id": chain, "height": 1, "block_id": dual("2"), "state_root": dual("3")},
            "current": {"chain_id": chain, "height": 10, "block_id": dual("4"), "state_root": dual("5")},
            "active_roster": {"height": 9, "epoch": 3, "registry_root": dual("7")},
            "lifecycle": {"admit": 3, "retire": 5, "replace": 6, "held_at": 7, "resumed_at": 8},
            "metrics": {**{metric: 8000 for metric in population.METRIC_LIMITS},
                        "certified_settlements": 20, "p95_finality_ms": 95, "p99_finality_ms": 190,
                        "recovery_ms": 6000},
            "evidence": {name: fingerprint("evidence", name) for name in population.INDEPENDENT_INPUTS},
            "registered_identities": 15000, "enrolled_validators": 11000,
        }
        self.report["evidence"].update(funding=self.plan["funding_review_sha256"], commissioning=None)
        evidence = self.report["evidence"]
        self.report["lifecycle_observations"] = {
            "partition": {"observed_at_ms": 1020, "height": 5, "fault_domain": "zone-0"},
            "provider_loss": {"observed_at_ms": 1030, "height": 6, "provider_group": "provider-1"},
            "resumption": {"observed_at_ms": 1080, "height": 8, "partition_sha256": evidence["partition"],
                           "provider_loss_sha256": evidence["provider_loss"]},
            "credential_rotation": {
                "observed_at_ms": 1100, "height": 9, "validator": "validator-0",
                "previous_credentials": {name: fingerprint(name + "-previous", 0)
                                         for name in population.PQ_ONLY_ALGORITHMS},
                "current_credentials": {name: fingerprint(name, 0) for name in population.PQ_ONLY_ALGORITHMS},
            },
        }

    def row(self, idx):
        host = idx % 8
        return {
            "validator": f"validator-{idx}", "instance_sha256": fingerprint("instance", idx),
            "chain_id": self.plan["scope"]["chain_id"],
            "credentials": {name: fingerprint(name, idx) for name in population.PQ_ONLY_ALGORITHMS},
            "host_sha256": fingerprint("host", host), "site": f"site-{host % 3}",
            "fault_domain": f"zone-{host % 4}", "provider_group": f"provider-{host % 2}",
            "operator": f"operator-{idx % 7}", "administrator": f"admin-{idx % 5}",
            "committee": f"committee-{idx // 100}", "first_ms": 1150, "last_ms": 2300,
            "committee_epoch": idx // 100 % 2 + 1, "participation_height": 9 + idx // 100 % 2,
            "roster": dict(self.report["active_roster"]),
            "max_gap_ms": 200, "participation_sha256": fingerprint("participation", idx),
        }

    def receipts(self, rows):
        stream_hash = sha256()
        with self.stream_path.open("wb") as stream:
            for row in rows:
                raw = canonical(row) + b"\n"
                stream.write(raw)
                stream_hash.update(raw)
        plan = canonical(self.plan)
        self.plan_path.write_bytes(plan)
        self.report["plan_sha256"] = plan_sha = sha256(plan).hexdigest()
        self.report["observations_sha256"] = stream_hash.hexdigest()
        report = canonical(self.report)
        self.result_path.write_bytes(report)
        return self.plan_path, plan_sha, self.result_path, sha256(report).hexdigest(), self.stream_path

    def test_stream_scales_to_ten_thousand_distinct_rows_without_granting_acceptance(self):
        result = population.verify(*self.receipts(self.row(idx) for idx in range(10000)))
        self.assertEqual(result["observation_counts"], {
            "instances": 10000, "reported_host_count": 8, "reported_site_count": 3,
            "reported_fault_domain_count": 4, "reported_provider_group_count": 2,
            "reported_operator_count": 7, "reported_administrator_count": 5, "reported_committee_count": 100,
            "largest_reported_committee": 100, "reported_committee_epoch_count": 2,
        })
        self.assertEqual(result["schema"], population.READBACK)
        self.assertEqual(result["reported_lifecycle_receipts"],
                         {name: self.report["evidence"][name] for name in population.RESILIENCE_EVENTS})
        self.assertEqual(result["reported_registered_identities"], 15000)
        self.assertEqual(result["reported_enrolled_validators"], 11000)
        for name in ("production_authorized", "physical_independence_verified",
                     "certificate_participation_verified", "lifecycle_observations_verified",
                     "independent_acceptance_verified"):
            self.assertFalse(result[name])

    def test_existing_forty_nine_role_scope_cannot_satisfy_the_floor(self):
        args = self.receipts(self.row(idx) for idx in range(49))
        with self.assertRaisesRegex(ValueError, "insufficient simultaneous active observations"):
            population.verify(*args)

    def test_roles_with_reused_instance_or_signing_credential_are_refused(self):
        first = self.row(0)
        for changed in ({"instance_sha256": first["instance_sha256"]}, {"credentials": first["credentials"]},
                        {"validator": first["validator"]}):
            with self.subTest(changed=tuple(changed)):
                args = self.receipts([first, {**self.row(1), **changed}])
                with self.assertRaisesRegex(ValueError, "duplicate validator, live instance or signing credential"):
                    population.verify(*args)

    def test_distinct_subintervals_or_foreign_chain_do_not_count_as_active(self):
        for changed, expected in (({"first_ms": 1400}, "active observation start"),
                                  ({"last_ms": 1400}, "active observation end"),
                                  ({"max_gap_ms": 300}, "active observation gap"),
                                  ({"chain_id": dual("9")}, "different chain"),
                                  ({"roster": {**self.report["active_roster"], "epoch": 2}}, "different roster or epoch")):
            with self.subTest(changed=tuple(changed)):
                with self.assertRaisesRegex(ValueError, expected):
                    population.verify(*self.receipts([{**self.row(0), **changed}]))

    def test_predeclared_committee_and_throughput_bounds_are_applied(self):
        self.plan["limits"]["max_active_per_committee"] = 1
        with self.assertRaisesRegex(ValueError, "observed committee exceeds"):
            population.verify(*self.receipts([self.row(0), self.row(1)]))
        self.report["metrics"]["certified_settlements"] = 1
        with self.assertRaisesRegex(ValueError, "measured settlement throughput"):
            population.verify(*self.receipts([]))

    def test_pinned_observed_policy_funding_and_real_sov_scope_are_independent(self):
        self.report["observer_policy_sha256"] = "8" * 64
        with self.assertRaisesRegex(ValueError, "substituted the separately enrolled observer policy"):
            population.verify(*self.receipts([]))
        self.report["observer_policy_sha256"] = self.plan["observer_policy_sha256"]
        self.report["evidence"]["funding"] = "8" * 64
        with self.assertRaisesRegex(ValueError, "substituted the reviewed funding"):
            population.verify(*self.receipts([]))
        self.report["evidence"]["funding"] = self.plan["funding_review_sha256"]
        self.report["evidence"]["commissioning"] = "8" * 64
        with self.assertRaisesRegex(ValueError, "valueless result cannot present a commissioning receipt"):
            population.verify(*self.receipts([]))
        self.report["scope"]["network"] = "SOV"
        with self.assertRaisesRegex(ValueError, "do not match"):
            population.verify(*self.receipts([]))

    def test_real_sov_scope_cannot_reuse_a_legacy_tag_or_a_test_only_receipt(self):
        scope = self.plan["scope"]
        scope.update(network="SOV", release={"tag": "sovereign-v1.0.0", "id": 42,
                     "manifest_sha256": "e" * 64, "protected_case_sha256": "f" * 64})
        self.report["scope"] = dict(scope)
        with self.assertRaisesRegex(ValueError, "separately versioned successor"):
            population.verify(*self.receipts([]))
        scope["release"]["tag"] = "sovereign-v8.17.23"
        with self.assertRaisesRegex(ValueError, "independent production commissioning receipt"):
            population.verify(*self.receipts([]))

    def test_stream_and_report_must_match_retained_out_of_band_digests(self):
        args = self.receipts([self.row(0)])
        self.stream_path.write_bytes(canonical(self.row(1)) + b"\n")
        with self.assertRaisesRegex(ValueError, "stream differs from its retained digest"):
            population.verify(*args)
        self.result_path.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "qualification observations differs from its retained digest"):
            population.verify(*args)

    def test_prelaunch_scope_requires_distinct_lifecycle_and_measured_resources(self):
        for network in ("TEST", "SOV-REHEARSAL"):
            with self.subTest(network=network):
                self.plan["scope"]["network"] = self.report["scope"]["network"] = network
                original = self.report["evidence"]["independent_lifecycle_rehearsal"]
                self.report["evidence"]["independent_lifecycle_rehearsal"] = self.report["evidence"]["same_chain_lifecycle"]
                with self.assertRaisesRegex(ValueError, "must have its own retained record"):
                    population.verify(*self.receipts([]))
                self.report["evidence"]["independent_lifecycle_rehearsal"] = original
                self.report["metrics"]["maximum_certificate_bytes"] = 10_000_001
                with self.assertRaisesRegex(ValueError, "maximum_certificate_bytes"):
                    population.verify(*self.receipts([]))
                self.report["metrics"]["maximum_certificate_bytes"] = 8_000

    def test_single_observed_committee_epoch_does_not_demonstrate_rotation(self):
        self.plan["limits"]["minimum_committee_epochs"] = 3
        with self.assertRaisesRegex(ValueError, "do not cover the planned rotations"):
            population.verify(*self.receipts(self.row(idx) for idx in range(10000)))

    def test_v1_records_are_not_reinterpreted_as_v2_lifecycle_evidence(self):
        self.plan["schema"] = "sovereign.validator-population-plan.v1"
        with self.assertRaisesRegex(ValueError, "unsupported population plan"):
            population.verify(*self.receipts([]))
        self.plan["schema"] = population.PLAN
        self.report["schema"] = "sovereign.validator-population-observations.v1"
        with self.assertRaisesRegex(ValueError, "unsupported population observations"):
            population.verify(*self.receipts([]))

    def test_repeated_host_is_counted_once_and_cannot_change_physical_placement(self):
        first = self.row(0)
        for attribute, value in (("site", "other-site"), ("fault_domain", "another-zone"),
                                 ("provider_group", "other-provider")):
            with self.subTest(attribute=attribute):
                second = {**self.row(8), attribute: value}
                with self.assertRaisesRegex(ValueError, "one reported host has conflicting"):
                    population.verify(*self.receipts([first, second]))

    def test_partition_provider_and_resumption_observations_bind_distinct_receipts(self):
        evidence = self.report["evidence"]
        observations = self.report["lifecycle_observations"]
        partition = evidence["partition"]
        for duplicate in (evidence["provider_loss"], evidence["same_chain_lifecycle"]):
            evidence["partition"] = duplicate
            with self.assertRaisesRegex(ValueError, "require distinct retained receipts"):
                population.verify(*self.receipts([]))
        evidence["partition"] = partition
        observations["resumption"]["partition_sha256"] = evidence["provider_loss"]
        with self.assertRaisesRegex(ValueError, "resumption differs from the retained partition receipt"):
            population.verify(*self.receipts([]))
        observations["resumption"]["partition_sha256"] = partition
        observations["resumption"]["observed_at_ms"] = observations["provider_loss"]["observed_at_ms"]
        with self.assertRaisesRegex(ValueError, "does not follow the observed provider_loss"):
            population.verify(*self.receipts([]))

    def test_reports_cannot_substitute_a_planned_outage_target(self):
        for event, field in (("partition", "fault_domain"), ("provider_loss", "provider_group")):
            with self.subTest(event=event):
                observation = self.report["lifecycle_observations"][event]
                original = observation[field]
                observation[field] = "different-target"
                with self.assertRaisesRegex(ValueError, "differs from its predeclared target"):
                    population.verify(*self.receipts([]))
                observation[field] = original

    def test_credential_rotation_must_match_active_keys_and_exclude_retired_fingerprints(self):
        rotation = self.report["lifecycle_observations"]["credential_rotation"]
        first = self.row(0)
        old = rotation["previous_credentials"]
        with self.assertRaisesRegex(ValueError, "retired signer credential"):
            population.verify(*self.receipts([{**first, "credentials": old}]))
        different = {**first, "credentials": self.row(1)["credentials"]}
        with self.assertRaisesRegex(ValueError, "different post-rotation credential pair"):
            population.verify(*self.receipts([different]))
        rotation["previous_credentials"] = rotation["current_credentials"]
        with self.assertRaisesRegex(ValueError, "did not retire a signer credential"):
            population.verify(*self.receipts([first]))
