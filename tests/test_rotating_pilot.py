"""Structural tests of the public pilot reader. No live-site or witness acceptance."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import codec, wallet
from cryptogenesis.research_storage import sha256
from qualification import rotating_pilot as pilot
from scripts.scale_test import site_preflight as site


def digest(name):
    return sha256(name.encode())


def pair(name):
    return {family: f"{name}_{family}" for family in pilot.PQ_ONLY_ALGORITHMS}


def role(name, site):
    return {"site": site, "identity_sha256": digest(name), "key_fingerprints": sorted(
        codec.digest("test-fingerprint", [name, family]) for family in pilot.PQ_ONLY_ALGORITHMS)}


def put(path, value):
    wallet.write_json(path, value, replace=True)
    return sha256(path.read_bytes())


def plan():
    sites = {name: {"administrator": f"admin-{name}", "operator_group": f"operator-{name}",
                    "exclusive_custody_sha256": digest(f"custody-{name}"), "enrollment_sha256": digest(name),
                    "public_keys": pair(name)} for name in ("east", "west")}
    return {"schema": pilot.INTAKE, "campaign": "unit-test", "source": "a" * 40, "tree": "b" * 40,
            "accepted_at": 100, "valid_until": 200, "sites": sites, "outage_site": "west",
            "witness_administrator": "observer", "witness_group": "observers", "domains": [{}, {}]}


class IntakeTests(TestCase):
    def setUp(self):
        self.plan = plan()
        self.backend = SimpleNamespace(validate_public_key=lambda *_: True)

    def test_external_pins_required_before_any_enrollment(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            put(path / "intake.json", self.plan)
            with self.assertRaisesRegex(ValueError, "independent digest"):
                pilot.preflight(path, digest("different"))

    def test_loss_must_leave_a_possible_quorum_on_every_domain(self):
        def roster(east, west):
            return {i: {"site": "east" if i < east else "west"} for i in range(east + west)}

        # The whole-site recovery layout may resume later, but cannot certify
        # anything on the lost chain during the common observation window.
        for slot in (0, 1):
            rows = [roster(49, 0), roster(49, 0)]
            rows[slot] = roster(0, 49)
            with self.subTest(slot=slot), self.assertRaisesRegex(ValueError, f"domain {slot} cannot certify"):
                site._pilot_topology(self.plan, rows)
        with self.assertRaisesRegex(ValueError, "domain 1 cannot certify"):
            site._pilot_topology(self.plan, [roster(6, 2), roster(2, 6)])
        with self.assertRaisesRegex(ValueError, "founding committee"):
            site._pilot_topology(self.plan, [roster(3, 0), roster(6, 2)])
        with self.assertRaisesRegex(ValueError, "no shared domain"):
            site._pilot_topology(self.plan, [roster(4, 3), roster(4, 3)])
        # Necessary only. A five-seat committee still needs four actual votes.
        site._pilot_topology(self.plan, [roster(3, 5), roster(4, 0)])

    def test_administration_and_operator_diversity_cannot_be_split_across_chains(self):
        self.plan["sites"]["third"] = dict(administrator="admin-east", operator_group="operator-west")
        strands = [{i: {"site": s if i < 4 else "third"} for i in range(8)} for s in ("east", "west")]
        with self.assertRaisesRegex(ValueError, "no shared domain"):
            site._pilot_topology(self.plan, strands)

    def test_overlap_in_either_administration_or_operator_refused(self):
        for field in ("administrator", "operator_group", "public_keys", "exclusive_custody_sha256"):
            changed = deepcopy(self.plan)
            changed["sites"]["east"][field] = changed["sites"]["west"][field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                pilot._scope(changed, 150, self.backend)
        self.plan["witness_administrator"] = "operator-west"
        with self.assertRaisesRegex(ValueError, "witness administration"):
            pilot._scope(self.plan, 150, self.backend)

    def test_expired_and_future_enrollment_refused(self):
        self.assertEqual(4, len(pilot._scope(self.plan, 150, self.backend)))
        for now in (99, 200):
            with self.subTest(now=now), self.assertRaises(ValueError):
                pilot._scope(self.plan, now, self.backend)

    def test_identity_or_partial_key_reuse_across_pools_refused(self):
        east = role("a", "east")
        for field in ("identity_sha256", "key_fingerprints"):
            identities, keys = set(), set()
            pilot._roster({"shared-name": east}, self.plan["sites"], identities, keys)
            west = role("b", "west")
            if field == "key_fingerprints":
                west[field] = sorted([west[field][0], east[field][1]])
            else:
                west[field] = east[field]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "shared|duplicate"):
                pilot._roster({"other-name": west}, self.plan["sites"], identities, keys)

    def test_journey_approvals_do_not_transfer_between_stages_or_campaigns(self):
        intake = pilot.approval_message(pilot.INTAKE, digest("intake"))
        result = pilot.approval_message(pilot.EVIDENCE, digest("intake"), digest("report"))
        other = pilot.approval_message(pilot.EVIDENCE, digest("other"), digest("report"))
        self.assertEqual(3, len({intake, result, other}))
        with self.assertRaises(ValueError):
            pilot.approval_message(pilot.EVIDENCE, digest("intake"))

    def test_unsigned_or_partial_approval_is_refused(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            sites = self.plan["sites"]
            receipt = {"sites": {name: pair("unsigned") for name in sites}, "witnesses": []}
            put(directory / "approvals.json", receipt)
            with self.assertRaisesRegex(ValueError, "invalid site acceptance"):
                pilot._approvals(directory, sites, [{}], b"unapproved", pilot.StandardCrypto())
            with self.assertRaisesRegex(ValueError, "missing witness"):
                pilot._approvals(directory, sites, [{}], b"fixture", SimpleNamespace(verify=lambda *_: True))
            del receipt["sites"]["west"]
            put(directory / "approvals.json", receipt)
            with self.assertRaisesRegex(ValueError, "site approvals"):
                pilot._approvals(directory, sites, [{}], b"unapproved", self.backend)


class RecoveryTests(TestCase):
    def setUp(self):
        self.cuts = [{"opening": {"height": 4}, "isolated": {"height": 11}}] * 2
        self.data = {"schema": pilot.EVIDENCE, "intake_sha256": digest("intake"),
                     "cuts_sha256": digest("cuts"), "observations_sha256": digest("observations"),
                     "outage": {"site": "west", "lost_at": 120, "returned_at": 140,
                                "heights": [{"first": 5, "last": 8}, {"first": 6, "last": 10}]},
                     "restore": {"slot": 0, "scheduled_backup_sha256": digest("backup"),
                                 "witnessed_restore_sha256": digest("restore"),
                                 "public_history_sha256": digest("history"), "backup_at": 115, "restored_at": 131},
                     "site_loss_sha256": digest("loss"), "reconnection_sha256": digest("return")}

    def test_outage_cannot_be_vacuous_reversed_or_substituted(self):
        pilot._outage(self.data, plan(), self.cuts, 150)
        for changed in ({"site": "east"}, {"lost_at": 140}, {"returned_at": 120},
                        {"heights": []}, {"heights": [{"first": 5, "last": 4}] * 2}):
            report = deepcopy(self.data)
            report["outage"].update(changed)
            with self.subTest(change=changed), self.assertRaises(ValueError):
                pilot._outage(report, plan(), self.cuts, 150)

    def test_backup_before_loss_and_separate_restore_evidence_required(self):
        for changed in ({"restored_at": 119}, {"restored_at": 141}, {"backup_at": 120},
                        {"scheduled_backup_sha256": digest("restore")}, {"witnessed_restore_sha256": "0" * 64}):
            report = deepcopy(self.data)
            report["restore"].update(changed)
            with self.subTest(change=changed), self.assertRaises(ValueError):
                pilot._outage(report, plan(), self.cuts, 150)

    def test_live_archive_cannot_be_its_own_restore(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "domain-0").mkdir()
            try:
                (path / "restored").symlink_to(path / "domain-0", target_is_directory=True)
            except OSError:
                self.skipTest("directory symlinks are unavailable")
            with self.assertRaisesRegex(ValueError, "reuse the live archive"):
                pilot._restore(path, path, self.data["restore"], {})

    def test_duties_on_lost_site_refused_and_missed_signer_not_counted_as_recovered(self):
        roster = {"r": role("a", "west")}
        observer = pilot._PilotAudit(plan(), [roster], self.data["outage"])
        parent = SimpleNamespace(height=4, _state={"validators": {"r": {}}})
        advanced = SimpleNamespace(height=5, tip="test")
        with patch.object(pilot.duties, "_duties", return_value=[{"validator": "r"}]):
            with self.assertRaisesRegex(ValueError, "lost site performed"):
                observer(0, parent, advanced, {}, "isolated")
        observer.enrolled.add((0, "r"))
        observer.before.add((0, "r"))
        observer.after.add((0, "different"))
        with self.assertRaisesRegex(ValueError, "returning duty performer"):
            observer.finish({}, 0)

    def test_concurrent_site_labels_cannot_replace_same_chain_lifecycle(self):
        roster = {"ae": role("a", "east"), "aw": role("b", "west")}
        audit = pilot._PilotAudit(plan(), [roster], self.data["outage"])
        audit.enrolled.update({(0, "ae"), (0, "aw")})
        for stage in (audit.before, audit.absent, audit.after):
            stage.add((0, "aw"))
        audit.performing_sites[0].update({"east", "west"})
        result = {"domains": [{"slot": 0, "retirements": 1, "disjoint_handoffs_spanned_by_settlement": [8]}]}
        with self.assertRaisesRegex(ValueError, "same-chain"):
            audit.finish(result, 0)
        audit.activated.add(0)
        audit.departed.add(0)
        self.assertEqual(0, audit.finish(result, 0))
        self.assertFalse(pilot.SCOPE["scale_authorized"])
        self.assertFalse(pilot.SCOPE["physical_independence_verified"])

    def test_historical_8_plus_5_cuts_cannot_enter_live_pilot(self):
        fixture = Path(__file__).parent / "fixtures/rotating-site-cuts-48868247153.json"
        with self.assertRaisesRegex(ValueError, "domain 1"):
            pilot.replay.read_cuts(fixture, "e8676fbc3767924c3d66a552a08f240c7b0778920a3eadf59fb324fcc2982b6e",
                                   require_witnesses=True)


class SignedPilotIntake(TestCase):
    """Only synthetic identities, ephemeral signing keys, no operational or site credit."""

    def test_real_dual_family_site_and_witness_intake_rejects_substitution(self):
        with TemporaryDirectory() as root:
            directory = Path(root)
            material = plan()
            crypto = pilot.StandardCrypto()

            def identities(names):
                return {name: wallet.new_keys(crypto, pilot.PQ_ONLY_ALGORITHMS) for name in names}

            def public(keys):
                return {k: v.public_key for k, v in keys.items()}

            def approvals(keys, message):
                return {name: wallet.sign_message(crypto, pair, message) for name, pair in keys.items()}

            sites = identities(material["sites"])
            for name, keys in sites.items():
                material["sites"][name]["public_keys"] = public(keys)
            quorums = []
            for slot, domain in enumerate(material["domains"]):
                folder = directory / f"domain-{slot}"
                folder.mkdir()
                keys = identities(["watch-a", "watch-b"])
                quorums.append(keys)
                chain_id = codec.digest("synthetic-domain", slot)
                policy = dict(schema=pilot.history.POLICY, chain_id=chain_id, version=1, minimum_height=1,
                              maximum_age_seconds=60, witness_threshold=2,
                              witnesses={name: dict(threshold=2, keys=public(pair)) for name, pair in keys.items()})
                roster = {f"v-{i}": role(f"synthetic-{slot}-{i}", "east" if i % 2 else "west")
                          for i in range(5)}
                domain.update(chain_id=chain_id, roster_sha256=put(folder/"roster.json", roster),
                              witness_policy_sha256=put(folder/"policy.json", policy))
            pin = put(directory/"intake.json", material)
            msg = pilot.approval_message(pilot.INTAKE, pin)
            signatures = dict(sites=approvals(sites, msg), witnesses=[approvals(q, msg) for q in quorums])
            put(directory/"approvals.json", signatures)
            with patch.object(pilot, "time", return_value=150):
                receipt = pilot.preflight(directory, pin)
                self.assertEqual((receipt["sites"], receipt["domains"], receipt["enrolled"]), (2, 2, 10))
                self.assertTrue(receipt["intake_signatures_verified"])
                self.assertFalse(receipt["rehearsal_completed"] or receipt["physical_independence_verified"]
                                 or receipt["scale_authorized"] or receipt["live_concurrency_verified"])
                with self.assertRaisesRegex(ValueError, "cannot certify"):
                    site.pilot_intake(directory, pin)
                signatures["witnesses"].reverse()
                put(directory/"approvals.json", signatures)
                with self.assertRaisesRegex(ValueError, "witness signature"):
                    pilot.preflight(directory, pin)
                with self.assertRaisesRegex(ValueError, "cannot authenticate"):
                    site.pilot_intake(directory, pin)
                signatures["witnesses"].reverse()
                put(directory/"approvals.json", signatures)
                material["valid_until"] += 1
                rehashed = put(directory/"intake.json", material)
                with self.assertRaisesRegex(ValueError, "site acceptance"):
                    pilot.preflight(directory, rehashed)
                for slot, domain in enumerate(material["domains"]):
                    roster = {f"v-{i}": role(f"mixed-{slot}-{i}", "west" if i == 0 else "east")
                              for i in range(9)}
                    domain["roster_sha256"] = put(directory/f"domain-{slot}"/"roster.json", roster)
                pin = put(directory/"intake.json", material)
                message = pilot.approval_message(pilot.INTAKE, pin)
                put(directory/"approvals.json", dict(sites=approvals(sites, message),
                                                     witnesses=[approvals(q, message) for q in quorums]))
                checked = site.pilot_intake(directory, pin)
                self.assertTrue(checked["intake_signatures_verified"] and checked["minimum_topology_met"])
                for field in ("launch_authorized", "rehearsal_completed", "scheduled_quorums_verified",
                              "physical_independence_verified", "scale_authorized", "production_authorized"):
                    self.assertIs(checked[field], False)
                with self.assertRaisesRegex(ValueError, "cannot authenticate"):
                    site.pilot_intake(directory, rehashed)
