from copy import deepcopy
from types import SimpleNamespace
import unittest

from sovereign_compute import evm, native, native_sdk, prague


class EthereumWalletHandoffTests(unittest.TestCase):
    def setUp(self):
        self.address = "ab" * 20
        self.config = {"evm": prague.PROFILE, "profile": native.STRICT_PROFILE, "base_fee": 1,
                       "fuel_price": 2, "compile_byte_fee": 1}
        self.ledger = SimpleNamespace(chain_id="01" * 48 + ":" + "02" * 48,
                                      _state={"accounts": {"owner": {"compute_id": 3}, "other": {"compute_id": 4}},
                                              "compute": {"evm": {self.address: {"code": "f3"}}}},
                                      compute_config=lambda: self.config, transaction=self.transaction)
        self.form = {"schema": native_sdk.ETHEREUM_CALL_HANDOFF, "chain_id": self.ledger.chain_id,
                     "code": evm.code_commitment("f3"), "max_fee": "0x1f",
                     "call": {"from": "0x" + evm.native_address(3), "to": "0x" + self.address.upper(),
                              "input": "0xAB", "value": "0x2", "gas": "0xf"}}

    def transaction(self, operation, owner, payload):
        self.assertEqual((operation, owner), ("compute", "owner"))
        return {"payload": {**payload, "fee": native.required_fee(self.config, payload)}}

    def test_handoff_resolves_certified_owner_code_and_exact_native_fee(self):
        shaped = native_sdk.read_proposal(self.ledger, "owner", self.form)
        self.assertEqual(shaped, {"action": "evm_call", "fee": 31,
                                 "input": {"runtime": prague.PROFILE, "to": self.address, "code": self.form["code"],
                                           "data": "ab", "value": 2, "gas": 15}})

    def test_handoff_refuses_conflicting_context_before_wallet_signing(self):
        with self.assertRaisesRegex(ValueError, "owner's alias"):
            native_sdk.read_proposal(self.ledger, "other", self.form)
        for changes, message in (({"max_fee": "0x1e"}, "fee exceeds"),
                                 ({"chain_id": "wrong"}, "different native chain"),
                                 ({"code": evm.code_commitment("f4")}, "expected certified code")):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, message):
                native_sdk.read_proposal(self.ledger, "owner", {**self.form, **changes})
        draft = deepcopy(self.form)
        draft["call"]["data"] = "0x"
        with self.assertRaisesRegex(ValueError, "exactly one Ethereum input"):
            native_sdk.read_proposal(self.ledger, "owner", draft)
