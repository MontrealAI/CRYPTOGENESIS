import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptogenesis import ledger, monetary_constitution
from qualification import civilization_native as native
from qualification.civilization_assurance_reader import clock_record
from qualification.civilization_native_commerce import read_external


class NativeProcurementInputTests(unittest.TestCase):
    def test_finite_offchain_quotes_and_rejection_of_ambiguous_amounts(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "offer.json"
            path.write_text('{"usd":24.03,"test":12000}')
            self.assertEqual(read_external(path), {"usd": 24.03, "test": 12000})
            for example in ('{"fee":1,"fee":2}', '{"usd":NaN}', '{"usd":1e999}'):
                path.write_text(example)
                with self.subTest(example=example), self.assertRaises(ValueError):
                    read_external(path)

    def test_nonoverlapping_custody_and_immutable_public_pins(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            target = folder / "head.json"
            native.publish(target, {"height": 1})
            native.publish(target, {"height": 1})
            with self.assertRaisesRegex(ValueError, "differs"):
                native.publish(target, {"height": 2})
            with self.assertRaisesRegex(ValueError, "outside"):
                with native.campaign_lock(folder, folder / "custody"):
                    pass

    def test_per_invocation_history_budget_and_missing_positions(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            (folder / "seals").mkdir()
            (folder / "genesis.json").write_text(
                json.dumps({"native_asset": {"symbol": "TEST"}})
            )
            for height in range(1, 258):
                (folder / "seals" / f"{height:08d}.json").touch()
            with (
                patch.object(native, "StandardNativeLedger"),
                patch.object(native, "StandardCrypto"),
                patch.object(native, "NativeHistory") as reader,
            ):
                with self.assertRaisesRegex(ValueError, "budget"):
                    native.replay(folder, max_blocks=256)
                reader.assert_not_called()
                (folder / "seals/00000256.json").unlink()
                with self.assertRaisesRegex(ValueError, "Incomplete"):
                    native.replay(folder, max_blocks=257)
                reader.assert_not_called()

    def test_clock_receipt_requires_its_own_quorum_and_conserves_escrow(self):
        profile = monetary_constitution.FIELD
        seats = [f"clock-{i}" for i in range(4)]
        accounts = {seat: {"balance": 0, "policy": seat} for seat in seats}
        previous = SimpleNamespace(
            genesis={profile: {"time_attestors": seats}},
            tip="parent", crypto=object(),
            state={profile: {"utc": 100}, "accounts": accounts},
        )
        advanced = SimpleNamespace(state={profile: {"utc": 101}, "accounts": accounts})
        body = {"kind": monetary_constitution.CLOCK, "actor": seats[0], "nonce": 0,
                "payload": {"parent": previous.tip, "utc": 101}}
        packet = {"body": body, "signatures": {"family": "actor"},
                  "proof": {seats[1]: {"family": "first"}, seats[2]: {"family": "second"}}}
        assignment = {"evidence_sha256": None}
        reader = "qualification.civilization_assurance_reader"
        with patch(f"{reader}.sdk.native_supply", return_value={"job_escrow": "3200"}):
            with patch(f"{reader}.role_signature") as verify:
                record = clock_record(previous, advanced, packet, assignment)
                self.assertEqual(record["clock_attestors"], seats[:3])
                self.assertEqual(record["observed_utc"], 101)
                self.assertEqual(verify.call_count, 3)
                self.assertEqual(verify.call_args_list[0].args[-1], ledger.tx_message(body))
                self.assertEqual(verify.call_args_list[1].args[-1], monetary_constitution.time_message(body, seats[1]))
            with self.assertRaisesRegex(ValueError, "monetary authority"):
                clock_record(previous, advanced, {**packet, "proof": {seats[1]: {}}}, assignment)
            with self.assertRaisesRegex(ValueError, "monetary authority"):
                clock_record(previous, advanced, packet, {"evidence_sha256": "economic"})
            changed_accounts = {**accounts, seats[0]: {"balance": 1, "policy": seats[0]}}
            changed = SimpleNamespace(state={**advanced.state, "accounts": changed_accounts})
            with self.assertRaisesRegex(ValueError, "economic custody"):
                clock_record(previous, changed, packet, assignment)


if __name__ == "__main__":
    unittest.main()
