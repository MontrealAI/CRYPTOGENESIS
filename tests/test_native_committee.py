"""Focused public signature, admission and canonical encoding checks for committee handovers."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from cryptogenesis import codec, crypto, history, wallet
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from qualification import native_checkpoint as native
from qualification import native_committee as renewal


class CommitteeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = crypto.OpenSSLCrypto()
        cls.keys = wallet.new_keys(cls.backend, PQ_ONLY_ALGORITHMS)
        cls.role = {"threshold": 2, "keys": {suite: pair.public_key for suite, pair in cls.keys.items()}}
        cls.policy = {"witnesses": {"member": cls.role}, "witness_threshold": 1}

    def test_both_real_signatures_bind_role_and_operator(self):
        plan = {"height": 1}
        role = "outgoing-witness"
        signatures = wallet.sign_message(self.backend, self.keys, renewal._message(plan, role, "member"))
        votes = {"member": signatures}
        renewal._check_role_approvals(self.policy, votes, plan, role, self.backend, quorum=1)
        for wrong_plan, wrong_role in (({"height": True}, role), (plan, "incoming-witness")):
            with self.assertRaisesRegex(history.HistoryError, "invalid .* renewal signature"):
                renewal._check_role_approvals(self.policy, votes, wrong_plan, wrong_role, self.backend, quorum=1)
        with self.assertRaisesRegex(history.HistoryError, "dual-PQ signatures"):
            one_suite = {PQ_ONLY_ALGORITHMS[0]: signatures[PQ_ONLY_ALGORITHMS[0]]}
            renewal._check_role_approvals(self.policy, {"member": one_suite}, plan, role, self.backend, quorum=1)

    def test_quorum_rejects_zero_and_extra_voters(self):
        for votes in ({}, {"member": {}, "outsider": {}}):
            with self.assertRaisesRegex(history.HistoryError, "quorum"):
                renewal._check_role_approvals(self.policy, votes, {}, "incoming-custodian", self.backend, quorum=1)

    def test_finalize_paths_fail_closed_on_a_missing_target_of_a_seal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            native.require_active(root)
            (root / native.RETIRED).symlink_to(root / "absent")
            with self.assertRaisesRegex(history.HistoryError, "sealed"):
                native.require_active(root)

    def test_profiles_distinguish_intersection_and_availability(self):
        def profile(n, q):
            return renewal._profile({"witnesses": dict.fromkeys(range(n)), "witness_threshold": q,
                                     "minimum_height": 5, "maximum_age_seconds": 300})

        self.assertEqual(profile(4, 3), (3, 1, 1, 5, -300))
        self.assertEqual(profile(7, 5), (5, 2, 2, 5, -300))
        self.assertLess(profile(4, 4)[2], profile(4, 3)[2])

    def test_renewal_retry_retains_the_clients_own_handover_certificate(self):
        # Stand in for the verified public bundle and checkpoint. Exercise the real client files.
        subject = object.__new__(renewal.Renewal)
        block = codec.digest("test", "activation")
        subject.pins = {"tip": block}
        subject.plan = {"height": 1, "state_root": block}
        subject.old = Mock(pin_digest=codec.digest("test", "old"))
        subject.new = Mock(pin_digest=codec.digest("test", "new"), keys=frozenset())
        bundle = {"plan": subject.plan}
        subject.verify = Mock(return_value=codec.digest("native-committee-certificate", bundle))
        old = {"schema": history.ANCHOR, "chain_id": block, "block_id": block, "state_root": block,
               "height": 1, "issued_at": 1, "policy_version": 1, "policy_digest": subject.old.pin_digest}
        new = old | {"policy_version": 2, "policy_digest": subject.new.pin_digest}
        subject.old_archive = Mock()
        subject.new_archive = Mock()
        subject.new_archive.verify.return_value = {"anchor": new, "valid_until": codec.MAX_INT, "balances": {}}
        with tempfile.TemporaryDirectory() as tmp:
            outgoing = Path(tmp) / "outgoing-client"
            incoming = Path(tmp) / "incoming-client"
            for root, policy, anchor in ((outgoing, subject.old, old), (incoming, subject.new, new)):
                native._write(root / native.RECOVERY, policy, "recovery", anchor, 1, {})
            original = (incoming / native.RECOVERY).read_bytes()
            with self.assertRaisesRegex(history.HistoryError, "no retained certificate"):
                subject.install(incoming, bundle, {}, {}, [])
            self.assertEqual((incoming / native.RECOVERY).read_bytes(), original)
            self.assertEqual(list(incoming.glob("native-renewal-*.json")), [])
            self.assertEqual(subject.install(outgoing, bundle, {}, {}, [])["prior"], old)
            self.assertEqual(subject.install(outgoing, bundle, {}, {}, [])["prior"], new)


if __name__ == "__main__":
    unittest.main()
