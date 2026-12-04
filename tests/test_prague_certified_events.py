from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from sovereign_compute.prague_rpc import CertifiedEvents, CheckpointView


CONTRACT = "11" * 20
TOPIC = "22" * 32
OTHER = "33" * 32


class CertifiedEventTests(unittest.TestCase):
    def setUp(self):
        self.index = CertifiedEvents()
        self.view = CheckpointView.__new__(CheckpointView)
        self.view.events = self.index
        self.view.chain = SimpleNamespace(height=5)
        non_evm = {"body": {"kind": "transfer", "nonce": 1}}
        self.item = {"body": {"kind": "compute", "nonce": 2, "payload": {"action": "evm_call"}}}
        self.transaction = transaction_id(self.item)
        self.event = {"address": CONTRACT, "topics": [TOPIC, OTHER], "data": "42"}
        self.receipt = {"height": 4, "status": "committed", "evm": {"logs": [self.event, self.event]}}
        self.add(4, [non_evm, self.item], {self.transaction: self.receipt})
        self.add(5, [], {})

    def add(self, height, transactions, receipts, *, timestamp=None):
        state = {"compute": {"receipts": receipts}}
        ledger = SimpleNamespace(height=height, _state=state, tip=f"commitment-{height}", chain_id="native-chain")
        self.index.add(ledger, transactions, f"state-root-{height}", timestamp=timestamp)

    def request(self, method, *params):
        return self.view.dispatch(canonical({"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)}))

    def logged(self, **criteria):
        return self.request("eth_getLogs", {"fromBlock": "0x4", **criteria})

    def test_canonical_shape_and_original_certified_order(self):
        first, second = self.logged(address=["0x" + CONTRACT], topics=[None, ["0x" + OTHER]])["result"]
        self.assertEqual(first["logIndex"], "0x0")
        self.assertEqual(second["logIndex"], "0x1")
        self.assertEqual(first["transactionIndex"], "0x1")
        self.assertEqual(first["transactionHash"], "0x" + self.transaction)
        self.assertEqual((first["removed"], first["data"]), (False, "0x42"))
        self.assertNotIn("blockTimestamp", first)
        self.assertEqual(self.request("eth_getLogs", {"blockHash": first["blockHash"]})["result"], [first, second])
        self.assertEqual(self.request("eth_getLogs", {})["result"], [])
        self.assertEqual(self.logged(topics=["0x" + OTHER])["result"], [])
        self.assertEqual(self.logged(topics=[None, None, None])["result"], [])
        native = self.request("sovereign_getNativeReceipt", "0x" + self.transaction)["result"]
        self.assertEqual(native["nativeStateRoot"], "state-root-4")
        self.assertEqual(native["nativeBlockId"], "commitment-4")
        self.assertEqual(native["receipt"], self.receipt)

    def test_timed_logs_report_their_own_unix_time_independently_of_height(self):
        timestamp = 1_775_000_000
        receipt = {**self.receipt, "height": 5}
        self.add(5, [self.item], {self.transaction: receipt}, timestamp=timestamp)
        timeless, _, timed, _ = self.logged()["result"]
        self.assertNotIn("blockTimestamp", timeless)
        self.assertEqual(timed["blockNumber"], "0x5")
        self.assertEqual(timed["blockTimestamp"], hex(timestamp))

    def test_refuses_unavailable_or_uncertified_intervals(self):
        self.assertEqual(self.logged(fromBlock="0x3")["error"]["code"], 4444)
        self.assertEqual(self.logged(fromBlock="0x5", toBlock="0x4")["error"]["code"], -32602)
        self.assertEqual(self.logged(toBlock="0x6")["error"]["code"], -32602)
        self.assertEqual(self.logged(toBlock="safe")["error"]["code"], -32602)
        self.assertEqual(self.logged(blockHash="0x" + TOPIC)["error"]["code"], -32602)
        self.assertEqual(self.request("eth_getLogs", {"blockHash": "0x" + OTHER})["error"]["code"], 4444)
        self.add(5, [self.item], {})
        self.assertEqual(self.logged(address="0x" + "00" * 20)["error"]["code"], 4444)

    def test_refuses_unbounded_response_and_keeps_native_submission_outside_rpc(self):
        with patch("sovereign_compute.prague_rpc.MAX_RESPONSE_LOGS", 1):
            self.assertEqual(self.logged()["error"]["code"], -32005)
        self.assertEqual(self.logged(topics=[["0x" + TOPIC] * 65])["error"]["code"], -32602)
        self.assertEqual(self.request("eth_getTransactionReceipt", "0x" + self.transaction)["error"]["code"], -32601)
        self.assertEqual(self.request("eth_sendRawTransaction", "0x42")["error"]["code"], -32601)
