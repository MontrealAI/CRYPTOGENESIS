"""Offline evidence controls. Set U3_HISTORY_NATIVE to the extracted historical smoke/native."""
import copy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import history
else:
    import history


class ObservationTest(unittest.TestCase):
    def test_changed_worker_roster(self):
        step = dict(height=10, next_committee=["chosen"])
        observed = {"runtimes": {"substitute": dict(pid=11, height=10, tip="tip", active=True)}}
        with self.assertRaisesRegex(ValueError, "roster"):
            history._observe(observed, {"chosen"}, step, "tip", None)

    def test_duplicate_member(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            history.unique([("role", "1"), ("role", "2")])


@unittest.skipUnless(os.environ.get("U3_HISTORY_NATIVE"), "requires installed wheel and historical export")
class InstalledHistoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from qualification import proof_components
        from cryptogenesis.ledger import LedgerError

        cls.native = Path(os.environ["U3_HISTORY_NATIVE"])
        cls.expected = history.read(Path(__file__).with_name("history.json"))
        cls.genesis = cls.expected["genesis_sha256"]
        cls.errors = (LedgerError, ValueError)
        cls.pc = proof_components
        first = cls.expected["duty_window"][0]
        cls.duty = history.read(cls.native / "duties" / f"{first:08d}.json")
        parent = history._chain(cls.native, cls.genesis)
        for h in range(1, first + 1):
            folder = cls.native / "seals" / f"{h:08d}"
            seal = proof_components.load(folder, "seal", proof_components.anchor(parent))["seal"]
            child, step = history.verify_step(parent, seal)
            if step["next_epoch"] != step["epoch"]:
                cls.outgoing, cls.rotation = parent, seal
            if h == first:
                cls.parent, cls.child, cls.seal = parent, child, seal
            parent = child

    def test_archive(self):
        self.assertEqual(history.replay_archive(self.native, self.genesis, self.expected["eligible_in_window"]),
                         self.expected)

    def test_wrong_genesis(self):
        with self.assertRaisesRegex(ValueError, "genesis"):
            history.replay_archive(self.native, "0" * 64, self.expected["eligible_in_window"])

    def test_wrong_count(self):
        with self.assertRaisesRegex(ValueError, "population"):
            history.replay_archive(self.native, self.genesis, self.expected["eligible_in_window"] + 1)

    def test_equally_sized_false_roster(self):
        original = history.read

        def substitute(path):
            data = original(path)
            if path.name == "rotation-preflight.json":
                data["eligible"][-1] = "wrong-role"
            if path.name == "report.json":
                data["duty_coverage"]["common_synchronized"][-1] = "wrong-role"
            if path.name == "duty-coverage.json":
                data["common_synchronized"][-1] = "wrong-role"
            return data

        with patch.object(history, "read", substitute), self.assertRaisesRegex(ValueError, "reservations"):
            history.replay_archive(self.native, self.genesis, self.expected["eligible_in_window"])

    def test_missing_outbox_duty(self):
        duty = copy.deepcopy(self.duty)
        extra = set(duty["performed_outbox"]) - set(duty["included"])
        duty["performed_outbox"].pop(extra.pop())
        with self.assertRaisesRegex(ValueError, "missing"):
            history.check_duty(self.parent, self.child, self.seal, duty)

    def test_wrong_duty_position(self):
        duty = dict(self.duty, parent=self.child.tip)
        with self.assertRaisesRegex(ValueError, "position"):
            history.check_duty(self.parent, self.child, self.seal, duty)

    def test_substituted_vote(self):
        duty = copy.deepcopy(self.duty)
        outbox = duty["performed_outbox"]
        role = next(iter(set(outbox) - set(duty["included"])))
        outbox[role] = next(iter(self.seal["native_block"]["certificate"].values()))
        with self.assertRaises(self.errors):
            history.check_duty(self.parent, self.child, self.seal, duty)

    def test_missing_family(self):
        duty = copy.deepcopy(self.duty)
        next(iter(duty["performed_outbox"].values())).popitem()
        with self.assertRaisesRegex(ValueError, "family"):
            history.check_duty(self.parent, self.child, self.seal, duty)

    def test_quorum_loss(self):
        seal = copy.deepcopy(self.seal)
        seal["native_block"]["certificate"].popitem()
        with self.assertRaises(self.errors):
            history.verify_step(self.parent, seal)

    def test_missing_handoff(self):
        seal = copy.deepcopy(self.rotation)
        seal["native_block"]["body"]["transactions"][0]["proof"]["handoff"].clear()
        with self.assertRaises(self.errors):
            history.verify_step(self.outgoing, seal)

    def test_substituted_page(self):
        folder = self.native / "seals" / f'{self.child.height:08d}'
        raw = (folder / "manifest.json").read_bytes()
        with self.assertRaisesRegex(self.errors, "corrupt"):
            self.pc.reconstruct(raw[:-1], lambda key, size: bytes(size), "seal", self.pc.anchor(self.parent))

    def test_absent_page(self):
        folder = self.native / "seals" / f'{self.child.height:08d}'
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "manifest.json").write_bytes((folder / "manifest.json").read_bytes())
            (tmp / "parts").mkdir()
            with self.assertRaises(FileNotFoundError):
                self.pc.load(tmp, "seal", self.pc.anchor(self.parent))


if __name__ == "__main__":
    unittest.main()
