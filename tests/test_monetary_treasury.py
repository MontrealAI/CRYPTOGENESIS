from copy import deepcopy
import unittest

from cryptogenesis import governance, ledger, monetary_treasury, wallet
from cryptogenesis.codec import digest
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute.batch_campaign import material


class MonetaryTreasuryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto, cls.validators, cls.keys, cls.genesis = material()
        cls.genesis["native_asset"] = {"symbol": "TEST", "decimals": 0}
        cls.genesis["omega_treasury"] = {"schema": monetary_treasury.SCHEMA, "account": "collector"}
        cls.genesis["native_fees"]["sponsorship"] = ledger.FEE_SPONSORSHIP
        cls.genesis["accounts"]["collector"]["balance"] = 24

    def setUp(self):
        self.chain = StandardNativeLedger(self.genesis, self.crypto)
        self.purpose = digest("treasury-purpose", {"work": "valueless inspection"})
        self.payload = {"recipient": "worker-0", "amount": 5, "purpose": self.purpose}

    def sign(self, name, message):
        return wallet.sign_message(self.crypto, self.keys[name], message)

    def spend(self, payload):
        body = self.chain.transaction(monetary_treasury.KIND, "governance", payload)
        return ledger.envelope(body, proof=self.sign("collector", ledger.proof_message(body)), approvals={
            name: self.sign(name, ledger.tx_message(body)) for name in sorted(self.genesis["governors"])[:3]})

    def test_disbursement_and_incoming_fees_on_certified_history(self):
        network = SealingFixture(self.chain, self.validators, self.keys)
        entry = self.spend(self.payload)
        network.include(entry)
        self.assertEqual(network.ledger.state["accounts"]["collector"]["balance"], 19)
        self.assertEqual(network.ledger.state["accounts"]["worker-0"]["balance"],
                         self.genesis["accounts"]["worker-0"]["balance"] + 5)
        with self.assertRaisesRegex(ValueError, "stale governance"):
            network.ledger.prepare_block([entry])
        body = network.ledger.transaction("transfer", "worker-0", {"amount": 2, "to": "collector"})
        network.include(ledger.envelope(body, self.sign("worker-0", ledger.tx_message(body))))
        self.assertEqual(network.ledger.state["accounts"]["collector"]["balance"], 23)

    def test_individual_custody_and_governor_approvals(self):
        entry = self.spend(self.payload)
        for bad in (dict(proof={}), dict(approvals={}), dict(approvals=dict(list(entry["approvals"].items())[:2])),
                    dict(proof=self.sign("worker-0", ledger.proof_message(entry["body"])))):
            with self.subTest(bad=bad.keys()), self.assertRaises(ValueError):
                self.chain.prepare_block([{**entry, **bad}])
        request = governance.prepare_request(self.chain, monetary_treasury.KIND, self.payload)
        requirements = governance.inspect_request(self.chain, request)
        algo = ledger.PQ_ONLY_ALGORITHMS[0]
        with self.assertRaises(ValueError):
            governance._eligible_key(self.chain, request["transaction"], requirements, "worker-0", algo, "proof")
        self.assertEqual(governance._eligible_key(self.chain, request["transaction"], requirements,
                                                 "collector", algo, "proof"),
                         self.genesis["accounts"]["collector"]["policy"]["keys"][algo])

    def test_budget_receipt_and_unenrolled_archives(self):
        for changes in ({"amount": 25}, {"amount": True}, {"purpose": ""}, {"recipient": "collector"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.chain.prepare_block([self.spend({**self.payload, **changes})])
        original = deepcopy(self.genesis)
        original.pop("omega_treasury")
        prior = StandardNativeLedger(original, self.crypto)
        body = prior.transaction(monetary_treasury.KIND, "governance", self.payload)
        with self.assertRaisesRegex(ValueError, "did not authorize"):
            prior.governance_requirements(body)
        renamed = dict(self.genesis, native_asset={"symbol": "EXAMPLE", "decimals": 2})
        self.assertEqual(StandardNativeLedger(renamed, self.crypto).genesis["native_asset"], renamed["native_asset"])

    def test_ordinary_expenditure_and_fee_sponsorship_are_protected(self):
        body = self.chain.transaction("transfer", "collector", {"amount": 1, "to": "worker-0"})
        with self.assertRaisesRegex(ValueError, "governed disbursement"):
            self.chain.prepare_block([ledger.envelope(body, self.sign("collector", ledger.tx_message(body)))])
        sponsor = {"account": "collector", "nonce": 0, "policy_version": 1}
        body = self.chain.transaction("transfer", "sponsor-0", {"amount": 1, "to": "worker-0", "fee_sponsor": sponsor})
        entry = ledger.envelope(body, self.sign("sponsor-0", ledger.tx_message(body)),
                                proof=self.sign("collector", ledger.fee_sponsor_message(body)))
        with self.assertRaisesRegex(ValueError, "fee sponsor"):
            self.chain.prepare_block([entry])
        self.assertEqual(self.chain.height, 0)
        self.assertEqual(self.chain.state["accounts"]["collector"]["balance"], 24)
