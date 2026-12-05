"""Exercise the real isolated v4 Prague worker's certified-time inputs."""

from copy import deepcopy
import unittest

from cryptogenesis.ledger import LedgerError
from sovereign_compute import evm, prague_resource_execution, prague_temporal_execution as temporal


ADDRESS = "77" * 20
HEIGHT = 27
UNIX = 1_796_000_123
# TIMESTAMP -> memory[0]; NUMBER -> memory[32]; RETURN 64 bytes.
CLOCK_CODE = "425f524360205260405ff3"
# Return BLOCKHASH(26), the bounded predecessor in the application context.
PARENT_CODE = "601a405f5260205ff3"


def words(value):
    return tuple(int(value[offset:offset + 64], 16) for offset in range(0, len(value), 64))


class ProjectedLedger:
    """Supply known predecessor accounts without signer, network or local clock access."""

    chain_id = "11" * 48 + ":" + "22" * 48
    tip = "91" * 48 + ":" + "92" * 48
    height = HEIGHT

    def __init__(self, code=CLOCK_CODE):
        self._state = {"accounts": {"origin": {"compute_id": 1, "balance": 100_000, "nonce": 0}},
                       "compute": {"evm": {ADDRESS: {"code": code, "storage": {}, "balance": 0, "nonce": 1}}},
                       "retired_families": [], "certified_time": {"timestamp": UNIX, "slot": 123,
                                                                   "height": HEIGHT, "activation_height": 12}}

    def compute_config(self):
        return {"evm": temporal.PROFILE}


class CertifiedPragueTimeTests(unittest.TestCase):
    def test_query_has_certified_timestamp_and_height_independently(self):
        ledger = ProjectedLedger()
        first = temporal.query(ledger, "origin", ADDRESS, evm.code_commitment(CLOCK_CODE), "")
        ledger._state["certified_time"]["timestamp"] += 61
        second = temporal.query(ledger, "origin", ADDRESS, evm.code_commitment(CLOCK_CODE), "")
        self.assertEqual((first["outcome"], second["outcome"]), ("success", "success"))
        self.assertEqual(words(first["output"]), (UNIX, HEIGHT))
        self.assertEqual(words(second["output"]), (UNIX + 61, HEIGHT))
        self.assertEqual(ledger._state["compute"]["evm"][ADDRESS]["storage"], {})

    def test_apply_uses_validated_staged_time_and_actual_next_height(self):
        ledger = ProjectedLedger()
        ledger.height -= 1
        message = {"to": ADDRESS, "code": evm.code_commitment(CLOCK_CODE), "data": "", "gas": 10_000,
                   "value": 0, "runtime": temporal.PROFILE}
        receipt, gas, events = temporal.apply(ledger, ledger._state, "origin", "evm_call", message, HEIGHT)
        self.assertEqual(words(receipt["output"]), (UNIX, HEIGHT))
        self.assertEqual(gas, receipt["gas_used"])
        self.assertEqual(events, [])
        with self.assertRaisesRegex(LedgerError, "exact active certified-time Prague profile"):
            temporal.apply(ledger, ledger._state, "origin", "evm_call",
                           message | {"runtime": "eels-prague-resource-message-v3"}, HEIGHT)
        with self.assertRaises(LedgerError):
            temporal.apply(ledger, ledger._state, "origin", "evm_call", message | {"timestamp": UNIX + 1}, HEIGHT)

    def test_query_refuses_absent_stale_and_activation_only_clock(self):
        original = ProjectedLedger()
        for problem in (None, {"height": HEIGHT - 1}, {"activation_height": HEIGHT}, {"timestamp": True}):
            with self.subTest(problem=problem):
                ledger = deepcopy(original)
                if problem is None:
                    del ledger._state["certified_time"]
                else:
                    ledger._state["certified_time"].update(problem)
                with self.assertRaises(LedgerError):
                    temporal.query(ledger, "origin", ADDRESS, evm.code_commitment(CLOCK_CODE), "")

    def test_legacy_temporal_value_is_unchanged(self):
        ledger = ProjectedLedger()
        actor = evm.native_address(1)
        rows = {ADDRESS: ledger._state["compute"]["evm"][ADDRESS], actor: {"balance": 100_000, "nonce": 0}}
        request = {"actor": 1, "chain": ledger.chain_id, "tip": ledger.tip, "height": HEIGHT,
                   "static": True, "message": {"to": ADDRESS,"code": evm.code_commitment(CLOCK_CODE),
                                               "data": "", "gas": 10_000, "value": 0}}
        response, _ = prague_resource_execution._exchange(request, rows.get)
        self.assertEqual(response["receipt"]["outcome"], "success")
        self.assertEqual(words(response["receipt"]["output"]), (HEIGHT, HEIGHT))

    def test_apply_preserves_the_actual_predecessor_without_faking_query_history(self):
        ledger = ProjectedLedger(PARENT_CODE)
        message = {"to": ADDRESS, "code": evm.code_commitment(PARENT_CODE), "data": "", "gas": 10_000,
                   "value": 0, "runtime": temporal.PROFILE}
        ledger.height -= 1
        receipt, _, _ = temporal.apply(ledger, ledger._state, "origin", "evm_call", message, HEIGHT)
        self.assertEqual(words(receipt["output"]), (int(ledger.tip[:64], 16),))
        ledger.height += 1
        query = temporal.query(ledger, "origin", ADDRESS, evm.code_commitment(PARENT_CODE), "")
        self.assertEqual(words(query["output"]), (0,))


if __name__ == "__main__":
    unittest.main()
