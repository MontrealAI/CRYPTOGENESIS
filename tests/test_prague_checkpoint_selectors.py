from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptogenesis.codec import MAX_STRING, canonical
from sovereign_compute.prague_rpc import MAX_BATCH_REQUESTS, CheckpointView, projected_block_hash


class CheckpointSelectorTests(unittest.TestCase):
    def setUp(self):
        self.view = CheckpointView.__new__(CheckpointView)
        self.view.chain = SimpleNamespace(height=44)
        self.view.chain_id = 42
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

    def test_read_batch_preserves_checkpoint_ids_and_per_request_refusals(self):
        batch = [
            {"jsonrpc": "2.0", "id": 0, "method": "sovereign_getCheckpoint"},
            {"jsonrpc": "2.0", "id": "code", "method": "eth_getCode",
             "params": [self.target, {"blockHash": self.view.projected_hash}]},
            {"jsonrpc": "2.0", "id": "unavailable", "method": "eth_getCode",
             "params": [self.target, "0x2b"]},
            {"jsonrpc": "2.0", "id": "write", "method": "eth_sendRawTransaction", "params": ["0x"]},
            {"jsonrpc": "2.0", "method": "eth_getCode"},
        ]
        before = self.view.native_head.copy()
        head, code, unavailable, write, notification = self.view.dispatch(canonical(batch))
        self.assertEqual((head["id"], head["result"]["native"]), (0, before))
        self.assertEqual((code["id"], code["result"]), ("code", "0x"))
        self.assertEqual((unavailable["id"], unavailable["error"]["code"]), ("unavailable", -32001))
        self.assertEqual((write["id"], write["error"]["code"]), ("write", -32601))
        self.assertEqual((notification["id"], notification["error"]["code"]), (None, -32600))
        self.assertEqual(self.view.native_head, before)

    def test_read_batch_limits_request_count_and_execution_before_dispatch(self):
        cheap = {"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber"}
        self.assertEqual(len(self.view.dispatch(canonical([cheap] * MAX_BATCH_REQUESTS))), MAX_BATCH_REQUESTS)
        costly = {"jsonrpc": "2.0", "id": 2, "method": "sov_getTokenBalanceUnits"}
        call = {"jsonrpc": "2.0", "id": 3, "method": "eth_call"}
        with patch.object(self.view, "_dispatch_request", side_effect=AssertionError("batch dispatched")):
            for batch in ([cheap] * (MAX_BATCH_REQUESTS + 1), [cheap, costly, call]):
                with self.subTest(count=len(batch)):
                    reply = self.view.dispatch(canonical(batch))
                    self.assertEqual((reply["id"], reply["error"]["code"]), (None, -32005))

    def test_read_batch_refuses_an_oversized_aggregate_response(self):
        item = {"jsonrpc": "2.0", "id": 1, "method": "eth_getLogs"}
        bounded = {"jsonrpc": "2.0", "id": 1, "result": "x" * MAX_STRING}
        with patch.object(self.view, "_dispatch_request", return_value=bounded):
            reply = self.view.dispatch(canonical([item] * MAX_BATCH_REQUESTS))
        self.assertEqual((reply["id"], reply["error"]["code"]), (None, -32005))
