"""Check the local TEST replay and its evidence boundary before opening a store."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import ledger, wallet
from qualification import signer_availability as research


class TestSignerAvailability(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.bundle = self.root / "public"
        self.bundle.mkdir()
        self.report = {"source": "a" * 40, "tree": "b" * 40, **research.REVIEW}
        self.enterContext(patch.object(research, "source_identity", return_value=("a" * 40, "b" * 40)))

    def check_refusal(self, expected, *, pin=None):
        copy = self.bundle / "report.json"
        wallet.write_json(copy, self.report)
        selected = sha256(copy.read_bytes()).hexdigest() if pin is None else pin
        observer = self.root / "observer"
        with self.assertRaisesRegex(ledger.LedgerError, expected):
            research.replay(self.bundle, selected, observer)
        self.assertFalse(observer.exists())

    def test_replay_checks_independently_selected_report_digest_first(self):
        self.check_refusal("differs from its retained pin", pin="c" * 64)

    def test_replay_refuses_a_different_engine_source(self):
        self.report["source"] = "c" * 40
        self.check_refusal("exact source and tree")

    def test_test_evidence_cannot_claim_production_approval_or_payment_authority(self):
        for claim in ("approval_authority", "production_authority", "promotion_authority",
                      "reward_authority", "financial_activation"):
            with self.subTest(claim=claim):
                self.report[claim] = True
                self.check_refusal("carries an authority claim")
                (self.bundle / "report.json").unlink()
                self.report[claim] = False

    def test_replay_refuses_an_extra_file_in_a_public_only_bundle(self):
        (self.bundle / "additional.json").write_text("{}", encoding="ascii")
        self.check_refusal("pinned public inventory")
