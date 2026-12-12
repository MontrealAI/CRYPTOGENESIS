"""Offline receipt regressions. No signer, enrollment, or site credit."""
from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase

from scripts.scale_test.audit_rehearsal_receipt import check

ROOT = Path(__file__).resolve().parents[1] / "scripts" / "scale_test" / "receipts"
SOURCE = "dd3a02d47cf9264dace8f2a4a88e4410a4f03cb1"
TREE = "1b6a67e850477e08d5848449e467cf91eb17f7ce"
PIN = "0940cb2f461a9b1c4838cca357c554844d20b1f9b50659b034da10fb5a5bd8f7"
PREDECLARED = "5b1ec01217bdf8e2acf04e68b9353f8768f051d54ff7555286945252cec0d77a"


class OfflineRehearsalReceipt(TestCase):
    def setUp(self):
        self.raw = (ROOT / "rehearsal-49-signed.json").read_bytes()
        forecast = (ROOT / "rehearsal-49-predeclared.json").read_bytes()
        self.assertEqual(sha256(forecast).hexdigest(), PREDECLARED)
        self.pre = json.loads(forecast)

    def test_pinned_control_is_never_admissible(self):
        data = check(self.raw, PIN, self.pre, SOURCE, TREE)
        self.assertEqual(data, dict(offline_receipt_consistent=True, fixture_identities=98, fixture_duties=3156,
                                    fixture_included=95, terminal_supply=2000, live_credit=0, launch_authorized=False))
        with self.assertRaises(ValueError):
            check(self.raw + b" ", PIN, self.pre, SOURCE, TREE)

    def test_rehash_does_not_repair_invalid_evidence(self):
        for keys, changed in (
                (("fixture_performers",1),48), (("fixture_included",0),50), (("live_duties",),3156),
                (("stage_pass",),True), (("fixture_duties",0),1577), (("exchange","first_duty_height"),101),
                (("backups",1,"native_signer"),True), (("backups",0,"checkpoint","height"),419),
                (("isolated","in_transit"),37), (("terminal","supply"),2001),
                (("terminal","entitlements","refunded"),1), (("duplicate_refusals",0),[]),
                (("duty_transcript_sha256",1),"0"*64)):
            data = json.loads(self.raw)
            target = data
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = changed
            raw = json.dumps(data).encode()
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                check(raw, sha256(raw).hexdigest(), self.pre, SOURCE, TREE)
