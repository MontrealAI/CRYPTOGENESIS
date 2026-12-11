"""Tests of single-coordinator TEST maintenance and enrollment."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import codec, guardian_test, ledger, wallet
from qualification import guardian_controller as gc


class ControllerTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args, cls.start, cls.bundle, report = gc._fixture()
        cls.sample = report(cls.start)
        cls.next_sample = report(cls.start + 1)
        cls.report = staticmethod(report)

    def open(self):
        return gc.Coordinator(self.root, *self.args, clock=lambda: self.now)

    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.now = self.start
        self.manager = self.open()

    def reserve(self, action="backup", role="seat-0", cost=20, sample=None):
        return self.manager.reserve(action, role, cost, self.bundle, sample or self.sample)["status"]

    def test_repeat_join_after_restart_preserves_pending_status(self):
        chain = self.args[0]
        keys = wallet.new_keys(chain.crypto, ledger.PQ_ONLY_ALGORITHMS)
        application = {"schema": guardian_test.IDENTITY_SCHEMA, "role": "guardian-01",
                       "policy": ledger.make_policy(keys.values()),
                       "checkpoint": {"height": chain.height, "tip": chain.tip, "chain_id": chain.chain_id},
                       "transport_csr": "-----BEGIN CERTIFICATE REQUEST-----\nTEST"}
        def submit():
            proof = wallet.sign_message(chain.crypto, keys,
                                        guardian_test.ENROLLMENT_DOMAIN + codec.canonical(application))
            return self.open().register({**application, "proof": proof})
        first = submit()
        self.assertFalse(first["signing_authorized"])
        self.assertEqual(first["status"], "pending")
        self.assertEqual(first, submit())
        application["transport_csr"] += "different"
        with self.assertRaisesRegex(ValueError, "changed"):
            submit()

    def test_quorum_loss_and_correlated_pause(self):
        unhealthy = self.report(self.start, ["seat-1", "seat-2", "seat-3"])
        self.assertEqual(self.reserve(role="seat-1", sample=unhealthy), "deferred_quorum")
        self.now += 1
        self.assertEqual(self.reserve(sample=self.next_sample), "reserved")
        self.assertEqual(self.reserve("other", "seat-2", 0, self.next_sample), "deferred_quorum")

    def test_dispatched_before_publication_and_uncertain_restart(self):
        self.assertEqual(self.reserve(), "reserved")
        original = wallet.write_json
        def ambiguous(*args, **kwargs):
            self.assertEqual(self.reserve(), "dispatched")
            original(*args, **kwargs)
            raise OSError("lost acknowledgement")
        with patch.object(wallet, "write_json", ambiguous):
            with self.assertRaisesRegex(OSError, "lost acknowledgement"):
                self.manager.refresh_backup("backup", self.bundle, self.sample)
        self.manager = self.open()
        self.assertEqual(self.reserve("other", "seat-2", 0), "deferred_quorum")
        self.assertEqual(self.manager.refresh_backup("backup", self.bundle, self.sample)["status"], "awaiting_readback")
        self.now += 1
        self.assertEqual(self.manager.refresh_backup("backup", self.bundle, self.next_sample)["status"], "completed")
        self.assertEqual(self.reserve("other", "seat-1", 20, self.next_sample), "unfunded")
        self.assertEqual(self.reserve("other", "seat-1", 10, self.next_sample), "reserved")
        self.assertEqual(len(list(self.root.glob("checkpoint-*.json"))), 1)

    def test_bad_checkpoint_or_modified_observation_and_stale_hold(self):
        wrong = {**self.bundle, "approvals": {}}
        self.assertEqual(self.manager.reserve("test", "seat-0", 10, wrong, self.sample)["status"], "unknown")
        wrong_health = {**self.sample, "approvals": {}}
        self.assertEqual(self.reserve(sample=wrong_health), "unknown")
        self.now += 31
        self.assertEqual(self.reserve(), "unknown")
        self.assertEqual(self.reserve(sample=self.report(self.now)), "reserved")
        self.now += 1
        self.assertEqual(self.reserve("other", sample=self.next_sample), "unknown")
        self.now += 500
        self.assertEqual(self.manager.refresh_backup("backup", self.bundle, self.sample)["status"], "unknown")
        self.assertFalse(list(self.root.glob("checkpoint-*.json")))

    def test_revoked_limits_and_wrong_scope(self):
        chain, limits, approvals, witness = self.args
        with self.assertRaises(ValueError):
            gc.Coordinator(self.root, chain, {**limits, "allowance": 101}, approvals, witness)
        with self.assertRaises(ValueError):
            gc.Coordinator(self.root, chain, limits, {}, witness)
        with self.assertRaises(ValueError):
            gc.Coordinator(self.root, chain, limits, approvals, {**witness, "minimum_height": 10})
        self.assertEqual(self.reserve(cost=31), "unfunded")
        self.assertEqual(self.reserve(cost=30), "reserved")
        with self.assertRaises(ValueError):
            self.reserve(cost=29)

    def test_parallel_reservations_and_duplicate_commit(self):
        def request(i):
            return self.open().reserve(f"task-{i}", f"seat-{i}", 20, self.bundle, self.sample)["status"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(request, (0, 1)))
        self.assertCountEqual(results, ["reserved", "deferred_quorum"])
        i = results.index("reserved")
        self.assertEqual(request(i), "reserved")

    def test_automated_copy_and_readback_after_restart(self):
        first = self.manager.checkpoint_tick("seat-1", 10, self.bundle, self.sample)
        self.assertEqual(first["status"], "dispatched")
        self.now += 1
        second = self.open().checkpoint_tick("seat-1", 10, self.bundle, self.next_sample)
        self.assertEqual(second["id"], first["id"])
        self.assertEqual(second["status"], "completed")
        with patch.object(wallet, "write_json", side_effect=AssertionError("duplicate dispatch")):
            self.assertEqual(second, self.open().checkpoint_tick("seat-1", 10, self.bundle, self.next_sample))

    def test_changed_checkpoint_copy_retains_reservation(self):
        self.assertEqual(self.reserve(), "reserved")
        self.manager.refresh_backup("backup", self.bundle, self.sample)
        wallet.write_json(self.root / "checkpoint-backup.json", {}, replace=True)
        self.now += 1
        result = self.manager.refresh_backup("backup", self.bundle, self.next_sample)
        self.assertEqual(result["status"], "awaiting_readback")
        self.assertEqual(self.reserve("other", "seat-3", 1, self.next_sample), "deferred_quorum")
