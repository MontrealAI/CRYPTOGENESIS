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

    def test_recovery_never_retries_or_grants_authority(self):
        payment = verify.PAYMENTS[13][0]
        report = dict(head={}, profile_sha256="", genesis_sha256=verify.GENESIS, supply_atoms="",
                      freshness="UNKNOWN", witness_sha256="", visitor={}, verified_blocks=2,
                      status="VERIFIED_PREFIX", receipts=[{"id": payment, "kind": "transfer"},
                                                          {"id": "b"*64, "kind": "compute"}])
        for txid, status in [(payment, "FINALIZED_IN_PREFIX"), ("a"*64, "UNRESOLVED"),
                             ("b"*64, "NOT_A_TRANSFER")]:
            result = verify.reconcile(report, txid)
            self.assertEqual(result["status"], status)
            self.assertIs(result["retry"], False)
            self.assertEqual(result["permissions"], [])
            self.assertEqual(result["receipt"] is None, txid != payment)
        with self.assertRaisesRegex(verify.Rejected, "receipt_id"):
            verify.reconcile(report, payment[:12])
        with self.assertRaisesRegex(verify.Rejected, "incomplete_replay"):
            verify.reconcile(dict(report, verified_blocks=3), payment)
        report["receipts"][1] = report["receipts"][0]
        with self.assertRaisesRegex(verify.Rejected, "duplicate_receipt"):
            verify.reconcile(report, payment)

    def test_projection_retains_authority_and_ownership(self):
        import transition
        from types import SimpleNamespace
        from copy import deepcopy
        state = dict(accounts={"visitor": dict(balance=20, nonce=1, policy=1, compute_id=7),
                               "treasury": dict(balance=1)}, validators={"node1": 1},
                     founding={"scope": []}, compute={"storage": 42}, revoked_validator_keys=[])
        original = deepcopy(state)
        def project(data):
            return transition.protected(SimpleNamespace(state=data))
        anchor = project(state)
        self.assertEqual(state, original)
        state["accounts"]["visitor"].update(balance=10, nonce=2)
        self.assertEqual(project(state), anchor)
        for path, value in [(("accounts", "visitor", "policy"), 2),
                            (("accounts", "visitor", "compute_id"), 8),
                            (("accounts", "treasury", "balance"), 0),
                            (("validators", "node1"), 2), (("founding", "scope"), ["extra"]),
                            (("compute", "storage"), 43), (("revoked_validator_keys",), ["key"])]:
            data = deepcopy(state)
            parent = data
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = value
            self.assertNotEqual(project(data), anchor)

    @unittest.skipUnless("TEST_Y_READBACK" in os.environ, "requires detached H15 history")
    def test_actual_history_without_signing(self):
        records = Path(os.environ["TEST_Y_READBACK"])
        with patch.object(OpenSSLCrypto, "generate", side_effect=AssertionError), \
                patch.object(OpenSSLCrypto, "sign", side_effect=AssertionError):
            result = verify.verify(records)
            gate = verify.verify(records, preflight=True)
        self.assertEqual(gate["status"], "HOLD")
        self.assertEqual(gate["head"], result["head"])
        self.assertEqual(gate["additional_payment_upper_bound"], 813)
        self.assertEqual(result["status"], "VERIFIED_PREFIX")
        self.assertEqual(result["verified_blocks"], 15)
        self.assertEqual(result["head"]["height"], 15)
        self.assertEqual(result["supply_atoms"], str(10**18))
        self.assertEqual(result["visitor"], {"amount_atoms": 1838, "fee_atoms": 27, "balance_atoms": 8135})
        self.assertEqual([x["id"] for x in result["receipts"][12:]],
                         [v[0] for v in verify.PAYMENTS.values()])


if __name__ == "__main__":
    unittest.main()
