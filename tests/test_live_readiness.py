"""Operational readiness distinguishes a reachable checkpoint from execution authority."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from cryptogenesis import certified_time
from cryptogenesis.ledger import LedgerError
from qualification import live_readiness
from qualification.public_commerce import pins


class ReadinessProbeTests(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.now, self.elapsed, self.boot = 489, 99, "known boot"
        self.roster = [f"validator-{i}" for i in range(4)]
        self.head = SimpleNamespace(
            chain_id="retained chain", height=46, tip="retained tip", state_commitment=lambda: "retained root",
            state={"validators": dict.fromkeys(self.roster), "certified_time": {"timestamp": 460}},
            genesis={"native_asset": {"symbol": "TEST"},
                     "certified_time": {"anchor": 100, "max_clock_error": 2, "max_staleness": 5}},
            requires_certified_time=True, quorum=3,
        )
        self.parent = SimpleNamespace(height=45, chain_id=self.head.chain_id, validator_count=4)
        self.status = {name: {"pid": i + 1, "height": 46, "store_height": 46, "tip": self.head.tip, "active": True}
                       for i, name in enumerate(self.roster)}
        self.seals = {name: {"distinct": i} for i, name in enumerate(self.roster)}
        self.intake = {name: [] for name in self.roster}
        self.network = SimpleNamespace(
            ledger=self.head, root=Path(root), client=None,
            _read_status=lambda identity: self.status[identity],
            fetch=lambda identity, path: self.intake[identity] if path == "/transfer-intake" else self.seals[identity],
        )
        self.verifier = self.enterContext(patch.object(live_readiness, "verify_certified", return_value=self.head))
        self.clock = Mock(spec=certified_time.LiveClock)
        self.clock.observe.side_effect = lambda _: self.now
        self.stage = {
            "hold": "approval", "required_same_boot_elapsed_seconds": 86_400,
            "exclusive_cutoff_unix_seconds": 495, "eligible_attempt_unix_seconds": 499,
            "eligible_attempt_monotonic_ns": 100, "collection_boot_identity_sha256": self.boot,
        }
        self.probe = live_readiness.ReadinessProbe(
            self.parent, pins(self.head), self.stage, clock=self.clock,
            boot_identity=lambda: self.boot, monotonic_read=lambda: self.elapsed,
        )

    def test_readiness_before_deadline_requires_exact_seals_and_both_clock_floors(self):
        before = self.probe.observe(self.network)
        self.assertTrue(before["network_ready"] and before["clock_ready"] and before["observed_quorum_capacity"])
        self.assertFalse(before["temporally_eligible"] or before["preconditions_met"])
        self.assertEqual(self.verifier.call_count, 4)
        self.now = 499
        self.assertFalse(self.probe.observe(self.network)["temporally_eligible"])
        self.elapsed = 100
        ready = self.probe.observe(self.network)
        self.assertTrue(ready["preconditions_met"])
        self.assertFalse(ready["new_quorum_certificate_observed"] or ready["submits_economic_operations"])
        self.assertEqual(self.verifier.call_count, 4)

    def test_quorum_capacity_with_missing_peer_is_distinguished_from_full_readiness(self):
        self.status[self.roster[-1]] = None
        observed = self.probe.observe(self.network)
        self.assertTrue(observed["observed_quorum_capacity"])
        self.assertFalse(observed["network_ready"])
        self.assertEqual(observed["peers"][-1]["reason"], "current process status unavailable")
        self.status[self.roster[-2]]["pid"] = self.status[self.roster[0]]["pid"]
        self.assertFalse(self.probe.observe(self.network)["observed_quorum_capacity"])

    def test_wrong_head_missing_links_and_pending_intake_need_reconciliation(self):
        a, b, c, d = self.roster
        self.status[a]["store_height"] = 45
        self.seals[b] = None
        self.intake[c] = [{"existing_intent": True}]
        node = self.network.root / d
        node.mkdir()
        mailbox = node / live_readiness.SUBMISSION_REQUEST
        mailbox.symlink_to(node / "nonexistent")
        report = self.probe.observe(self.network)
        self.assertEqual(report["distinct_ready_processes"], 0)
        self.assertIn("durable signer", report["peers"][0]["reason"])
        self.assertIn("certificate unavailable", report["peers"][1]["reason"])
        self.assertTrue(all("outcome reconciliation" in peer["reason"] for peer in report["peers"][2:]))
        self.assertTrue(mailbox.is_symlink())

    def test_distinct_invalid_certificate_and_observed_concurrent_process_change(self):
        self.verifier.side_effect = [SimpleNamespace(**{**vars(self.head), "tip": "wrong tip"}),
                                     self.head, self.head, self.head]
        name = self.roster[1]
        alternate = self.status[name].copy()
        alternate["pid"] = 9
        count = 0

        def status(identity):
            nonlocal count
            if identity == name:
                count += 1
                if count > 1:
                    return alternate
            return self.status[identity]

        self.network._read_status = status
        report = self.probe.observe(self.network)
        self.assertEqual(report["distinct_ready_processes"], 2)
        self.assertIn("different certified checkpoint", report["peers"][0]["reason"])
        self.assertIn("changed during readiness", report["peers"][1]["reason"])

    def test_changed_boot_clock_fault_or_retargeted_head_fails_closed(self):
        self.boot = "different boot"
        report = self.probe.observe(self.network)
        self.assertTrue(report["network_ready"])
        self.assertFalse(report["clock_ready"] or report["temporally_eligible"])
        self.clock.observe.assert_not_called()
        self.boot = self.stage["collection_boot_identity_sha256"]
        self.clock.observe.side_effect = LedgerError("UTC monotonic drift")
        self.assertEqual(self.probe.observe(self.network)["clock_reason"], "UTC monotonic drift")
        self.head.tip = "unverified tip"
        with self.assertRaisesRegex(LedgerError, "exact retained"):
            self.probe.observe(self.network)
