"""Adversarial checks for durable voting, real quorum checks, and local I/O."""

from copy import deepcopy
import base64
import http.client
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import tomllib
import unittest
from unittest import mock

from cryptogenesis import cli
from cryptogenesis.reader_identity import READER_VERSION
from cryptogenesis.codec import CodecError, canonical, loads
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import (
    Ledger, LedgerError, block_id, block_message, envelope, make_genesis,
    make_policy, proof_message, tx_message,
)
from cryptogenesis.node import MAX_REQUEST, NodeError, ResearchServer, Store, replay_export
from cryptogenesis.wallet import WalletError, load_wallet, new_keys, read_json, save_wallet, sign_message, write_json


class _FailCommit:
    """Inject a storage commit error before SQLite commits the transaction."""

    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, *args):
        if sql == "COMMIT":
            raise sqlite3.OperationalError("injected durable commit failure")
        return self.connection.execute(sql, *args)

    def __getattr__(self, name):
        return getattr(self.connection, name)


class NodeSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.keys = {name: new_keys(cls.crypto) for name in ("alice", "bob", "v0", "v1", "v2", "v3")}
        cls.rotated = new_keys(cls.crypto)
        cls.genesis = make_genesis(
            {"alice": {"balance": 100, "policy": make_policy(cls.keys["alice"].values())},
             "bob": {"balance": 0, "policy": make_policy(cls.keys["bob"].values())}},
            {name: make_policy(cls.keys[name].values()) for name in ("v0", "v1", "v2", "v3")},
        )
        ledger = Ledger(cls.genesis, crypto=cls.crypto)
        cls.empty = ledger.prepare_block([])
        transfer = ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1})
        signed = envelope(transfer, signatures=sign_message(cls.crypto, cls.keys["alice"], tx_message(transfer)))
        cls.other = ledger.prepare_block([signed])
        cls.certified = {"body": cls.empty, "certificate": {
            name: sign_message(cls.crypto, cls.keys[name], block_message(cls.empty))
            for name in ("v0", "v1", "v2")
        }}

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary.name)
        self.addCleanup(self.temporary.cleanup)
        self.store = self.open_store()

    def test_runtime_version_and_historical_report_are_distinct(self):
        project = Path(__file__).resolve().parents[1] / "pyproject.toml"
        expected = tomllib.loads(project.read_text(encoding="utf-8"))["project"]["version"]
        self.assertEqual(READER_VERSION, expected)
        # The enrolled replay engine keeps its own historical version.
        self.assertEqual(self.store.status()["version"], "0.1.0")
        with mock.patch("cryptogenesis.network.Coordinator") as coordinator, mock.patch.object(cli, "emit") as emit:
            coordinator.return_value.snapshot.return_value = self.store.ledger, {}
            self.assertEqual(cli.main(["status", "--directory", str(self.directory)]), 0)
            self.assertEqual(emit.call_args.args[0]["version"], expected)

        # The dashboard reports its current reader without relabelling earlier evidence.
        original = {"version": "0.1.0"}
        snapshot = self.store.ledger, original, {}
        with mock.patch.object(cli, "load_dashboard_snapshot", return_value=snapshot), \
                mock.patch("cryptogenesis.node.ResearchServer") as server, mock.patch("builtins.print"):
            cli.dashboard(self.directory, 0)
        view = server.call_args.args[1]
        self.assertEqual(view.status()["version"], expected)
        self.assertEqual(server.call_args.args[3], {"version": "0.1.0"})
        self.assertEqual(original, {"version": "0.1.0"})

    def open_store(self, validator="v0", keys=None):
        store = Store(self.directory / "node", self.genesis, validator=validator,
                      keys=self.keys[validator] if keys is None else keys, crypto=self.crypto)
        self.addCleanup(store.close)
        return store

    def certify(self, body, keys=None):
        keys = self.keys if keys is None else keys
        return {"body": body, "certificate": {
            name: sign_message(self.crypto, keys[name], block_message(body),
                               policy=self.store.ledger.state["validators"][name],
                               retired=self.store.ledger.state["retired_families"])
            for name in ("v0", "v1", "v2")
        }}

    def server(self, *, read_only=False):
        server = ResearchServer(("127.0.0.1", 0), self.store, "test-token-" + "x" * 32,
                                read_only=read_only)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()

        def finish():
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.addCleanup(finish)
        return server

    def request(self, server, *, method="POST", path="/vote", headers=None, body=None):
        body = canonical(self.empty) if body is None else body
        if headers is None:
            headers = self.headers(server, len(body))
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        try:
            connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            for key, value in headers:
                connection.putheader(key, value)
            connection.endheaders(body if method == "POST" else None)
            response = connection.getresponse()
            data = response.read()
            return response.status, data, dict(response.getheaders())
        finally:
            connection.close()

    @staticmethod
    def headers(server, size):
        return [("Host", f"127.0.0.1:{server.server_port}"),
                ("Authorization", "Bearer " + server.token),
                ("Content-Type", "application/json"), ("Content-Length", str(size))]

    def test_vote_is_durable_and_same_proposal_is_idempotent_after_restart(self):
        vote = self.store.vote(self.empty)
        self.store.close()
        restarted = self.open_store()
        self.assertEqual(restarted.vote(self.empty), vote)
        with self.assertRaisesRegex(NodeError, "locked"):
            restarted.vote(self.other)
        self.assertEqual(restarted.db.execute("SELECT COUNT(*) FROM votes").fetchone()[0], 1)

    def test_second_process_cannot_own_the_same_node_store(self):
        with self.assertRaises(BlockingIOError):
            self.open_store()
        self.assertEqual(self.store.vote(self.empty)["block_id"], block_id(self.empty))

    def test_group_or_world_accessible_node_directory_is_rejected(self):
        path = self.directory / "unsafe-node"
        path.mkdir(mode=0o755)
        path.chmod(0o755)  # Keep the refusal fixture group-readable even under a private umask.
        with self.assertRaisesRegex(NodeError, "private"):
            Store(path, self.genesis, crypto=self.crypto)

    def test_validator_identity_is_pinned_on_restart(self):
        self.store.vote(self.empty)
        self.store.close()
        with self.assertRaisesRegex(NodeError, "identity"):
            self.open_store("v1")

    def test_corrupt_cached_vote_is_never_returned(self):
        self.store.vote(self.empty)
        self.store.db.execute("UPDATE votes SET data='{}'")
        with self.assertRaisesRegex(NodeError, "vote lock"):
            self.store.vote(self.empty)
        with self.assertRaises(NodeError):
            self.store.vote(self.other)

    def test_corrupt_pending_vote_is_rejected_at_restart(self):
        self.store.vote(self.empty)
        self.store.db.execute("UPDATE votes SET data='{}'")
        self.store.close()
        with self.assertRaisesRegex(NodeError, "vote lock"):
            self.open_store()

    def test_corrupt_historical_vote_is_rejected_at_restart(self):
        self.store.vote(self.empty)
        self.store.commit(self.certified)
        self.store.db.execute("UPDATE votes SET data='{}'")
        self.store.close()
        with self.assertRaisesRegex(NodeError, "vote lock"):
            self.open_store()

    def test_vote_signature_tampering_is_detected_at_restart(self):
        self.store.vote(self.empty)
        record = loads(self.store.db.execute("SELECT data FROM votes").fetchone()[0])
        signature = bytearray(base64.b64decode(record["vote"]["signatures"]["ed25519"]))
        signature[0] ^= 1
        record["vote"]["signatures"]["ed25519"] = base64.b64encode(signature).decode()
        self.store.db.execute("UPDATE votes SET data=?", (canonical(record).decode(),))
        self.store.close()
        with self.assertRaisesRegex(NodeError, "vote lock"):
            self.open_store()

    def test_vote_height_and_identifier_cannot_be_rebound(self):
        self.store.vote(self.empty)
        self.store.db.execute("UPDATE votes SET height=2, id='altered'")
        self.store.close()
        with self.assertRaises(NodeError):
            self.open_store()

    def test_failed_block_commit_does_not_advance_memory_or_disk(self):
        before = self.store.status()
        connection = self.store.db
        self.store.db = _FailCommit(connection)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                self.store.commit(self.certified)
        finally:
            self.store.db = connection
        self.assertEqual(self.store.status(), before)
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM blocks").fetchone()[0], 0)
        self.assertFalse(connection.in_transaction)
        self.store.commit(self.certified)
        self.assertEqual(self.store.ledger.height, 1)

    def test_failed_vote_commit_releases_no_vote_and_leaves_no_lock(self):
        connection = self.store.db
        self.store.db = _FailCommit(connection)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                self.store.vote(self.empty)
        finally:
            self.store.db = connection
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM votes").fetchone()[0], 0)
        self.assertFalse(connection.in_transaction)
        self.assertEqual(self.store.vote(self.other)["block_id"], block_id(self.other))

    def test_copied_vote_does_not_become_a_validator_quorum(self):
        signatures = self.certified["certificate"]["v0"]
        forged = {"body": self.empty, "certificate": {name: signatures for name in ("v0", "v1", "v2")}}
        with self.assertRaises(LedgerError):
            self.store.commit(forged)
        self.assertEqual(self.store.ledger.height, 0)
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM blocks").fetchone()[0], 0)

    def test_single_signature_family_per_validator_is_insufficient(self):
        forged = deepcopy(self.certified)
        for name in forged["certificate"]:
            forged["certificate"][name] = {"ed25519": forged["certificate"][name]["ed25519"]}
        with self.assertRaises(LedgerError):
            self.store.commit(forged)

    def test_duplicate_json_validator_ids_are_rejected(self):
        with self.assertRaises(CodecError):
            loads('{"v0":{},"v0":{},"v1":{}}')

    def test_historical_votes_validate_under_old_keys_after_rotation(self):
        self.store.vote(self.empty)
        self.store.commit(self.certified)
        ledger = self.store.ledger
        policy = make_policy(self.rotated.values(), version=2)
        body = ledger.transaction("rotate_validator", "governance", {"validator": "v0", "policy": policy})
        transaction = envelope(body,
            proof=sign_message(self.crypto, self.rotated, proof_message(body)),
            approvals={name: sign_message(self.crypto, self.keys[name], tx_message(body))
                       for name in ("v0", "v1", "v2")})
        proposal = ledger.prepare_block([transaction])
        self.store.vote(proposal)
        self.store.commit(self.certify(proposal))
        with self.assertRaisesRegex(NodeError, "rotated wallet"):
            self.store.vote(self.store.ledger.prepare_block([]))
        self.store.close()
        with self.assertRaisesRegex(NodeError, "rotated wallet"):
            self.open_store()
        restarted = self.open_store(keys=self.rotated)
        vote = restarted.vote(restarted.ledger.prepare_block([]))
        self.assertEqual(vote["validator"], "v0")
        self.assertEqual(restarted.ledger.height, 2)

    def test_retirement_requires_two_remaining_families(self):
        ledger = self.store.ledger
        body = ledger.transaction("retire_family", "governance", {"family": "elliptic-curve"})
        transaction = envelope(body, approvals={
            name: sign_message(self.crypto, self.keys[name], tx_message(body))
            for name in ("v0", "v1", "v2")})
        proposal = ledger.prepare_block([transaction])
        self.store.vote(proposal)
        self.store.commit(self.certify(proposal))
        ledger = self.store.ledger
        transfer = ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1})
        all_signatures = sign_message(self.crypto, self.keys["alice"], tx_message(transfer))
        insufficient = {name: all_signatures[name] for name in ("ed25519", "ml-dsa-65")}
        with self.assertRaises(LedgerError):
            ledger.prepare_block([envelope(transfer, signatures=insufficient)])
        healthy = {name: all_signatures[name] for name in ("ml-dsa-65", "slh-dsa-sha2-128f")}
        proposal = ledger.prepare_block([envelope(transfer, signatures=healthy)])
        self.store.vote(proposal)
        self.store.commit(self.certify(proposal))
        self.assertEqual(self.store.ledger.state["accounts"]["bob"]["balance"], 1)
        self.store.close()
        restarted = self.open_store()
        self.assertEqual(restarted.ledger.height, 2)
        self.assertEqual(restarted.ledger.state["retired_families"], ["elliptic-curve"])

    def test_export_cannot_request_an_alternative_signature_verifier(self):
        data = self.store.export()
        data["crypto"] = "simulate_compromise"
        with self.assertRaises(NodeError):
            replay_export(data)

    def test_valid_local_request_and_read_only_dashboard(self):
        server = self.server(read_only=True)
        status, _, headers = self.request(server, method="GET", path="/state")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        with mock.patch.object(self.store, "vote", side_effect=AssertionError("must not execute")):
            status, _, _ = self.request(server)
        self.assertEqual(status, 403)

    def test_origin_host_and_control_token_are_all_enforced(self):
        server = self.server()
        baseline = self.headers(server, len(canonical(self.empty)))
        cases = [
            [(key, "attacker.invalid" if key == "Host" else value) for key, value in baseline],
            baseline + [("Origin", "https://attacker.invalid")],
            baseline + [("Origin", f"http://127.0.0.1:{server.server_port}"), ("Origin", "https://attacker.invalid")],
            baseline + [("Host", f"127.0.0.1:{server.server_port}")],
            [(key, value) for key, value in baseline if key != "Authorization"],
            baseline + [("Authorization", "Bearer incorrect")],
            [(key, "Bearer é" if key == "Authorization" else value) for key, value in baseline],
        ]
        for headers in cases:
            with self.subTest(headers=[key for key, _ in headers]):
                self.assertEqual(self.request(server, headers=headers)[0], 403)
        self.assertEqual(self.store.db.execute("SELECT COUNT(*) FROM votes").fetchone()[0], 0)
        self.assertEqual(self.request(server)[0], 200)

    def test_malformed_and_ambiguous_lengths_receive_explicit_rejection(self):
        server = self.server()
        baseline = [(key, value) for key, value in self.headers(server, 1) if key != "Content-Length"]
        cases = [
            ([("Content-Length", "9" * 5000)], 400),
            ([("Content-Length", "²")], 400),
            ([("Content-Length", "-1")], 400),
            ([("Content-Length", "1"), ("Content-Length", "1")], 400),
            ([("Content-Length", "1"), ("Transfer-Encoding", "chunked")], 400),
            ([("Content-Length", str(MAX_REQUEST + 1))], 413),
        ]
        for additional, expected in cases:
            with self.subTest(expected=expected, count=len(additional)):
                self.assertEqual(self.request(server, headers=baseline + additional, body=b"0")[0], expected)

    def test_duplicate_content_types_are_rejected(self):
        server = self.server()
        headers = self.headers(server, 2) + [("Content-Type", "text/plain")]
        self.assertEqual(self.request(server, headers=headers, body=b"{}")[0], 415)

    def test_wallet_permissions_symlinks_and_private_public_mismatch(self):
        path = self.directory / "wallet.json"
        save_wallet(path, self.keys["alice"])
        loaded = load_wallet(path, self.crypto)
        self.assertEqual(set(loaded), set(self.keys["alice"]))
        alias = self.directory / "alias.json"
        alias.symlink_to(path)
        with self.assertRaises(WalletError):
            load_wallet(alias, self.crypto)
        os.chmod(path, 0o644)
        with self.assertRaises(WalletError):
            load_wallet(path, self.crypto)
        os.chmod(path, 0o600)
        data = read_json(path)
        data["keys"]["ed25519"]["private_pem"] = self.keys["bob"]["ed25519"].private_pem.decode()
        write_json(path, data, replace=True)
        with self.assertRaises(ValueError):
            load_wallet(path, self.crypto)

    def test_fifo_input_is_rejected_without_blocking(self):
        fifo = self.directory / "wallet-fifo"
        os.mkfifo(fifo, 0o600)
        code = "from pathlib import Path; import sys; from cryptogenesis.wallet import read_json; read_json(Path(sys.argv[1]))"
        result = subprocess.run([sys.executable, "-c", code, str(fifo)], capture_output=True, timeout=3)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"regular file", result.stderr)


if __name__ == "__main__":
    unittest.main()
