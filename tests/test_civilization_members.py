"""Local, synthetic AGI Club membership and history gates. Native replay is mocked."""

from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from cryptogenesis import codec
from qualification import civilization_journal as journal


class MembershipTests(unittest.TestCase):
    subject = "test-visitor"
    pin = {"native_asset": "TEST", "production_authorized": False, "height": 1, "tip": "test-tip"}

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.now = 1000
        self.case = self.reopen()
        establish = patch.object(journal.civilization_origin, "establish", return_value=self.pin)
        replay = patch.object(journal.civilization_origin, "replay", return_value=self.pin)
        self.establish = establish.start()
        self.addCleanup(establish.stop)
        self.replay = replay.start()
        self.addCleanup(replay.stop)

    def reopen(self):
        return journal.Journal(self.directory, clock=lambda: self.now)

    def request(self, action, **args):
        s = self.case.state()
        return {"id": uuid4().hex, "case": s["case"], "profile": s["profile"],
                "revision": s["revision"], "action": action, "args": args}

    def issue(self, action, **args):
        return self.case.command(self.request(action, **args))["result"]

    def advance(self, stop=None):
        while (act := self.case.state()["next"]) != stop:
            self.issue(act, **({"decision": "rehearse"} if act in journal.DECISIONS else {}))
            self.assertNotEqual(self.case.state()["next"], act)

    def ready(self, lifetime=100000):
        self.advance()
        self.issue("campaign", enabled=True)
        self.issue("enroll", subject=self.subject, locale="fr", eligible_until=self.now + lifetime)
        return self.issue("invite", subject=self.subject)["invitation"]

    def accept(self, invite, terms=journal.CAMPAIGN):
        return self.issue("accept", subject=self.subject, terms=terms, invitation=invite)

    def submit(self):
        return self.issue("contribute", subject=self.subject, licence="public",
                          artifact_sha256="a" * 64, credit=True)

    def test_resume_reissue_consent_contribution_withdrawal(self):
        self.assertEqual(self.case.member(self.subject)["status"], "unknown")
        with self.assertRaises(ValueError):
            self.case.member("person@example.org")
        first = self.ready()
        self.case = self.reopen()
        member = self.case.member(self.subject)
        self.assertEqual(member["invitation"], first)
        self.assertNotIn(self.subject, str(member))
        self.assertEqual(member["locale"], "fr")
        with self.assertRaisesRegex(ValueError, "already enrolled"):
            self.issue("enroll", subject=self.subject, locale="en", eligible_until=self.now + 500)
        second = self.issue("invite", subject=self.subject)["invitation"]
        self.assertNotEqual(first, second)
        with self.assertRaisesRegex(ValueError, "consent"):
            self.accept(first)
        with self.assertRaisesRegex(ValueError, "consent"):
            self.accept(second, "old-terms")
        self.issue("enroll", subject="test-other", eligible_until=self.now + 100, locale="en")
        with self.assertRaisesRegex(ValueError, "consent"):
            self.issue("accept", subject="test-other", invitation=second, terms=journal.CAMPAIGN)
        self.accept(second)
        self.assertNotIn("invitation", self.case.member(self.subject))
        with self.assertRaisesRegex(ValueError, "consent"):
            self.accept(second)
        submitted = self.submit()
        self.assertTrue(submitted["credit"])
        self.assertFalse(submitted["external_dispatch"])
        self.assertEqual(submitted["monetary_effects"], 0)
        with self.assertRaisesRegex(ValueError, "consent"):
            self.submit()
        self.issue("campaign", enabled=False)
        self.issue("withdraw", subject=self.subject)
        withdrawn = self.reopen().member(self.subject)
        self.assertEqual(withdrawn["status"], "withdrawn")
        self.assertFalse(withdrawn["credit"])
        self.assertNotIn("locale", withdrawn)
        self.assertEqual(self.case.audit()["members"], 2)

    def test_first_block_failure_keeps_same_origin_and_pending_step(self):
        self.advance("first_block")
        self.replay.side_effect = OSError("local evidence inaccessible")
        self.assertEqual(self.issue("first_block")["disposition"], journal.HOLD)
        self.case = self.reopen()
        self.assertEqual(self.case.state()["next"], "first_block")
        self.assertFalse(self.case.state()["services"]["current_local_replay"])
        self.case.audit()
        with self.assertRaises(ValueError):
            self.issue("campaign", enabled=True)
        self.replay.side_effect = None
        self.advance()
        self.assertEqual(self.establish.call_count, 1)
        self.case.audit()

    def test_failed_fresh_replay_invalidates_previous_success_even_after_restart(self):
        invite = self.ready()
        self.assertTrue(self.case.state()["services"]["current_local_replay"])
        self.replay.side_effect = ValueError("private diagnostic")
        request = self.request("observe")
        receipt = self.case.command(request)
        self.assertEqual(receipt["result"]["disposition"], journal.HOLD)
        self.assertNotIn("private diagnostic", str(receipt))
        self.case = self.reopen()
        self.assertEqual(self.case.command(request), receipt)
        s = self.case.state()
        self.assertFalse(s["campaign_approved"])
        self.assertFalse(s["services"]["current_local_replay"])
        self.assertIsNone(s["services"]["observed_at"])
        self.assertNotIn("invitation", self.case.member(self.subject))
        with self.assertRaisesRegex(ValueError, "hold"):
            self.accept(invite)
        self.replay.side_effect = None
        self.issue("observe")
        with self.assertRaisesRegex(ValueError, "hold"):
            self.accept(invite)
        self.issue("campaign", enabled=True)
        self.accept(invite)
        self.case.audit()

    def test_cohort_replays_even_if_cached_observation_is_recent(self):
        invite = self.ready()
        # Canonical proof must match exactly, including integer vs boolean.
        self.replay.return_value = dict(self.pin, height=True)
        self.assertEqual(self.accept(invite)["disposition"], journal.HOLD)
        m = self.case.member(self.subject)
        self.assertEqual(m["status"], "invited")
        self.assertFalse(m["campaign_ready"])
        self.assertNotIn("invitation", m)
        self.issue("decline", subject=self.subject)
        self.replay.return_value = self.pin
        self.issue("observe")
        self.issue("campaign", enabled=True)
        with self.assertRaisesRegex(ValueError, "suppressed"):
            self.issue("invite", subject=self.subject)
        self.case.audit()

    def test_stale_observation_campaign_pause_and_contest(self):
        self.issue("enroll", subject=self.subject, eligible_until=self.now + 1000, locale="en")
        with self.assertRaisesRegex(ValueError, "hold"):
            self.issue("invite", subject=self.subject)
        self.advance()
        with self.assertRaisesRegex(ValueError, "hold"):
            self.issue("invite", subject=self.subject)
        self.issue("campaign", enabled=True)
        invitation = self.issue("invite", subject=self.subject)["invitation"]
        self.now += 301
        self.assertFalse(self.case.member(self.subject)["invitation_current"])
        with self.assertRaisesRegex(ValueError, "hold"):
            self.accept(invitation)
        self.issue("observe")
        self.assertTrue(self.case.member(self.subject)["invitation_current"])
        self.issue("campaign", enabled=False)
        with self.assertRaisesRegex(ValueError, "hold"):
            self.accept(invitation)
        self.issue("contest", subject=self.subject)
        self.issue("campaign", enabled=True)
        with self.assertRaisesRegex(ValueError, "suppressed"):
            self.issue("invite", subject=self.subject)
        self.issue("revoke", subject=self.subject)
        self.assertEqual(self.case.member(self.subject)["status"], "revoked")

    def test_contested_member_requires_new_consent_after_resolution(self):
        invite = self.ready()
        self.issue("contest", subject=self.subject)
        with self.assertRaisesRegex(ValueError, "separate"):
            self.issue("resolve", subject=self.subject, decision="restore", reviewer=self.subject)
        self.issue("resolve", subject=self.subject, decision="restore", reviewer="test-reviewer")
        second = self.issue("invite", subject=self.subject)["invitation"]
        self.assertNotEqual(invite, second)
        with self.assertRaisesRegex(ValueError, "consent"):
            self.accept(invite)
        self.accept(second)
        self.issue("contest", subject=self.subject)
        self.issue("resolve", subject=self.subject, decision="deny", reviewer="test-reviewer")
        self.assertEqual(self.reopen().member(self.subject)["status"], "revoked")
        self.case.audit()

    def test_expired_invitation_reissue_and_eligibility_cutoff(self):
        invite = self.ready(86410)
        self.now += 86400
        self.issue("observe")
        member = self.case.member(self.subject)
        self.assertTrue(member["eligibility_current"])
        self.assertNotIn("invitation", member)
        with self.assertRaisesRegex(ValueError, "consent"):
            self.accept(invite)
        renewed = self.issue("invite", subject=self.subject)
        self.assertEqual(renewed["expires"], self.now + 10)
        self.accept(renewed["invitation"])
        self.now += 10
        self.assertFalse(self.case.member(self.subject)["eligibility_current"])
        with self.assertRaisesRegex(ValueError, "expired"):
            self.submit()
        self.issue("withdraw", subject=self.subject)

    def test_audit_detects_missing_extra_and_modified_rows_before_use(self):
        self.ready()
        key = self.case.member(self.subject)["member"]
        with closing(sqlite3.connect(self.case.db)) as db:
            for statement, args in (
                    ("UPDATE members SET data=?", (codec.canonical({"status": "accepted"}),)),
                    ("INSERT INTO members VALUES(?,?)", ("extra", codec.canonical({}))),
                    ("DELETE FROM members WHERE subject=?", (key,))):
                db.execute(statement, args)
                db.commit()
                with self.assertRaisesRegex(ValueError, "membership history"):
                    self.case.audit()
                with self.assertRaisesRegex(ValueError, "membership history"):
                    self.case.member(self.subject)
                with self.assertRaisesRegex(ValueError, "membership history"):
                    self.submit()
                db.execute("DELETE FROM members")
                event = codec.loads(db.execute("SELECT receipt FROM commands ORDER BY revision DESC LIMIT 1").fetchone()[0])
                row = {k: v for k, v in event["result"].items() if k not in ("member", "external_dispatch", "monetary_effects")}
                db.execute("INSERT INTO members VALUES(?,?)", (key, codec.canonical(row)))
                db.commit()
                self.case.audit()


if __name__ == "__main__":
    unittest.main()
