"""Isolated incident checks. All identities and timestamps are local fixtures."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import incident_review as review
import retained_reconciliation as retained
from retained_reconciliation import START, STOP, SCOPE, pin


class GatewayTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.restore = self.root / "public-restore-claimed.json"
        self.restore.write_bytes(b'{"height":5,"tip":"tip"}\n')
        self.restore.chmod(0o600)
        stop = START + 5*3200 + 3300
        stmt = dict(height=5, valid_until=stop+300, block_id="tip", state_root="state")
        self.cp = dict(statement=stmt)
        self.pub = dict(checkpoint=pin(self.cp))
        rows, self.acks = {}, {}
        for seat in ("seat-a", "seat-b", "seat-c", "seat-d"):
            base = dict(seat=seat, identity=seat, height=5, tip="tip", state="state")
            self.acks[seat] = dict(base, run="run", stop=stop, checkpoint=pin(self.cp))
            rows[seat] = dict(base, pending=[],
                runtime="b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984",
                profile="b3d925ebc9b688b29359b250f4c5a019e4bb9d8821b0fe84193b8505f5572b2d")
        self.completed = json.loads(json.dumps(self.acks))
        report = dict(run="run", height=5, stop=stop, checkpoint=pin(self.cp),
                      tip="tip", state="state", rows=rows)
        owner = (pin(dict(report=report, checkpoint=self.cp, seal=None), b"\n"),
                 pin(dict(scope=SCOPE, kind="window", slot="run", ref=SCOPE)),
                 pin(dict(scope=SCOPE, kind="renew", slot="run", ref=pin(stmt))))
        for module, key, value in ((retained, "LAST", pin(self.cp)),
                                   (review, "LAST", pin(self.cp)), (retained, "OWNER", owner)):
            ctx = patch.object(module, key, value)
            ctx.start()
            self.addCleanup(ctx.stop)

    def check(self):
        return review.gateway_locked(self.root, self.cp, self.acks, self.completed, self.pub, STOP+1)

    def test_historical_only_after_stop(self):
        before = self.restore.stat()
        self.assertEqual(self.check(), dict(height=5, historical_seats=4, historical_match=True,
            expired=True, stop=STOP, checkpoint=pin(self.cp), admission_claim="absent",
            browser_dispatch="unknown", retry=False, signing=False))
        self.assertEqual(before.st_ctime_ns, self.restore.stat().st_ctime_ns)
        self.assertRaises(ValueError, retained.reconcile, self.cp, self.acks, self.completed,
                          self.pub, STOP+1, STOP)

    def test_admission_or_later_proof(self):
        for name in ("h6-admit-claimed.json", "h6-stage-receipts", "h7-seal.json", "h10-complete.json"):
            with self.subTest(name=name):
                (self.root / name).symlink_to("missing")
                self.assertRaises(ValueError, self.check)
                (self.root / name).unlink()

    def test_wrong_directory(self):
        self.restore.write_bytes(b'{"height":5,"tip":"wrong"}\n')
        self.assertRaises(ValueError, self.check)
        self.restore.unlink()
        self.assertRaises(FileNotFoundError, self.check)

    def test_inconsistent_acknowledgement(self):
        self.completed.pop("seat-c")
        self.assertRaises(ValueError, self.check)

    def test_conflicting_or_substituted_acknowledgements(self):
        for changes in (dict(pending=["tx"]), dict(active_round=True),
                        dict(identity="seat-c"), dict(identity="replacement"), dict(height=5.0)):
            with self.subTest(changes=changes), patch.dict(self.acks["seat-a"], changes), \
                    patch.dict(self.completed["seat-a"], changes):
                self.assertRaises(ValueError, self.check)


if __name__ == "__main__":
    unittest.main()
