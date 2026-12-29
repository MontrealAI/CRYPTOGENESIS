"""Run inside the staged observer. These checks need no wallet or private keys."""
import contextlib
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis.crypto import OpenSSLCrypto
import verify


class ObserverTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)

    def skeleton(self):
        for kind in ("block", "witness"):
            for n in range(1, 16):
                (self.path / f"{kind}-{n}").write_bytes(b"{}")
        (self.path / "genesis.json").write_bytes(b"{}")

    def test_height_and_pin(self):
        self.assertEqual(verify.anchors(15, None), verify.WITNESSES)
        self.assertEqual(verify.anchors(16, "f" * 64),
                         {**verify.WITNESSES, 16: "f" * 64})
        for height, pin in ((14, verify.WITNESSES[14]), (15, "1" * 64), (16, None),
                            (16, "0" * 64), (16, "f" * 63), (16, verify.WITNESSES[15]),
                            (verify.continuity._MAX_HEIGHT + 1, "f" * 64)):
            with self.subTest(height=height, pin=pin), self.assertRaises(verify.Rejected):
                verify.anchors(height, pin)

    def test_missing_or_extra_file(self):
        self.skeleton()
        witness = self.path / "witness-9"
        witness.unlink()
        with self.assertRaisesRegex(verify.Rejected, "missing_record"):
            verify.verify(self.path)
        witness.write_bytes(b"{}")
        (self.path / "block-16").touch()
        with self.assertRaisesRegex(verify.Rejected, "unexpected_entry"):
            verify.verify(self.path)

    def test_no_reader_output_on_rejection(self):
        self.skeleton()
        out, err = StringIO(), StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(verify.main([str(self.path)]), 1)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(json.loads(err.getvalue()),
                         {"schema": verify.SCHEMA, "status": "REJECTED", "reason": "record_digest"})

    def test_canonical_regular_files(self):
        fd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, fd)
        item = self.path / "witness-15"
        item.write_bytes(b"{} ")
        with self.assertRaisesRegex(verify.Rejected, "noncanonical_record"):
            verify.record(fd, item.name)
        item.write_bytes(b"{}")
        for n in (14, 15):
            with self.assertRaisesRegex(verify.Rejected, "record_digest"):
                verify.record(fd, item.name, verify.WITNESSES[n])
        link = self.path / "witness-14"
        link.symlink_to(item)
        with self.assertRaises(OSError):
            verify.record(fd, link.name)

    def test_invalid_receipt_id(self):
        with self.assertRaisesRegex(verify.Rejected, "receipt_id"):
            verify.verify(self.path, receipt="not-a-transaction-id")

    def test_unrecognized_zip(self):
        archive = self.path / "TEST-Y-H15.zip"
        archive.write_bytes(b"PK")
        with self.assertRaisesRegex(verify.Rejected, "invalid_archive"):
            verify.verify(archive)
        archive.write_bytes(bytes(verify.ARCHIVE_BYTES))
        with self.assertRaisesRegex(verify.Rejected, "archive_digest"):
            verify.verify(archive)

    @unittest.skipUnless("TEST_Y_READBACK" in os.environ, "requires detached H15 history")
    def test_actual_history_without_signing(self):
        records = Path(os.environ["TEST_Y_READBACK"])
        with patch.object(OpenSSLCrypto, "generate", side_effect=AssertionError), \
                patch.object(OpenSSLCrypto, "sign", side_effect=AssertionError):
            result = verify.verify(records)
        self.assertEqual(result["status"], "VERIFIED_PREFIX")
        self.assertEqual(result["verified_blocks"], 15)
        self.assertEqual(result["head"]["height"], 15)
        self.assertEqual(result["supply_atoms"], str(10**18))
        self.assertEqual(result["visitor"], {"amount_atoms": 1838, "fee_atoms": 27, "balance_atoms": 8135})
        self.assertEqual([x["id"] for x in result["receipts"][12:]],
                         [v[0] for v in verify.PAYMENTS.values()])


if __name__ == "__main__":
    unittest.main()
