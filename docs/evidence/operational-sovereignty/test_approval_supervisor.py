"""Exercise the operator's submission fence without opening any signing store."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, patch

from cryptogenesis import wallet
import approval_supervisor as supervisor


class ApprovalFences(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.history = self.root / "history"
        self.private = self.root / "private"
        self.public = self.root / "evidence"
        for path in (self.history, self.private, self.public):
            path.mkdir()
        self.trusted = {"height": 46, "chain_id": "sample", "tip": "retained"}
        self.start = {"holds": {"approval_job": 1}}
        self.stage = {"hold": "approval", "status": "scheduled", "exclusive_cutoff_unix_seconds": 500,
                      "eligible_attempt_unix_seconds": 503, "eligible_attempt_monotonic_ns": 400}
        self.schedule = self.history / "HOLD-SCHEDULE.json"
        wallet.write_json(self.schedule, {"stages": [{"hold": "expiry"}, dict(self.stage)]})
        self.digest = sha256(self.schedule.read_bytes()).hexdigest()
        self.permit = self.private / "r13-approval-permit.json"
        self.probe = SimpleNamespace(observe=Mock(return_value={"preconditions_met": True}))
        self.journey = Mock()
        self.journey.amount.side_effect = [86_400, 100_000_000]
        self.journey.query.return_value = [None] * 5 + [False]
        self.journey.call.side_effect = RuntimeError("controlled interruption after the dispatch boundary")

    def invoke(self, *, wall=503, seconds=86_400):
        with (patch.object(supervisor, "stage_approval",
                           return_value={"observed_elapsed_ns": seconds * 10**9}),
              patch.object(supervisor, "time_ns", return_value=wall * 10**9),
              patch.object(supervisor, "disposition_is_clear")):
            return supervisor.guarded_attempt(self.history, self.private, self.public, object(), self.probe,
                                              self.stage, self.start, self.trusted, self.journey, self.digest)

    def valid_permit(self):
        return supervisor.expected_permit(self.trusted, self.start, self.stage, self.digest)

    def test_predeadline_and_missing_quorum_do_not_reach_application(self):
        wallet.write_json(self.permit, self.valid_permit())
        for wall, elapsed in ((502, 86_400), (503, 86_399)):
            with self.assertRaisesRegex(ValueError, "gate is closed"):
                self.invoke(wall=wall, seconds=elapsed)
        self.probe.observe.return_value = {"preconditions_met": False}
        with self.assertRaisesRegex(ValueError, "gate is closed"):
            self.invoke()
        self.journey.call.assert_not_called()
        self.journey.query.assert_not_called()
        self.assertFalse((self.public / "APPROVAL-ATTEMPT-BOUNDARY.json").exists())

    def test_requires_exact_private_permit(self):
        with self.assertRaisesRegex(ValueError, "permit absent"):
            self.invoke()
        wallet.write_json(self.permit, self.valid_permit() | {"job": 2})
        with self.assertRaisesRegex(ValueError, "permit differs"):
            self.invoke()
        wallet.write_json(self.permit, self.valid_permit(), replace=True)
        self.permit.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "ordinary private file"):
            self.invoke()
        self.journey.call.assert_not_called()

    def test_interrupted_dispatch_is_durable_and_repeat_is_refused(self):
        wallet.write_json(self.permit, self.valid_permit())
        with self.assertRaisesRegex(RuntimeError, "controlled interruption"):
            self.invoke()
        old = wallet.read_json(self.schedule)
        self.assertEqual(old["stages"][1]["status"], "attempting")
        self.assertTrue((self.public / "APPROVAL-ATTEMPT-BOUNDARY.json").is_file())
        with self.assertRaisesRegex(ValueError, "schedule changed"):
            self.invoke()
        self.journey.call.assert_called_once()

    def test_original_fence_refuses_second_supervisor(self):
        (self.private / "live-supervisor.lock").touch(mode=0o600)
        with supervisor.exclusive(self.private):
            with self.assertRaises(BlockingIOError):
                with supervisor.exclusive(self.private):
                    self.fail("the second supervisor acquired the original fence")


if __name__ == "__main__":
    main()
