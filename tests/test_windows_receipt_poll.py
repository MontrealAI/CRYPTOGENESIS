"""Read-only receipt polling under a real writer lock. No signing or network."""
from contextlib import closing, nullcontext
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from cryptogenesis.submission import TransactionPool
from research.genesis_test import windows_receipt_poll as journey


IDENTITY = "a" * 64
CHAIN = "b" * 96 + ":" + "c" * 96
CERTIFIED = dict(id=IDENTITY, state="certified", admitted_height=1, included_height=2, included_block=CHAIN)


def wait(pool):
    return journey.JourneyNetwork.wait_receipt(SimpleNamespace(pool=pool, error=None), IDENTITY)


def operational(code):
    error = sqlite3.OperationalError("database is locked")
    error.sqlite_errorcode = code
    return error


class ReceiptPolling(unittest.TestCase):
    def test_original_entry_called_once_even_on_error(self):
        original_go = journey.wallet_journey.go
        original = journey.wallet_journey.JourneyNetwork
        def run(argv):
            self.assertIs(journey.wallet_journey.JourneyNetwork, journey.JourneyNetwork)
            self.assertIs(journey.wallet_journey.go, journey.go)
            self.assertEqual(argv, ["--certificate-fixture"])
            raise RuntimeError("stop")
        with patch.object(journey.wallet_journey, "main", side_effect=run) as entry:
            with self.assertRaisesRegex(RuntimeError, "stop"):
                journey.main(["--certificate-fixture"])
            entry.assert_called_once_with(["--certificate-fixture"])
        self.assertIs(journey.wallet_journey.JourneyNetwork, original)
        self.assertIs(journey.wallet_journey.go, original_go)

    def test_only_post_sync_activity_waits_for_fresh_rows(self):
        page = Mock(url="http://localhost/#settings")
        page.expect_response.return_value = nullcontext(
            SimpleNamespace(value=SimpleNamespace(ok=True)))
        with patch.object(journey, "_navigate") as navigate, patch.object(journey, "_expect") as expect:
            journey.go(page, "activity")
            expect.return_value.to_be_enabled.assert_called_once_with(timeout=30_000)
            page.expect_response.assert_called_once_with("**/api/activity", timeout=30_000)
            page.wait_for_function.assert_called_once()
            self.assertIs(page.wait_for_function.call_args.kwargs["arg"], page.query_selector.return_value)
            page.url = "http://localhost/#receive"
            journey.go(page, "activity")
            journey.go(page, "vault")
            self.assertEqual(navigate.call_args_list,
                             [call(page, "activity"), call(page, "activity"), call(page, "vault")])
            page.expect_response.assert_called_once()
            page.wait_for_function.assert_called_once()

    def test_failed_activity_is_terminal(self):
        page = Mock(url="http://localhost/#settings")
        page.expect_response.return_value = nullcontext(
            SimpleNamespace(value=SimpleNamespace(ok=False, status=503)))
        with patch.object(journey, "_navigate") as navigate, patch.object(journey, "_expect"), \
             self.assertRaisesRegex(AssertionError, "503"):
            journey.go(page, "activity")
        navigate.assert_called_once_with(page, "activity")
        page.wait_for_function.assert_not_called()

    def test_actual_exclusive_writer_and_unchanged_record(self):
        with TemporaryDirectory() as tmp:
            pool = TransactionPool(Path(tmp)/"pool", CHAIN)
            with closing(sqlite3.connect(pool.database, isolation_level=None)) as writer:
                # A storage fixture only. It is never accepted as native evidence.
                writer.execute("INSERT INTO envelopes (id,actor,nonce,expiry,envelope,state,"
                               "admitted_height,included_height,included_block) "
                               "VALUES (?,?,0,99,?,'certified',1,2,?)", (IDENTITY, "alice", b"{}", CHAIN))
                writer.execute("BEGIN EXCLUSIVE")
                with self.assertRaises(sqlite3.OperationalError) as locked:
                    journey.wallet_journey.JourneyNetwork.wait_receipt(
                        SimpleNamespace(pool=pool, error=None), IDENTITY)
                self.assertEqual(locked.exception.sqlite_errorcode & 0xff, sqlite3.SQLITE_BUSY)
                # Release only after the poller has actually encountered SQLITE_BUSY.
                with patch.object(journey, "sleep", side_effect=lambda _: writer.rollback()) as delay, \
                     patch.object(pool, "receipt", wraps=pool.receipt) as reads, \
                     patch.object(pool, "submit", side_effect=AssertionError("resubmitted")):
                    self.assertEqual(wait(pool), CERTIFIED)
                    delay.assert_called_once_with(.15)
                    self.assertEqual(reads.call_args_list, [call(IDENTITY), call(IDENTITY)])
                self.assertEqual(writer.execute("SELECT id, state FROM envelopes").fetchall(),
                                 [(IDENTITY, "certified")])
                with pool._connect() as conn:
                    self.assertEqual(conn.execute("PRAGMA synchronous").fetchone()[0], 2)
                    self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_message_alone_and_other_errors_do_not_retry(self):
        for code in (None, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_READONLY, sqlite3.SQLITE_IOERR):
            read = Mock(side_effect=operational(code))
            with self.subTest(code=code), self.assertRaises(sqlite3.OperationalError):
                wait(SimpleNamespace(receipt=read))
            read.assert_called_once_with(IDENTITY)

    def test_expiry_retains_the_busy_error(self):
        busy = operational(sqlite3.SQLITE_BUSY)
        read = Mock(side_effect=busy)
        with patch.object(journey, "monotonic", side_effect=[0, 0, 81, 81]), \
             patch.object(journey, "sleep") as delay, self.assertRaises(TimeoutError) as caught:
            wait(SimpleNamespace(receipt=read))
        self.assertIs(caught.exception.__cause__, busy)
        read.assert_called_once_with(IDENTITY)
        delay.assert_not_called()

    def test_extended_busy_then_pending_then_certified(self):
        read = Mock(side_effect=[operational(sqlite3.SQLITE_BUSY | (1 << 8)),
                                 dict(CERTIFIED, state="queued"), CERTIFIED])
        with patch.object(journey, "sleep") as delay:
            self.assertEqual(wait(SimpleNamespace(receipt=read)), CERTIFIED)
        self.assertEqual(read.call_args_list, [call(IDENTITY)] * 3)
        self.assertEqual(delay.call_count, 2)

    def test_late_or_different_receipt_is_not_accepted(self):
        with self.assertRaisesRegex(ValueError, "identity"):
            wait(SimpleNamespace(receipt=lambda _: dict(CERTIFIED, id="d"*64)))
        with patch.object(journey, "monotonic", side_effect=[0, 0, 81]), self.assertRaises(TimeoutError):
            wait(SimpleNamespace(receipt=lambda _: CERTIFIED))

    def test_relay_error_is_not_a_read_contention(self):
        failure = operational(sqlite3.SQLITE_BUSY)
        fixture = SimpleNamespace(error=failure, pool=Mock())
        with self.assertRaises(sqlite3.OperationalError) as caught:
            journey.JourneyNetwork.wait_receipt(fixture, IDENTITY)
        self.assertIs(caught.exception, failure)
        fixture.pool.receipt.assert_not_called()


if __name__ == "__main__":
    unittest.main()
