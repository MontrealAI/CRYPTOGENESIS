"""Synthetic accounting and Linux publication tests. No native qualification."""
import errno
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from receipt_stream import Receipts, digest, publish


def transfer(nonce=0, amount=23, fee=9):
    return dict(kind="transfer", actor="alice", nonce=nonce,
                payload=dict(to="bob", amount=amount, fee=fee))


def accounts(alice=68, bob=73, treasury=10, nonce=1):
    return {"alice": dict(balance=alice, nonce=nonce),
            "bob": dict(balance=bob, nonce=0),
            "treasury": dict(balance=treasury, nonce=0)}


FIRST = b'[1,"tip-1","root-1","first"]\n'


class Accounting(unittest.TestCase):
    def start(self, *, deferred=None, prefix=None, fees=True):
        out = BytesIO()
        receipts = Receipts(out, deferred=deferred, prefix=prefix)
        genesis = dict(accounts=accounts(100, 50, 1, 0))
        if fees:
            genesis["native_fees"] = dict(collector="treasury", transfer=9)
        receipts.start(genesis)
        receipts.reconcile(genesis["accounts"])
        return receipts

    def test_conservation_and_exact_receipt(self):
        receipts = self.start()
        receipts.record(1, "tip-1", "root-1", transfer(), "first")
        receipts.reconcile(accounts())
        self.assertEqual(receipts.out.getvalue(), FIRST)
        self.assertEqual(receipts.rolling.hexdigest(), sha256(FIRST).hexdigest())
        self.assertEqual((receipts.supply, receipts.fees, receipts.transferred), (151, 9, 23))
        self.assertEqual((receipts.height, receipts.first), (1, "first"))

    def test_without_native_fees(self):
        receipts = self.start(fees=False)
        tx = transfer()
        del tx["payload"]["fee"]
        receipts.record(1, "tip-1", "root-1", tx, "first")
        receipts.reconcile(accounts(77, 73, 1))
        self.assertEqual(receipts.fees, 0)

    def test_wrong_nonce_fee_or_sponsor(self):
        sponsored = transfer()
        sponsored["payload"]["fee_sponsor"] = "bob"
        for tx in (transfer(nonce=1), transfer(fee=10), transfer(fee=8), sponsored):
            with self.subTest(tx=tx):
                receipts = self.start()
                with self.assertRaisesRegex(ValueError, "nonce or fee payer|fee mismatch"):
                    receipts.record(1, "tip-1", "root-1", tx, "first")
                self.assertEqual(receipts.out.getvalue(), b"")
                receipts.reconcile(accounts(100, 50, 1, 0))

    def test_balanced_amount_or_fee_drift_and_nonce_mismatch(self):
        receipts = self.start()
        receipts.record(1, "tip-1", "root-1", transfer(), "first")
        for state in (accounts(67, 74), accounts(68, 72, 11), accounts(nonce=0)):
            with self.subTest(state=state):
                self.assertEqual(sum(a["balance"] for a in state.values()), receipts.supply)
                with self.assertRaisesRegex(ValueError, "balance or nonce mismatch"):
                    receipts.reconcile(state)

    def test_deferred_exactly_once_and_prefix_preserved(self):
        receipts = self.start(deferred="later", prefix=(1, sha256(FIRST).hexdigest()))
        receipts.record(1, "tip-1", "root-1", transfer(), "first")
        receipts.reconcile(accounts())
        self.assertEqual(receipts.settled, 0)
        receipts.record(2, "tip-2", "root-2", transfer(1, 7), "later")
        receipts.reconcile(accounts(52, 80, 19, 2))
        self.assertEqual((receipts.settled, receipts.fees, receipts.transferred), (2, 18, 30))
        # Force a repeated identifier independently of normal native nonce checks.
        with self.assertRaisesRegex(ValueError, "duplicate deferred payment"):
            receipts.record(3, "tip-3", "root-3", transfer(2, 7), "later")

    def test_changed_prefix_despite_same_balances(self):
        for altered in (("tip-1", "root-1", "other"), ("tip-1", "other", "first"),
                        ("other", "root-1", "first")):
            with self.subTest(altered=altered):
                receipts = self.start(prefix=(1, sha256(FIRST).hexdigest()))
                tip, root, identifier = altered
                with self.assertRaisesRegex(ValueError, "earlier receipt prefix changed"):
                    receipts.record(1, tip, root, transfer(), identifier)


@unittest.skipUnless(hasattr(os, "O_DIRECTORY"), "requires directory descriptors")
class Publication(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.dest = self.directory / "index"

    def test_private_staging_and_interruption(self):
        with self.assertRaises(InterruptedError):
            with publish(self.dest) as out:
                out.write(FIRST)
                self.assertFalse(self.dest.exists())
                self.assertEqual(stat.S_IMODE(os.fstat(out.fileno()).st_mode) & 0o077, 0)
                raise InterruptedError("cancelled")
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_competing_publisher_wins_without_clobber(self):
        with self.assertRaises(FileExistsError):
            with publish(self.dest) as out:
                out.write(FIRST)
                with publish(self.dest) as winner:
                    winner.write(b"other complete index")
        self.assertEqual(self.dest.read_bytes(), b"other complete index")
        self.assertEqual(list(self.directory.iterdir()), [self.dest])

    def test_file_sync_failure_does_not_publish(self):
        sync = os.fsync

        def fail_file(fd):
            if stat.S_ISREG(os.fstat(fd).st_mode):
                raise OSError(errno.EIO, "file sync failed")
            return sync(fd)

        with patch("receipt_stream.os.fsync", side_effect=fail_file):
            with self.assertRaisesRegex(OSError, "file sync failed"):
                with publish(self.dest) as out:
                    out.write(FIRST)
        self.assertEqual(list(self.directory.iterdir()), [])
        with publish(self.dest) as out:
            out.write(FIRST)
        self.assertEqual(digest(self.dest), sha256(FIRST).hexdigest())

    def test_directory_sync_failure_signals_uncertain_durability(self):
        sync = os.fsync

        def fail_directory(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError(errno.EIO, "directory sync failed")
            return sync(fd)

        with patch("receipt_stream.os.fsync", side_effect=fail_directory):
            with self.assertRaisesRegex(OSError, "directory sync failed"):
                with publish(self.dest) as out:
                    out.write(FIRST)
        # Link publication succeeded. Visibility cannot establish persistence.
        self.assertEqual(self.dest.read_bytes(), FIRST)
        self.assertEqual(list(self.directory.iterdir()), [self.dest])
        with self.assertRaises(FileExistsError):
            with publish(self.dest):
                self.fail("must not overwrite an uncertain publication")
