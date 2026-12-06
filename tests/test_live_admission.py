from ipaddress import ip_address
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptogenesis.ledger import LedgerError
from cryptogenesis.wallet import read_json, write_json
from qualification.live_admission import (
    MAX_PENDING, SUBMISSION_RECEIPT, SUBMISSION_REQUEST, LiveNode, TransferQueue,
)
from qualification.live_peer import _listener


class IntakeLedger:
    chain_id = "fixture-chain"
    requires_certified_time = False

    def __init__(self):
        self.next_nonce = 0
        self._state = {"validators": {"v1": {}}}
        self.checked = []

    def prepare_block(self, transactions):
        transaction, = transactions
        self.checked.append(transaction)
        if transaction["body"]["nonce"] != self.next_nonce:
            raise LedgerError("outdated fixture nonce")


def envelope(actor="alice", nonce=0, amount=1, kind="transfer"):
    return {"body": {"kind": kind, "actor": actor, "nonce": nonce, "payload": {"amount": amount, "to": "bob"}},
            "signatures": {"fixture": "credential"}, "approvals": {}, "proof": {}}


class OperatorListenerTests(unittest.TestCase):
    def test_restart_reclaims_the_pinned_port_without_a_second_listener(self):
        address = ip_address("127.0.0.1")
        with _listener(address, 0) as listener:
            listener.listen()
            endpoint = listener.getsockname()
            with self.assertRaises(OSError):
                with _listener(address, endpoint[1]):
                    self.fail("a second operator bound an active listener")
            with socket.create_connection(endpoint, timeout=2) as peer:
                connection, _ = listener.accept()
                with connection:
                    connection.shutdown(socket.SHUT_WR)
                    self.assertEqual(peer.recv(1), b"")
        with _listener(address, endpoint[1]) as restarted:
            restarted.listen()
            self.assertEqual(restarted.getsockname(), endpoint)


class TransferAdmissionTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.node = Path(directory.name)
        self.ledger = IntakeLedger()
        self.path = self.node / "pending.sqlite3"

    def test_durable_current_nonce_admission_and_duplicate_receipt(self):
        queue = TransferQueue(self.path, self.ledger)
        item = envelope()
        receipt = queue.admit(self.ledger, item)
        self.assertEqual(self.ledger.checked, [item])
        queue.close()
        queue = TransferQueue(self.path, self.ledger)
        self.addCleanup(queue.close)
        self.assertEqual(queue.pending(), [item])
        self.assertEqual(queue.admit(self.ledger, item), {**receipt, "duplicate": True})
        with self.assertRaisesRegex(LedgerError, "occupies"):
            queue.admit(self.ledger, envelope(amount=2))
        self.ledger.next_nonce += 1
        queue.prune(self.ledger)
        self.assertEqual(queue.pending(), [])
        with self.assertRaisesRegex(LedgerError, "outdated"):
            queue.admit(self.ledger, item)

    def test_governed_intake_still_calls_the_ledger_and_excludes_registration(self):
        queue = TransferQueue(self.path, self.ledger, governed=True)
        self.addCleanup(queue.close)
        retirement = envelope(actor="governance", kind="retire_family")
        self.assertTrue(queue.admit(self.ledger, retirement)["accepted"])
        self.assertEqual(self.ledger.checked, [retirement])
        with self.assertRaisesRegex(LedgerError, "outside governed live migration"):
            queue.admit(self.ledger, envelope(kind="register"))
        self.assertEqual(queue.pending(), [retirement])

    def test_capacity_order_and_governance_boundary(self):
        queue = TransferQueue(self.path, self.ledger)
        self.addCleanup(queue.close)
        submitted = {}
        for index in reversed(range(MAX_PENDING)):
            item = envelope(actor=f"account-{index}")
            submitted[queue.admit(self.ledger, item)["id"]] = item
        self.assertEqual(queue.pending(), [submitted[digest] for digest in sorted(submitted)])
        with self.assertRaisesRegex(LedgerError, "full"):
            queue.admit(self.ledger, envelope(actor="extra"))
        with self.assertRaisesRegex(LedgerError, "transfers only"):
            queue.admit(self.ledger, envelope(kind="retire-family"))
        self.assertFalse(any(item["body"]["kind"] != "transfer" for item in self.ledger.checked))

    def test_timed_intake_previews_at_the_certified_head(self):
        self.ledger.requires_certified_time = True
        self.ledger._state["certified_time"] = {"timestamp": 1_735_689_601}
        prepare = self.ledger.prepare_block

        def prepare_timed(transactions, *, timestamp):
            self.assertEqual(timestamp, 1_735_689_601)
            return prepare(transactions)

        queue = TransferQueue(self.path, self.ledger)
        self.addCleanup(queue.close)
        item = envelope()
        with patch.object(self.ledger, "prepare_block", side_effect=prepare_timed) as checked:
            self.assertTrue(queue.admit(self.ledger, item)["accepted"])
        checked.assert_called_once_with([item], timestamp=1_735_689_601)

    def test_mailbox_repairs_interrupted_receipt_without_resubmitting(self):
        queue = TransferQueue(self.path, self.ledger)
        self.addCleanup(queue.close)
        node = LiveNode.__new__(LiveNode)
        node.node, node.ledger, node.queue, node.identity = self.node, self.ledger, queue, "v1"
        node.server = SimpleNamespace(sealed={})
        ticket = "a" * 32
        item = envelope()
        write_json(self.node / SUBMISSION_REQUEST, {"request": ticket, "envelope": item})
        node._admit_local()
        receipt = read_json(self.node / SUBMISSION_RECEIPT)
        self.assertTrue(receipt["receipt"]["accepted"])
        self.assertFalse((self.node / SUBMISSION_REQUEST).exists())

        # Crash after booking the receipt and before unlinking the completed request.
        write_json(self.node / SUBMISSION_REQUEST, {"request": ticket, "envelope": item})
        node._admit_local()
        self.assertEqual(read_json(self.node / SUBMISSION_RECEIPT), receipt)
        self.assertEqual(self.ledger.checked, [item])
        self.assertFalse((self.node / SUBMISSION_REQUEST).exists())

    def test_live_initialization_retains_the_injected_peer_transport(self):
        (self.node / "v1").mkdir(mode=0o700)
        ledger = SimpleNamespace(chain_id="fixture", height=0, tip="fixture",
                                 _state={"validators": {}, "retired_validators": [], "accounts": {},
                                         "retired_families": [], "epoch": 0})
        store = SimpleNamespace(ledger=ledger, close=lambda: None)
        server = SimpleNamespace(sealed={}, wire=b"[]")
        with (patch("qualification.unified_network.UnifiedLedger", return_value=ledger),
              patch("qualification.unified_network.UnifiedStore", return_value=store),
              patch("qualification.unified_network.get_peer_value", side_effect=AssertionError("unexpected cleartext"))):
            peer = LiveNode("v1", self.node, {"validators": {}}, None, server, {"v2": 10000},
                            fetch=lambda name, path: {"peer": name, "path": path})
            try:
                self.assertEqual(list(peer._fetch_peers(("v2",), "/messages")),
                                 [{"peer": "v2", "path": "/messages"}])
            finally:
                peer.close()

    def test_activated_store_keeps_local_signer_configuration(self):
        peer = LiveNode.__new__(LiveNode)
        peer.outages = frozenset({"ml-dsa-65"})
        peer.store = SimpleNamespace(outages=peer.outages)
        new_store = SimpleNamespace()

        def activate(instance):
            instance.store = new_store

        with patch("qualification.unified_network._Node._activate", new=activate):
            peer._activate()
        self.assertIs(peer.store, new_store)
        self.assertEqual(peer.store.outages, frozenset({"ml-dsa-65"}))
