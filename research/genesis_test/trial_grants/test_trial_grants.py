"""Native transaction construction with a synthetic view and stub proof checks."""
import unittest
from copy import deepcopy
from unittest.mock import Mock

from cryptogenesis.ledger import Ledger, proof_message, tx_message
from trial_grants import FEES, checked_message, draft

from cryptogenesis.codec import digest
PIN = digest("genesis", {"fixture": True})


def policy(i):
    return dict(version=1, threshold=2, keys={"ml-dsa-65": "m"+i, "slh-dsa-sha2-128f": "s"+i})


class View:
    transaction = Ledger.transaction
    _check_federation_kind = Ledger._check_federation_kind
    height = 0
    chain_id = PIN

    def __init__(self):
        self.genesis = self._genesis = dict(native_asset=dict(symbol="TEST", decimals=0),
                                            native_fees=FEES.copy())
        self.state = self._state = dict(accounts=dict(sponsor=dict(
            balance=9799, nonce=0, policy=policy("s"))), retired_families=[])
        self._payment = Mock()
        self._authorize = Mock()


class Trial(unittest.TestCase):
    def setUp(self):
        self.c = View()
        self.r = [("wallet-a", policy("a")), ("wallet-b", policy("b"))]

    def grant(self, name="wallet-a"):
        return draft(self.c, PIN, self.r, name)

    def test_bound_retry(self):
        body = self.grant()
        self.c.height = 99
        self.assertEqual(self.grant(), body)
        self.assertEqual(body["payload"]["fee"], 14)
        self.assertEqual(body["payload"]["amount"], 100)
        self.assertEqual(checked_message(self.c, PIN, self.r, body, {}), tx_message(body))
        self.c._authorize.assert_called_once_with(policy("a"), {}, proof_message(body), [], all_keys=True)
        self.c.height = 100
        self.assertRaises(ValueError, self.grant)

    def test_sequence(self):
        self.assertRaises(ValueError, self.grant, "wallet-b")
        accounts = self.c.state["accounts"]
        accounts["sponsor"].update(nonce=1, balance=9685)
        self.assertRaises(ValueError, self.grant, "wallet-b")
        accounts["wallet-a"] = dict(policy=policy("a"))
        self.assertRaises(ValueError, self.grant)
        self.assertEqual(self.grant("wallet-b")["nonce"], 1)
        accounts["sponsor"].update(nonce=2, balance=9571)
        for name in ("wallet-a", "wallet-b", "wallet-c"):
            self.assertRaises(ValueError, self.grant, name)

    def test_tamper(self):
        body = self.grant()
        for field in ("fee", "amount", "account", "policy"):
            changed = deepcopy(body)
            changed["payload"][field] = 0
            self.assertRaises(ValueError, checked_message, self.c, PIN, self.r, changed, {})
        self.c._authorize.assert_not_called()
        self.c._authorize.side_effect = ValueError("invalid proof")
        self.assertRaises(ValueError, checked_message, self.c, PIN, self.r, body, {})

    def test_profile(self):
        self.c.chain_id = "b"*64
        self.assertRaises(ValueError, self.grant)
        self.c.chain_id = PIN
        self.c.genesis["native_fees"]["registration"] = 0
        self.assertRaises(ValueError, self.grant)
        self.c.genesis["native_fees"] = FEES.copy()
        self.r[1][1]["keys"]["ml-dsa-65"] = "ma"
        self.assertRaises(ValueError, self.grant)
