import json
from pathlib import Path
import tempfile
import unittest

from qualification import civilization_native as native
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
        from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
