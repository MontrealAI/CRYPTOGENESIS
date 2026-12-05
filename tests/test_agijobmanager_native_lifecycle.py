"""Check the frozen native plan and readback without signer access."""

from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from qualification.agijobmanager_head_to_head import native_lifecycle as lane


class NativeLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.frozen, self.geth = lane.references()
        self.work = self.frozen["workload"]
        self.records = lane.geth_steps(self.work, self.geth)
        self.points = self.geth["roles"] | {"manager": self.geth["manager"], "token": self.geth["token"]}

    def test_frozen_workload_and_strict_negative_controls(self):
        local = lane.steps(self.work, self.geth["roles"], self.geth["token"], self.geth["manager"])
        self.assertEqual(len(self.records), 28)
        self.assertEqual([item.actor for item in local if item.label.endswith(" validateJob")], list(lane.REVIEWERS))
        self.assertEqual([(row.label, row.refusal) for row in local if row.refusal], [
            ("reviewer1 finalizeJob", "InvalidState()"), ("agent acceptJob", "NotAuthorized()"),
            ("employer acceptJob", "InvalidState()"), ("employer cancelJob", "JobNotFound()")])
        bad = deepcopy(self.geth)
        bad["transactions"][-1]["inputSha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "frozen comparator step differs"):
            lane.geth_steps(self.work, bad)

    def test_logs_validate_certified_timestamp_and_reviewer_credential(self):
        approval = self.records[20]
        logs = lane.normalized_logs(approval["logs"], self.points, int(approval["unix"]))
        self.assertEqual(logs[-1], {"contract": "manager", "event": "JobApprovalThresholdReached",
                                    "indexed": [0], "data": ["certified-unix"]})
        with self.assertRaisesRegex(ValueError, "certified timestamp"):
            lane.normalized_logs(approval["logs"], self.points, int(approval["unix"]) + 1)
        false = deepcopy(approval["logs"])
        false[2]["topics"][-1] = "0x" + "00" * 32
        with self.assertRaisesRegex(ValueError, "different reviewer credential"):
            lane.normalized_logs(false, self.points, int(approval["unix"]))
        refund = self.records[26]
        self.assertEqual(lane.normalized_logs(refund["logs"], self.points, int(refund["unix"])), [
            {"contract": "token", "event": "Transfer", "indexed": ["manager", "employer"], "data": [1]},
            {"contract": "manager", "event": "JobCancelled", "indexed": [1], "data": []}])

    def test_unsigned_sequence_binds_future_nonces_heights_and_time(self):
        actors = {role: f"native-{role}" for role in lane.ROLES}
        addresses = {role: lane.address(point) for role, point in self.geth["roles"].items()}
        token, manager = lane.address(self.geth["token"]), lane.address(self.geth["manager"])

        def transaction(kind, actor, payload, *, valid_for):
            return {"kind": kind, "actor": actor, "nonce": 9, "payload": payload, "valid_until": 20 + valid_for}

        chain = SimpleNamespace(transaction=transaction, state={"certified_time": {"timestamp": 1000}})
        reader = SimpleNamespace(chain=chain, addresses=addresses, token=token, manager=manager, actors=actors,
                                 codes={token: "token-commitment", manager: "manager-commitment"})

        def proposal(_chain, _actor, action, data):
            return {"payload": {"action": action, "input": data | {"runtime": lane.prague_state_intent.PROFILE},
                                "fee": 2_000_003}}

        with patch.object(lane.native_sdk, "proposal", side_effect=proposal):
            plan = lane.unsigned_calls(reader, self.frozen, self.geth)
        self.assertEqual(Counter(item["role"] for item in plan),
                         {"governor": 10, "employer": 7, "agent": 4, "reviewer1": 3, "reviewer2": 2, "reviewer3": 2})
        observed = Counter()
        for index, item in enumerate(plan, 1):
            self.assertEqual((item["index"], item["body"]["valid_until"], item["certified_unix"]), (index, 20 + index, 1000 + index))
            who = item["role"]
            self.assertEqual(item["body"]["nonce"], 9 + observed[who])
            self.assertEqual(item["body"]["actor"], actors[who])
            self.assertEqual(item["body"]["payload"]["input"]["value"], 0)
            self.assertNotIn("signatures", item)
            observed[who] += 1

    def test_digest_check_rejects_unretained_input(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "pin.json"
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError, "input digest mismatch"):
                lane.checked_json(path, "0" * 64)

    def test_refusal_must_preserve_application_state_and_match_native_fee_and_nonce(self):
        target = lane.address(self.geth["manager"])
        reference = self.records[21]
        body = {"actor": "reviewer-0", "payload": {"fee": 2_000_003, "input": {"to": target}}}
        call = {"label": "reviewer1 finalizeJob", "role": "reviewer1", "body": body,
                "certified_unix": int(reference["unix"]), "refusal": "InvalidState()",
                "geth_transaction_gas": int(reference["gasUsed"])}
        packet = {"body": body, "signatures": {name: "unit-fixture" for name in lane.ledger.PQ_ONLY_ALGORITHMS},
                  "approvals": {}, "proof": {}}
        txid = lane.transaction_id(packet)
        block = {"body": {"timestamp": call["certified_unix"], "slot": 7, "transactions": [packet]}}
        before = SimpleNamespace(state={"certified_time": {"slot": 6}, "accounts": {
            "reviewer-0": {"balance": 200, "nonce": 5}, "collector": {"balance": 0, "nonce": 0}},
            "compute": {"evm": {"approved-job": True}}},
            compute_config=lambda: {"base_fee": 3, "fuel_price": 1},
            split_fee=lambda _state, fee: {"collector": fee})
        after = SimpleNamespace(height=42, tip="checked-tip", state=deepcopy(before.state))
        after.state["accounts"]["reviewer-0"] = {"balance": 147, "nonce": 6}
        after.state["accounts"]["collector"]["balance"] = 53
        receipt = {"evm": {"address": target, "outcome": "reverted", "output": lane.selector("InvalidState()"),
                          "logs": [], "gas_used": 50}, "status": "reverted", "fee": 53,
                   "evm_profile": lane.prague_state_intent.PROFILE,
                   "evm_meter": {"reserved_fee": 2_000_003, "gas_limit": 2_000_000, "charged_gas": 50,
                                 "settlement": "execution"}}
        after.state["compute"]["receipts"] = {txid: receipt}
        with patch.object(lane.sdk, "native_supply", return_value={"total": "200"}):
            qualified = lane.verify_call(before, after, block, call, self.points, self.points, reference)
            self.assertEqual(qualified["native_fee_credits_and_debits_test_atomic"], {"reviewer-0": -53, "collector": 53})
            receipt["fee"] += 1
            with self.assertRaisesRegex(ValueError, "reservation or fee"):
                lane.verify_call(before, after, block, call, self.points, self.points, reference)
            receipt["fee"] -= 1
            after.state["compute"]["evm"]["approved-job"] = False
            with self.assertRaisesRegex(ValueError, "left application effects"):
                lane.verify_call(before, after, block, call, self.points, self.points, reference)


if __name__ == "__main__":
    unittest.main()
