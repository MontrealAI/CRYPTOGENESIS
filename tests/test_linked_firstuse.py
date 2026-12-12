"""First-use regressions. Simulated observers confer no human credit."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import useful_operator, useful_work as work, wallet
from scripts.scale_test import linked_firstuse_observe as journal


class FirstUseTests(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_localized_entry_and_missing_folder(self):
        for lang in ("fr", "en"):
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(work.main(["--lang", lang]), 0)
                self.assertEqual(useful_operator.main(["--lang", lang]), 0)
            self.assertIn("--through job --lang "+lang, output.getvalue())
            for name in useful_operator.ACTIONS:
                self.assertIn(f"sovereign-test-operator {name} --human --lang {lang}", output.getvalue())
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(work.main(["--lang", "fr", "walk", str(self.root)]), 1)
        self.assertIn("nouveau dossier", output.getvalue())
        self.assertFalse(list(self.root.iterdir()))

    def test_walk_repairs_missing_export_without_new_prompt_or_signature(self):
        root = self.root / "owner"
        args = ["walk", str(root), "--lang", "fr", "--through", "payment"]
        with redirect_stdout(StringIO()), patch("builtins.input", return_value="o"):
            self.assertEqual(work.main(args), 0)
        receipt = root / "public/stage-0001.json"
        original = receipt.read_bytes()
        receipt.unlink()
        with redirect_stdout(StringIO()), patch("builtins.input", side_effect=AssertionError()), \
                patch.object(wallet, "load_wallet", side_effect=AssertionError()):
            self.assertEqual(work.main(args), 0)
        self.assertEqual(receipt.read_bytes(), original)
        self.assertEqual(work.History(root / "public").summary()["fees"], 2)

    def test_observation_requires_consent_new_token_and_changed_build(self):
        def session(token, build, replies, **kwargs):
            with patch("builtins.input", side_effect=replies), redirect_stdout(StringIO()):
                return journal.observe(self.root, token*64, "user", "fr", build*64, "d"*64, **kwargs)

        from cryptogenesis.ledger import LedgerError
        denied = LedgerError
        with self.assertRaises(denied):
            session("a", "1", [])
        opts = dict(consent=True, first_use=True)
        session("a", "1", ["s", "h"], **opts)
        prior = self.root / ("a"*64)
        self.assertEqual(wallet.read_json(prior/"closed.json")["status"], "help")
        self.assertEqual(wallet.read_json(prior/"event-00001.json")["event"], "stalled")
        opts["previous"] = "a"*64
        with self.assertRaises(FileExistsError):
            session("a", "2", [], **opts)
        with self.assertRaises(denied):
            session("b", "1", [], **opts)
        session("b", "2", ["d"]*len(journal.TASKS["user"])+["f"*64], **opts)
        result = wallet.read_json(self.root/("b"*64)/"closed.json")
        self.assertEqual((result["status"], result["qualification"]), ("finished", "HOLD"))

    def test_interrupted_observation_keeps_stalls_and_refuses_reuse(self):
        with patch("builtins.input", side_effect=["s", EOFError()]), redirect_stdout(StringIO()):
            with self.assertRaises(EOFError):
                journal.observe(self.root, "a"*64, "validator", "en", "1"*64, "d"*64, consent=True, first_use=True)
        self.assertEqual(wallet.read_json(self.root/("a"*64)/"event-00001.json")["step"], "install")
        self.assertFalse((self.root/("a"*64)/"closed.json").exists())

    def test_separately_pinned_observer_retest_and_sequence(self):
        from cryptogenesis.ledger import LedgerError
        from scripts.scale_test import linked_observation_audit as audit
        args = dict(role="validator", lang="fr", instructions="a"*64, consent=True, first_use=True)
        prior, fresh = "c"*64, "d"*64
        with patch("builtins.input", side_effect=["d", "s", "h"]), redirect_stdout(StringIO()):
            first = journal.observe(self.root, prior, wheel="1"*64, **args)
        with patch("builtins.input", side_effect=["d"]*7+["b"*64]), redirect_stdout(StringIO()):
            second = journal.observe(self.root, fresh, wheel="2"*64, previous=prior, **args)
        report = audit.compare(self.root, prior, first, fresh, second)
        self.assertFalse(report["human_acceptance"])
        self.assertEqual(report["before"]["issues"][0]["step"], "verify")
        self.assertEqual(report["before"]["status"], "help")
        self.assertEqual(report["after"]["status"], "finished")
        with self.assertRaises(LedgerError):
            audit.compare(self.root, prior, first, prior, first)
        with self.assertRaises(LedgerError):
            audit.compare(self.root, prior, first, fresh, first)
        step = self.root/prior/"event-00002.json"
        wallet.write_json(step, dict(wallet.read_json(step), event="done"), replace=True)
        with self.assertRaises(LedgerError):
            audit.compare(self.root, prior, first, fresh, second)
