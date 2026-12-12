"""Exercise the same review, native admission and replay paths as both clients."""

from contextlib import redirect_stdout
from importlib.util import find_spec
from io import StringIO
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import useful_work as work, wallet
from cryptogenesis.wallet_storage import private_lock


class IntentTests(unittest.TestCase):
    def test_scope_and_exact_amount(self):
        for keywords in ({"amount": True}, {"amount": 0}, {"amount": 3.5}, {"to": "collector"},
                         {"job": "unused"}, {"window": 4}, {"text": "unused"}):
            with self.assertRaises(ValueError):
                work.intent("pay", **keywords)
        with self.assertRaises(ValueError):
            work.intent("settle", amount=124)
        with self.assertRaises(ValueError):
            work.intent("deposit", to="recipient")
        with self.assertRaises(ValueError):
            work.intent("fund", text="\n")
        with self.assertRaises(ValueError):
            work.intent("governance")


@unittest.skipUnless(find_spec("wasmtime"), "requires installed [compute]")
class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "owner"
        self.public = self.root / "public"
        self.start = work.initialize(self.root)

    def step(self, action, **terms):
        item = work.intent(action, **terms)
        preview = work.History(self.public).prepare(item)
        self.assertEqual(preview["status"], "pending")
        return work.commit(self.root, item, preview["review"])

    def test_keyless_receipts_jobs_and_grant(self):
        for index, action in enumerate(work.STEPS):
            receipt = self.step(action, job="refund" if index in (6, 7) else None)
            self.assertEqual(receipt["height"], index + 1)
            self.assertEqual(receipt["status"], "refunded" if action == "cancel" else "final")
            rendered = work._present(receipt, "fr")
            self.assertIn("Prochaine étape", rendered["message"])
            self.assertEqual(rendered["review"], work._present(receipt, "en")["review"])
            if index == 1:
                self.assertIn("Additionner 19 et 23", rendered["message"])
                pending = work.verify(self.public, receipt["pin"])
                self.assertEqual((pending["escrow"], pending["jobs"]["work"]["next"]), (83, "deliver"))
                with self.assertRaises(ValueError):
                    self.step("settle")
            if action == "grant":
                with self.assertRaisesRegex(ValueError, "grant"):
                    self.step("deposit", amount=6)
            if action == "deposit":
                self.assertIn("agent paie les frais de 103 TEST", rendered["message"])
                self.assertIn("sponsor finance le dépôt de 5 TEST", rendered["message"])
                self.assertEqual(receipt["grant"]["available_after"], 0)
                with self.assertRaisesRegex(ValueError, "grant"):
                    self.step("deposit", amount=1, request_id="again")
                grant = work.verify(self.public, receipt["pin"])
                self.assertEqual((grant["vault"], grant["grants"]["deposit-only"]["remaining"]), (5, 0))

        export = self.root.parent / "independent"
        shutil.copytree(self.public, export)
        shutil.rmtree(self.root)
        result = work.verify(export, receipt["pin"])
        sponsor_fees = 2 + 7 * 3 + 103  # payment, seven standard operations, vault payout
        self.assertEqual(result["balances"], {
            "sponsor": 10_000 - 17 - 83 - 5 - sponsor_fees,
            "agent": 10_000 + 83 - 3 - 3 - 103, "recipient": 10_000 + 17 + 5,
            "reviewer": 9_997, "arbiter": 10_000, "collector": 238,
        })
        self.assertEqual((result["escrow"], result["vault"], result["total"]), (0, 0, 50_000))
        self.assertEqual(result["jobs"]["work"]["status"], "settled")
        self.assertEqual(result["jobs"]["refund"]["reason"], "worker-cancelled")
        self.assertTrue(result["grants"]["deposit-only"]["revoked"])
        self.assertEqual(len({r["id"] for r in result["receipts"]}), 13)
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            work.verify(export, self.start["pin"])
        last = export / "stage-0013.json"
        record = wallet.read_json(last)
        record["intent"]["request_id"] = "substitution"
        wallet.write_json(last, record, replace=True)
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            work.verify(export, receipt["pin"])
        record["seal"]["native_block"]["certificate"].popitem()
        wallet.write_json(last, record, replace=True)
        with self.assertRaises(ValueError):
            work.verify(export, receipt["pin"])

    def test_approval_and_restart_after_journal_before_publication(self):
        item = work.intent("pay", to="agent", amount=12)
        review = work.History(self.public).prepare(item)["review"]
        with self.assertRaisesRegex(ValueError, "approval"):
            work.commit(self.root, work.intent("pay", amount=13), review)
        with private_lock(self.root / "private" / "operator.lock"), self.assertRaisesRegex(ValueError, "open"):
            work.commit(self.root, item, review)
        publish = work._publish

        def outage(source, target):
            if source.name.startswith("stage"):
                raise OSError("publication interrupted")
            publish(source, target)

        with patch.object(work, "_publish", side_effect=outage), self.assertRaisesRegex(OSError, "interrupted"):
            work.commit(self.root, item, review)
        self.assertEqual(work.History(self.public).summary(), self.start)
        with patch.object(wallet, "load_wallet", side_effect=AssertionError("no signer required on retry")):
            result = work.commit(self.root, item, review)
            self.assertEqual(work.commit(self.root, item, review), result)
            self.assertEqual(work.History(self.public).prepare(item), result)
        after = work.verify(self.public, result["pin"])
        self.assertEqual((after["height"], after["balances"]["agent"], after["fees"]), (1, 10_012, 2))
        with self.assertRaisesRegex(ValueError, "different terms"):
            work.commit(self.root, work.intent("pay", amount=13), review)

    def test_expired_job_refund_and_stale_approval(self):
        stale = work.intent("pay", request_id="later")
        old = work.History(self.public).prepare(stale)["review"]
        self.step("fund", window=4, text="Vérifier la facture")
        with self.assertRaisesRegex(ValueError, "approval"):
            work.commit(self.root, stale, old)
        with self.assertRaisesRegex(ValueError, "supply --text"):
            work.History(self.public).prepare(work.intent("deliver"), using_sample=True)
        with self.assertRaises(ValueError):
            self.step("refund")
        for i in range(3):
            self.step("pay", amount=1, request_id=f"tick-{i}")
        self.assertEqual(work.History(self.public).summary()["jobs"]["work"]["next"], "refund")
        refunded = self.step("refund")
        self.assertEqual(refunded["status"], "refunded")
        summary = work.verify(self.public, refunded["pin"])
        self.assertEqual(summary["jobs"]["work"]["reason"], "expired")
        self.assertEqual(summary["escrow"], 0)
        with self.assertRaises(ValueError):
            self.step("settle")

    def test_revocation_stops_use_even_with_budget_left(self):
        self.step("deploy")
        self.step("grant", amount=9)
        with self.assertRaisesRegex(ValueError, "grant"):
            self.step("deposit", amount=6)
        self.step("deposit", amount=2)
        receipt = self.step("revoke")
        self.assertEqual(receipt["grant"]["remaining"], 7)
        self.assertEqual(receipt["grant"]["available_after"], 0)
        with self.assertRaisesRegex(ValueError, "grant"):
            self.step("deposit", amount=1, request_id="after-revocation")
        self.assertEqual(work.verify(self.public, receipt["pin"])["vault"], 2)

    def test_operator_confirmation_and_translations(self):
        for lang, message in (("en", "Pending"), ("fr", "En attente")):
            out = StringIO()
            with redirect_stdout(out), patch.object(wallet, "load_wallet", side_effect=AssertionError()):
                self.assertEqual(work.main(["prepare", str(self.public), "pay", "--lang", lang]), 0)
            proposal = json.loads(out.getvalue())
            self.assertIn(message, proposal["message"])
            out = StringIO()
            with redirect_stdout(out):
                self.assertEqual(work.main(["commit", str(self.root), "pay", "--approve",
                                            proposal["review"], "--lang", lang]), 1)
            self.assertEqual(json.loads(out.getvalue())["status"], "failed")
        self.assertEqual(work.History(self.public).summary(), self.start)
