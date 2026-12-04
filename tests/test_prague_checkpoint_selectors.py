from types import SimpleNamespace
import unittest

from cryptogenesis.codec import canonical
from sovereign_compute.prague_rpc import CheckpointView, projected_block_hash


class CheckpointSelectorTests(unittest.TestCase):
    def setUp(self):
        self.view = CheckpointView.__new__(CheckpointView)
        self.view.chain = SimpleNamespace(height=44)
        self.view.native_head = {"chain_id": "chain", "height": 44, "block_id": "block", "state_root": "root"}
        self.view.projected_hash = projected_block_hash("block")
        self.view.records = {}
        self.target = "0x" + "11" * 20
        self.other_hash = projected_block_hash("other block")

    def request(self, method, *params):
        return self.view.dispatch(canonical({"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)}))

    def test_same_checkpoint_under_every_registered_selector(self):
        selected = self.view.projected_hash
        for tag in ("latest", "0x2c", {"blockNumber": "0x2c"}, {"blockHash": selected},
                    {"blockHash": selected, "requireCanonical": True},
                    {"blockHash": selected, "requireCanonical": False}):
            with self.subTest(tag=tag):
                self.assertEqual(self.request("eth_getCode", self.target, tag)["result"], "0x")

    def test_never_selects_other_or_ambiguous_state(self):
        for tag in ("0x2b", {"blockNumber": "0x2b"}, {"blockHash": self.other_hash},
                    {"blockHash": self.other_hash, "requireCanonical": True}):
            with self.subTest(tag=tag):
                self.assertEqual(self.request("eth_getCode", self.target, tag)["error"]["code"], -32001)
        for tag in ("safe", "finalized", {"blockHash": "0x2b"}, {"blockNumber": "latest"},
                    {"blockHash": self.other_hash, "blockNumber": "0x2c"},
                    {"blockHash": self.other_hash, "requireCanonical": 1},
                    {"blockNumber": "0x2c", "requireCanonical": True}):
            with self.subTest(tag=tag):
                self.assertEqual(self.request("eth_getCode", self.target, tag)["error"]["code"], -32602)

    def test_checkpoint_descriptor_has_native_identity_and_no_submission(self):
        response = self.request("sovereign_getCheckpoint")["result"]
        self.assertEqual(response["native"], self.view.native_head)
        self.assertEqual(response["projectedBlockHash"], self.view.projected_hash)
        response["native"]["height"] = 0
        self.assertEqual(self.request("sovereign_getCheckpoint")["result"]["native"]["height"], 44)
        self.assertEqual(self.request("sovereign_getCheckpoint", "safe")["error"]["code"], -32602)
        for method in ("eth_getProof", "eth_sendRawTransaction"):
            self.assertEqual(self.request(method)["error"]["code"], -32601)
