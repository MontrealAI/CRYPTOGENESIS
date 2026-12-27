import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import reboot_guard as guard
import incident_review
from retained_reconciliation import pin


class GuardTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "journal"
        self.root.mkdir(mode=0o700)
        here = Path(__file__).resolve().parent
        paths = [here.parent, here.parents[1]/"browser_visitor_field", here.parents[3]]
        self.start_patch(sys, "path", list(map(str, paths)) + sys.path)
        from adapter import Journal, StarterTranche
        from community_grant_gate import GrantGate
        self.scope = dict(chain="disposable", tranche=dict(sponsor="sponsor", amount=25, fee=14,
            first_nonce=2, max_grants=100, reserve=5671))
        self.start_patch(guard, "SCOPE", pin(self.scope))
        self.journal = self.root / "public.sqlite"
        self.reservations = self.root / "public-00001.sqlite"
        # Construct the same durable tables used by the owner, with no signer or dispatcher.
        tranche = pin(dict(chain="disposable", **self.scope["tranche"]))
        Journal(self.journal, "disposable", None, None, None,
                tranche=StarterTranche(**self.scope["tranche"]), expected_tranche_pin=tranche)
        GrantGate(self.root, initialize=True)
        with closing(sqlite3.connect(self.journal)) as db, db:
            db.execute("CREATE TABLE public_scope (chain TEXT PRIMARY KEY, pin TEXT NOT NULL)")
            db.execute("INSERT INTO public_scope VALUES (?,?)", ("disposable", pin(self.scope)))
        for n in range(41):
            (self.root / str(n)).touch()

    def start_patch(self, target, key, value):
        p = patch.object(target, key, value)
        self.addCleanup(p.stop)
        p.start()

    def inspect(self):
        guard.empty_grant_state(self.root, self.scope)

    def test_clean(self):
        before = guard.snapshot(self.root)
        self.inspect()
        self.assertEqual(guard.snapshot(self.root), before)

    def test_stop(self):
        (self.root.parent / "STOP").symlink_to("missing")
        self.assertRaises(ValueError, guard.snapshot, self.root)

    def test_extra_claim(self):
        (self.root / "sponsor-2.claim").touch()
        self.assertRaises(ValueError, guard.snapshot, self.root)

    def test_replaced_with_claim_same_count(self):
        for name in ("sponsor-2.claim", "block-6.claim", "public-x-6-advanced.json"):
            with self.subTest(name=name):
                (self.root / "0").rename(self.root / name)
                self.assertRaises(ValueError, guard.snapshot, self.root)
                (self.root / name).rename(self.root / "0")

    def test_pending_or_mismatched(self):
        for path, sql in (
            (self.reservations, "INSERT INTO reservations VALUES (2,'wallet','request',1)"),
            (self.journal, "INSERT INTO grant_nonce VALUES ('disposable','sponsor',2,'txid')"),
            (self.journal, "INSERT INTO journal VALUES ('disposable','slot','intent','txid','wire')"),
            (self.journal, "UPDATE public_scope SET chain='other'"),
            (self.journal, "UPDATE starter_tranche SET pin='other'"),
            (self.journal, "DELETE FROM public_scope"),
            (self.journal, "ALTER TABLE grant_nonce RENAME COLUMN txid TO identifier"),
        ):
            with self.subTest(sql=sql):
                original = path.read_bytes()
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute(sql)
                self.assertRaises(ValueError, self.inspect)
                path.write_bytes(original)

    def test_sidecars_untouched(self):
        for suffix in ("-wal", "-journal", "-shm"):
            p = self.root / ("public.sqlite" + suffix)
            p.write_bytes(b"retained")
            self.assertRaises(ValueError, self.inspect)
            self.assertEqual(p.read_bytes(), b"retained")
            p.unlink()

    def test_closed_wal_mode_creates_no_sidecars(self):
        with closing(sqlite3.connect(self.journal)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
        before = guard.snapshot(self.root)
        self.assertRaises(ValueError, self.inspect)
        self.assertEqual(guard.snapshot(self.root), before)

    def reports(self):
        descriptor = dict(protection_pin="test")
        self.start_patch(guard, "DEPLOYMENT", pin(descriptor))
        reports, runs = [], []
        for i in range(6):
            end = guard.START + i*3200 + 3300
            run = pin(["community-00001-local-lease/1", "test", guard.START, i, end])
            runs.append(run)
            cp = dict(statement=dict(height=5, issued_at=end-3000, valid_until=end+600, block_id="tip",
                chain_id="disposable", policy_digest="pin", policy_version=1, state_root="root"),
                approvals={"first": {}, "second": {}})
            doc = dict(report=dict(run=run, stop=end), checkpoint=cp)
            raw = json.dumps(doc).encode()
            reports.append(sha256(raw).hexdigest())
            (self.root / ("public-"+run+"-5-renewed.json")).write_bytes(raw)
            for kind, ref in (("window", guard.SCOPE), ("renew", pin(cp["statement"]))):
                claim = dict(scope=guard.SCOPE, kind=kind, slot=run, ref=ref)
                (self.root / (kind+"-"+run+".claim")).write_text(
                    json.dumps(claim, sort_keys=True, separators=(",", ":")))
        for i in range(18):
            (self.root / str(i)).unlink()
        self.start_patch(guard, "REPORTS", reports)
        self.start_patch(guard, "LAST", pin(cp))
        return descriptor, runs, cp

    def test_historical_owner_composition(self):
        # Test control flow with synthetic pins. No private archive, live signatures or lease.
        from cryptogenesis import history
        descriptor, runs, cp = self.reports()
        original = dict(cp, statement=dict(cp["statement"], issued_at=guard.START - 100))
        archive = (dict(chain="disposable", policy={}, pin="pin"), [(None, original)]*5)
        def authenticate(policy, key, cp, *, at_unix, minimum_height, previous, backend):
            self.assertEqual(minimum_height, 5)
            self.assertEqual(at_unix, cp["statement"]["issued_at"])
            self.assertLess(previous["issued_at"], at_unix)
            return history.retained_anchor(cp["statement"]), set()
        with patch("recover_h5.recover", return_value=archive), patch("recover_h5.replay") as replay, \
                patch("community_h5_policy.scope_for", return_value=self.scope), \
                patch("cryptogenesis.crypto.OpenSSLCrypto"), \
                patch.object(history, "authenticate", side_effect=authenticate) as check, \
                patch.object(incident_review, "LAST", pin(cp)):
            result = incident_review.owner_locked(self.root, descriptor, "fixture")
            replay.assert_called_once_with(*archive)
            self.assertEqual(check.call_count, len(runs))
            self.assertEqual(result["browser_dispatch"], "unknown")
            self.assertIs(result["retry"], False)
            self.assertIs(result["signing"], False)
            check.side_effect = ValueError
            self.assertRaises(ValueError, incident_review.owner_locked, self.root, descriptor, "fixture")

    def test_six_reports_and_lease_claims(self):
        descriptor, runs, _ = self.reports()
        self.assertEqual(guard.retained_locked(self.root, descriptor, self.scope)[0], runs)
        for name in ("renew-extra.claim", "window-extra.claim", "public-other-5-renewed.json"):
            (self.root / "18").rename(self.root / name)
            self.assertRaises(ValueError, guard.retained_locked, self.root, descriptor, self.scope)
            (self.root / name).rename(self.root / "18")
        (self.root / ("renew-"+runs[0]+".claim")).write_text("changed")
        self.assertRaises(ValueError, guard.retained_locked, self.root, descriptor, self.scope)


if __name__ == "__main__":
    unittest.main()
