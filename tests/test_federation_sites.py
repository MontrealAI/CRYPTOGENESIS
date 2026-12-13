"""Synthetic, local-only admission controls. No operator, witness or launch authority."""
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from cryptogenesis import wallet
from scripts.scale_test import federation_stage as stage, site_preflight as site
from tests.test_federation_capacity import host, trial
from tests.test_federation_ladder import pilot_result


fp = stage.cap.fingerprint


class SiteChecks(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.profile = stage.Profile(2)
        self.pilot = pilot_result()
        self.trials = [trial("one"), trial("two")]
        self.hosts = [dict(host(f"host-{i}", i), pool_count=2, run_id="offline-receipt",
                           measured_at_ms=900, reserved_from_ms=970, reserved_until_ms=7001,
                           measurement_valid_until_ms=3000, site_acceptance_sha256=fp(["site", i]),
                           exclusive_custody_sha256=fp(["custody", i])) for i in range(2)]
        self.plan = dict(network="TEST", incremental_spend_cents=0, existing_authorized=True, run_id="offline-receipt",
                         same_installed_build_verified=True, exclusive_custody_confirmed=True,
                         source="a"*40, tree="b"*40, valid_from_ms=1000, expires_ms=7000,
                         profile=asdict(self.profile), clock_uncertainty_ms=3,
                         wheel_sha256=fp("fixture-wheel"), provider_sha256=fp("fixture-provider"),
                         verified=dict(independent_pilot_accepted=True, trials=list(map(fp, self.trials)),
                                       deployment_sha256=fp("synthetic-stage"), deployment_approved=True,
                                       exclusive_stage=True))

    def admit(self):
        self.plan["verified"].update(hosts=list(map(fp, self.hosts)), pilot=fp(self.pilot))
        for name, value in (("admission", self.plan), ("pilot", self.pilot), ("hosts", self.hosts),
                            ("first-100", self.trials[0]), ("repeat-100", self.trials[1])):
            (self.base / (name + ".json")).write_text(json.dumps(value))
        pin = sha256((self.base / "admission.json").read_bytes()).hexdigest()
        with patch.object(stage, "source_identity", return_value=("a"*40, "b"*40)):
            return stage.admit(self.base, pin)[2]

    def test_full_file_admission_and_actual_start_time(self):
        checked = self.admit()
        self.assertEqual(checked["accepted_trial_count"], 2)
        self.assertEqual([row["reservation_sha256"] for row in checked["slots"]], list(map(fp, self.hosts)))
        site.fresh(self.plan, checked["slots"], 1003)
        for t in (1002, 2997, 7000):
            with self.subTest(t=t), self.assertRaises(ValueError):
                site.fresh(self.plan, checked["slots"], t)

    def test_one_host_with_twice_the_resources_cannot_supply_two_sites(self):
        self.hosts = [{**self.hosts[0], **host("shared", 0, 1)}]
        with self.assertRaisesRegex(ValueError, "two distinct reserved hosts"):
            self.admit()

    def test_reused_site_or_custody_receipt_is_not_independent(self):
        for field in ("site_acceptance_sha256", "exclusive_custody_sha256"):
            for prior in ("site_acceptance_sha256", "exclusive_custody_sha256"):
                original = self.hosts[1][field]
                self.hosts[1][field] = self.hosts[0][prior]
                with self.subTest(field=field, prior=prior), self.assertRaisesRegex(ValueError, "distinct site"):
                    self.admit()
                self.hosts[1][field] = original

    def test_approved_stage_and_no_duplicate_deployment(self):
        for field, value in (("deployment_sha256", "0"*64), ("exclusive_stage", False),
                             ("deployment_approved", False)):
            old = self.plan["verified"][field]
            self.plan["verified"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.admit()
            self.plan["verified"][field] = old

    def test_authenticated_but_insufficient_slot(self):
        second = self.hosts[1]
        for field, value in (("run_id", "other-campaign"), ("reserved_until_ms", 6999),
                             ("measurement_valid_until_ms", 1000), ("reserved", False),
                             ("site_acceptance_sha256", ""), ("exclusive_custody_sha256", None),
                             ("exclusive_custody_sha256", second["site_acceptance_sha256"])):
            old = second[field]
            second[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.admit()
            second[field] = old

    def test_even_repinned_pilot_requires_loss_restore_and_lifecycle_output(self):
        for field in ("same_chain_lifecycle_slot", "intake_sha256", "evidence_sha256",
                      "restored_checkpoint", "operator_independence_requires_external_review"):
            self.pilot = pilot_result()
            self.pilot[field] = None
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.admit()
        self.pilot = pilot_result()
        self.pilot["replay"]["signed_observations"]["signed_cuts"] = 5
        with self.assertRaises(ValueError):
            self.admit()
        self.pilot = pilot_result()
        self.pilot["replay"]["domains"][0]["retirements"] = 0
        with self.assertRaises(ValueError):
            self.admit()

    def test_slot_commitments_are_immutable_and_private(self):
        slots = self.admit()["slots"]
        with patch.object(site.pool, "now", return_value=1050):
            def exchange(slot):
                return site.SiteExchange(self.base, self.plan, fp(self.plan), self.profile, slots, slot, self.base)
            owner = exchange(0)
            with self.assertRaises(FileExistsError):
                exchange(0)
            other = exchange(1)
            wallet.write_json(other.own / "enroll.json", dict(slot=1, value={}, admission_sha256=fp("different"),
                                                             allocation_sha256=fp(slots[1])))
            with self.assertRaisesRegex(ValueError, "mixed site"):
                owner.barrier("enroll.json", {})
            self.assertNotIn("host-0", (owner.own / "enroll.json").read_text())
            self.assertFalse((self.base / "site-ready.json").exists())

    def test_confirmation_requires_every_slot_on_same_view(self):
        manifest = dict(pools=[{}, {}], admission_sha256=fp(self.plan))
        good = [dict(slot=i, manifest_sha256=fp(manifest)) for i in range(2)]
        site.agreement(manifest, good)
        changed = deepcopy(manifest)
        changed["pools"][1]["different"] = True
        for confirmations in ([], good[:1], good[::-1], good[:1]*2,
                              [good[0], dict(good[1], manifest_sha256=fp(changed))]):
            with self.subTest(confirmations=confirmations), self.assertRaises(ValueError):
                site.agreement(manifest, confirmations)

    def test_witness_must_cover_real_isolation_and_return_before_decisions(self):
        paths = [self.base / f"pool-{i}" for i in range(2)]
        reports = [dict(opening={"height":1}, isolated={"height":3}, link_down_ms=90, link_up_ms=305)]*2
        event = dict(lost_ms=100, restored_ms=300, receipt_sha256=fp("observation"))
        for path in paths:
            wallet.write_json(path / "duty-coverage.json", dict(start_utc_ms=130, end_utc_ms=260,
                                                               common_synchronized=["one", "two"]))
            rows = [dict(height=i, observed_at_ms=t, submission_to_retention_ms=5,
                         runtimes={"one":{"pid":1}, "two":{"pid":2}})
                    for i, t in enumerate([75, 125, 250, 350], 1)]
            (path / "local-runtime-samples.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
        self.assertEqual(site.isolation({"link_event":event}, reports, paths, 5), [105,295])
        for bad in (None, {}, dict(event, lost_ms=111), dict(event, restored_ms=255),
                    dict(event, restored_ms=340), dict(event, receipt_sha256=None)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                site.isolation({"link_event":bad}, reports, paths, 5)
        rows[-1]["runtimes"]["two"]["pid"] = 3
        (paths[1] / "local-runtime-samples.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
        with self.assertRaisesRegex(ValueError, "wave"):
            site.isolation({"link_event":event}, reports, paths, 5)
