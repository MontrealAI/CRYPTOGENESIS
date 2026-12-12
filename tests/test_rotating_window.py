"""TEST duty attribution, cohort continuity and independently pinned cuts."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from cryptogenesis import codec, history, ledger, wallet, validator_registry_governance as registry
from qualification import rotating_site_replay as replay, rotating_window as window
from qualification.unified_network import StandardCrypto


def chain(name, rows, active=(), height=1):
    reservations = {role: {"exited": False, "key_fingerprints": keys} for role, keys in rows.items()}
    return SimpleNamespace(chain_id=name, height=height,
                           _state={registry.FIELD: reservations, "validators": dict.fromkeys(active)})


def proof(parent, role, *, included=False):
    phase = "application_certificate" if included else "prevote"
    return {"chain_id": parent.chain_id, "height": parent.height + 1,
            "validator": role, "proof_sha256": {phase: "a" * 64}}


class DutyWindowTests(TestCase):
    def test_churn_rekeys_and_identical_local_names(self):
        audit = window.DutyWindow()
        a = chain("a", {"r": (1, 2), "exit": (3, 4)}, ("r", "exit"))
        b = chain("b", {"r": (5, 6), "parked": (7, 8)}, ("r",))
        audit.cut("opening", [a, b])
        audit.schedule(a)
        audit.duty(proof(a, "r", included=True))
        audit.duty(proof(a, "exit"))
        audit.schedule(b)
        audit.duty(proof(b, "r"))
        a = chain("a", {"r": (9, 10), "new": (11, 12)}, ("new", "r"), height=2)
        audit.schedule(a)
        audit.duty(proof(a, "new"))
        audit.duty(proof(a, "r", included=True))
        audit.cut("isolated", [a, b])
        result = audit.report()
        self.assertEqual(4, result["performed"])
        self.assertEqual(1, result["certificate_included"])
        self.assertEqual(5, result["verified_role_blocks"])
        self.assertEqual(2, result["certificate_role_blocks"])
        self.assertEqual(3, result["eligible_throughout"])
        self.assertEqual(2, result["performers_eligible_throughout"])
        self.assertEqual(1, result["unassigned_eligible_throughout"])
        self.assertIsNone(result["common_window_active_count"])
        self.assertFalse(result["live_concurrency_verified"])
        self.assertEqual({"a", "b"}, set(result["transcript_sha256_by_chain"]))

    def test_duplicate_credential_in_one_family_is_refused_even_on_standby(self):
        audit = window.DutyWindow()
        with self.assertRaisesRegex(ValueError, "shared across"):
            audit.cut("opening", [chain("a", {"x": (1, 2)}), chain("b", {"y": (3, 1)})])

    def test_stale_duplicate_or_unassigned_duty_is_refused(self):
        audit = window.DutyWindow()
        a = chain("a", {"x": (1, 2), "y": (3, 4)}, ("x",))
        audit.schedule(a)
        audit.duty(proof(a, "x"))
        for row in (proof(a, "x"), proof(a, "y"), {**proof(a, "x"), "height": 3}):
            with self.assertRaisesRegex(ValueError, "assignment"):
                audit.duty(row)

    def test_sequential_or_zero_duration_observations_are_refused(self):
        row = {"opening": (1, 2), "isolated": (5, 6), "terminal": (8, 9)}
        for start in (5, 6):
            later = {**row, "opening": (4, start), "isolated": (7, 8)}
            with self.assertRaisesRegex(ValueError, "positive common"):
                window._interval([row, later])
        with self.assertRaisesRegex(ValueError, "terminal predates"):
            window._interval([row, {**row, "isolated": (6, 9), "terminal": (10, 11)}])

    def test_archived_control_is_never_a_witnessed_window(self):
        path = Path(__file__).parent / "fixtures/rotating-site-cuts-48868247153.json"
        pin = "e8676fbc3767924c3d66a552a08f240c7b0778920a3eadf59fb324fcc2982b6e"
        self.assertEqual(2, len(replay.read_cuts(path, pin, require_witnesses=False)))
        with self.assertRaisesRegex(ValueError, "domain 1"):
            replay.read_cuts(path, pin, require_witnesses=True)


class BoundaryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = StandardCrypto()
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.root = Path(scratch.name)
        cls.cuts = []
        cls.plan = {"schema": "sovereign.rotating-test-window.v1", "domains": []}
        for slot in range(2):
            directory = cls.root / f"domain-{slot}"
            chain_id = codec.digest("TEST-chain", slot)
            keys = {name: wallet.new_keys(cls.backend, ledger.PQ_ONLY_ALGORITHMS) for name in ("a", "b")}
            policy = {"schema": history.POLICY, "chain_id": chain_id, "version": 1, "witness_threshold": 2,
                      "minimum_height": 1, "maximum_age_seconds": 10, "witnesses": {
                          name: {"threshold": 2, "keys": {f: pair.public_key for f, pair in pairs.items()}}
                          for name, pairs in keys.items()}}
            path = directory / "recovery-witness-policy.json"
            wallet.write_json(path, policy)
            cut = {"witness_policy_sha256": sha256(path.read_bytes()).hexdigest()}
            cls.cuts.append(cut)
            observations = {}
            cls.plan["domains"].append(observations)
            for height, phase in enumerate(window.PHASES, 1):
                cut[phase] = {"chain_id": chain_id, "height": height,
                              "block_id": codec.digest("TEST-block", [slot, height]),
                              "state_root": codec.digest("TEST-state", [slot, height])}
                instant = 10 * height + slot
                statement = {**cut[phase], "schema": history.STATEMENT, "policy_digest": history.policy_digest(policy),
                             "policy_version": 1, "issued_at": instant, "valid_until": instant + 10}
                bundle = history.assemble([history._sign(name, pairs, statement, policy, cls.backend)
                                           for name, pairs in keys.items()])
                path = directory / f"{phase}.json"
                wallet.write_json(path, bundle)
                observations[phase] = {"observed_at_unix": instant + 1,
                                       "bundle_sha256": sha256(path.read_bytes()).hexdigest()}

    def check(self, *, cuts=None, plan=None, pin=None):
        path = self.root / "observations.json"
        path.unlink(missing_ok=True)
        wallet.write_json(path, plan or self.plan)
        return window.boundaries(self.root, cuts or self.cuts, self.root,
                                 pin or sha256(path.read_bytes()).hexdigest(), 40, self.backend)

    def test_all_six_dual_family_boundaries_are_checked_at_retained_times(self):
        result = self.check()
        self.assertEqual(6, result["signed_cuts"])
        self.assertEqual(12, result["common_from_unix"])
        self.assertEqual(20, result["common_until_unix"])

    def test_retained_pin_bundle_and_checkpoint_must_match(self):
        with self.assertRaisesRegex(ValueError, "independent digest"):
            self.check(pin="0" * 64)
        plan = deepcopy(self.plan)
        plan["domains"][0]["isolated"]["bundle_sha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "independent digest"):
            self.check(plan=plan)
        cuts = deepcopy(self.cuts)
        cuts[0]["opening"]["state_root"] = cuts[0]["terminal"]["state_root"]
        with self.assertRaisesRegex(ValueError, "retained cut"):
            self.check(cuts=cuts)

    def test_missing_site_or_expired_checkpoint_is_refused(self):
        plan = deepcopy(self.plan)
        plan["domains"].pop()
        with self.assertRaisesRegex(ValueError, "missing signed"):
            self.check(plan=plan)
        plan = deepcopy(self.plan)
        plan["domains"][0]["opening"]["observed_at_unix"] = 20
        with self.assertRaisesRegex(ValueError, "expired"):
            self.check(plan=plan)
