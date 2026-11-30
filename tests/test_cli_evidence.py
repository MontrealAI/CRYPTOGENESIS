"""Prevent a truthful archive replay from being presented as stronger evidence."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest

from cryptogenesis.archive import write_archive
from cryptogenesis.cli import load_dashboard_snapshot, main
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import Ledger, block_message, envelope, make_genesis, make_policy, tx_message
from cryptogenesis.node import NodeError
from cryptogenesis.wallet import new_keys, sign_message, write_json


class EvidencePresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.keys = {name: new_keys(cls.crypto) for name in ("alice", "bob", "v1", "v2", "v3", "v4")}
        cls.genesis = make_genesis(
            {name: {"balance": 100 if name == "alice" else 0, "policy": make_policy(cls.keys[name].values())}
             for name in ("alice", "bob")},
            {name: make_policy(cls.keys[name].values()) for name in ("v1", "v2", "v3", "v4")})
        ledger = Ledger(cls.genesis, cls.crypto)
        tx = ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1})
        body = ledger.prepare_block([envelope(tx, sign_message(cls.crypto, cls.keys["alice"], tx_message(tx)))])
        cls.block = {"body": body, "certificate": {
            name: sign_message(cls.crypto, cls.keys[name], block_message(body)) for name in ("v1", "v2", "v3")}}

    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="cryptogenesis-evidence-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def fixture(self, blocks=()):
        ledger = Ledger(self.genesis, self.crypto)
        for block in blocks:
            ledger.commit(block)
        write_json(self.root / "genesis.json", self.genesis)
        write_archive(self.root / "public" / "ledger.jsonl", self.genesis, list(blocks))
        self.report = {"schema": "cryptogenesis.delivery-report.v1", "network": {
            "chain_id": ledger.chain_id, "final_tip": ledger.tip, "final_height": ledger.height,
            "validator_processes": 4, "certificate_quorum": 3, "retired_families": [],
            "balances": {name: account["balance"] for name, account in ledger.state["accounts"].items()}}}
        write_json(self.root / "public" / "report.json", self.report)
        return ledger

    def test_report_consistency_is_not_an_independent_history_anchor(self):
        ledger = self.fixture([self.block])
        loaded, _, trust = load_dashboard_snapshot(self.root)
        self.assertEqual(loaded.tip, ledger.tip)
        self.assertTrue(trust["local_genesis_checked"])
        self.assertTrue(trust["report_matches_archive"])
        self.assertFalse(trust["history_anchor_checked"])
        self.assertFalse(trust["anchor_freshness_verified"])

    def test_dashboard_rejects_wrong_chain_head_or_height_in_report(self):
        self.fixture([self.block])
        for key, value in (("chain_id", "wrong"), ("final_tip", "wrong"), ("final_height", 2), ("final_height", True)):
            with self.subTest(key=key, value=value):
                altered = deepcopy(self.report)
                altered["network"][key] = value
                write_json(self.root / "public" / "report.json", altered, replace=True)
                with self.assertRaisesRegex(NodeError, "report does not match"):
                    load_dashboard_snapshot(self.root)

    def test_dashboard_rejects_fabricated_balances_or_policy_summary(self):
        self.fixture([self.block])
        for key, value in (("balances", {"alice": 100, "bob": 0}), ("retired_families", ["lattice"]),
                           ("certificate_quorum", 2), ("validator_processes", 100)):
            with self.subTest(key=key):
                altered = deepcopy(self.report)
                altered["network"][key] = value
                write_json(self.root / "public" / "report.json", altered, replace=True)
                with self.assertRaisesRegex(NodeError, "report does not match"):
                    load_dashboard_snapshot(self.root)

    def test_dashboard_rejects_a_substituted_local_genesis(self):
        self.fixture([self.block])
        changed = deepcopy(self.genesis)
        changed["name"] = "another-network"
        write_json(self.root / "genesis.json", changed, replace=True)
        with self.assertRaises(ValueError):
            load_dashboard_snapshot(self.root)

    def test_supplied_checkpoint_matches_without_claiming_freshness(self):
        ledger = self.fixture([self.block])
        checkpoint = {"schema": 1, "chain_id": ledger.chain_id, "height": ledger.height, "block_id": ledger.tip}
        _, _, trust = load_dashboard_snapshot(self.root, checkpoint)
        self.assertTrue(trust["history_anchor_checked"])
        self.assertEqual(trust["checkpoint_height"], 1)
        self.assertFalse(trust["terminal_tip_checked"])
        self.assertFalse(trust["anchor_freshness_verified"])

    def test_genesis_only_cli_anchor_does_not_claim_recent_history(self):
        ledger = self.fixture()
        checkpoint = {"schema": 1, "chain_id": ledger.chain_id, "height": 0, "block_id": ledger.tip}
        path = self.root / "checkpoint.json"
        write_json(path, checkpoint)
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(["verify", str(self.root / "public" / "ledger.jsonl"), "--checkpoint", str(path),
                         "--expected-tip", ledger.tip])
        result = json.loads(output.getvalue())
        self.assertEqual(code, 0)
        self.assertTrue(result["supplied_anchor_checked"])
        self.assertTrue(result["terminal_tip_checked"])
        self.assertEqual(result["checkpoint_height"], 0)
        self.assertFalse(result["history_anchor_checked"])
        self.assertFalse(result["anchor_freshness_verified"])


if __name__ == "__main__":
    unittest.main()
