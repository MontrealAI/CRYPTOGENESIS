from copy import deepcopy
import unittest

from cryptogenesis import ledger, omega_reserve as reserve, wallet
from qualification.checkpoint_sync import _validate_state
from qualification.unified_rules import STANDARD_LIVE_KINDS, StandardNativeLedger
from sovereign_compute.batch_campaign import material


class FrontierReserveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto, cls.seats, cls.keys, cls.genesis = material()
        cls.genesis["native_asset"] = {"symbol": "TEST", "decimals": 1}
        cls.genesis["native_fees"]["sponsorship"] = ledger.FEE_SPONSORSHIP
        cls.genesis[reserve.FIELD] = {
            "profile": reserve.PROFILE, "account": "arbiter", "threshold": 2,
            "reviewers": ["reviewer-0", "reviewer-1", "reviewer-2"],
            "ceiling": sum(a["balance"] for a in cls.genesis["accounts"].values()),
            "affiliations": {name: name for name in (*cls.genesis["accounts"], *cls.genesis["governors"])},
        }

    def setUp(self):
        self.chain = StandardNativeLedger(self.genesis, self.crypto)
        self.terms = {"job": "trial", "amount": 11, "beneficiary": "sponsor-0", "payee": "worker-0",
                      "category": "verification", "criteria": "a" * 64, "deadline": 8}

    def sign(self, who, message):
        return wallet.sign_message(self.crypto, self.keys[who], message)

    def commission(self, **terms):
        body = self.chain.transaction(reserve.COMMISSION, "governance", {**self.terms, **terms})
        return ledger.envelope(body, approvals={name: self.sign(name, ledger.tx_message(body))
                                               for name in sorted(self.genesis["governors"])[:3]})

    def claim(self, *, actor="worker-0", reviewers=("reviewer-0", "reviewer-1"), **payload):
        body = self.chain.transaction(reserve.REWARD, actor, {
            "job": "trial", "criteria": self.terms["criteria"], "artifact": "b" * 64, "evidence": "c" * 64, **payload,
        })
        proof = {"beneficiary": self.sign("sponsor-0", reserve.acceptance_message(body, "beneficiary", "sponsor-0")),
                 "reviewers": {name: self.sign(name, reserve.acceptance_message(body, "reviewer", name))
                               for name in reviewers}}
        return ledger.envelope(body, signatures=self.sign(actor, ledger.tx_message(body)), proof=proof)

    def certify(self, *entries):
        block = self.chain.prepare_block(list(entries))
        signatures = {name: self.sign(name, self.chain.finality_message(block)) for name in self.seats[:3]}
        self.chain.commit({"body": block, "certificate": signatures})

    def rejects(self, *entries):
        start = self.chain.state_commitment()
        for entry in entries:
            with self.assertRaises(ValueError):
                self.chain.prepare_block([entry])
            self.assertEqual(start, self.chain.state_commitment())

    def test_valueless_opt_in_and_constitution(self):
        self.assertTrue({reserve.COMMISSION, reserve.REWARD} <= STANDARD_LIVE_KINDS)
        bad_configs = [{"ceiling": 1}, {"threshold": True}, {"threshold": 1}, {"account": "collector"},
                       {"reviewers": ["reviewer-0", "reviewer-0"]},
                       {"affiliations": {**self.genesis[reserve.FIELD]["affiliations"], "reviewer-0": "reviewer-1"}}]
        for changes in bad_configs:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                StandardNativeLedger({**self.genesis, reserve.FIELD: {**self.genesis[reserve.FIELD], **changes}}, self.crypto)
        for field in ("omega_reserve", "omega_treasury"):
            with self.subTest(field=field), self.assertRaises(ledger.LedgerError):
                StandardNativeLedger({**self.genesis, field: []}, self.crypto)
        with self.assertRaises(ValueError):
            StandardNativeLedger({**self.genesis, "native_asset": {"symbol": "", "decimals": 1}}, self.crypto)
        original = deepcopy(self.genesis)
        original.pop(reserve.FIELD)
        self.chain = StandardNativeLedger(original, self.crypto)
        self.rejects(self.commission(), self.claim())

    def test_certified_immutable_terms_and_distinct_acceptance(self):
        self.rejects(self.claim(), self.commission(amount=True), self.commission(payee="sponsor-0"),
                     self.commission(beneficiary="reviewer-1"), self.commission(deadline=1))
        order = self.commission()
        self.rejects({**order, "approvals": {}}, {**order, "proof": {"unexpected": {}}})
        self.certify(order)
        claim = self.claim()
        changed = deepcopy(claim)
        changed["body"]["payload"]["evidence"] = "d" * 64
        changed["signatures"] = self.sign("worker-0", ledger.tx_message(changed["body"]))
        self.rejects(self.commission(), self.claim(criteria="0" * 64), self.claim(actor="worker-1"),
                     self.claim(reviewers=("reviewer-0",)), self.claim(reviewers=("worker-0", "reviewer-1")),
                     {**claim, "proof": {**claim["proof"], "beneficiary": claim["proof"]["reviewers"]["reviewer-0"]}},
                     {**claim, "signatures": {}}, changed)
        self.certify()
        self.rejects(claim)
        self.certify(self.claim())
        self.rejects(self.claim())
        state = self.chain.state
        self.assertEqual(state[reserve.FIELD]["paid"], self.terms["amount"])
        self.assertEqual(state["accounts"]["arbiter"]["balance"], self.genesis["accounts"]["arbiter"]["balance"] - 11)
        self.assertEqual(state["accounts"]["worker-0"]["balance"], self.genesis["accounts"]["worker-0"]["balance"] + 11)
        _validate_state(self.chain, state, self.chain.height)
        state[reserve.FIELD]["commissions"]["trial"]["amount"] += 1
        with self.assertRaises(ValueError):
            _validate_state(self.chain, state, self.chain.height)
        self.certify(self.commission(job="trial-again"))
        self.rejects(self.claim(job="trial-again", evidence="f" * 64), self.claim(job="trial-again", artifact="d" * 64))

    def test_budget_expiry_and_full_depletion(self):
        opening = self.genesis["accounts"]["arbiter"]["balance"]
        self.certify(self.commission(amount=opening, deadline=2))
        self.rejects(self.commission(job="more", amount=1))
        self.certify()
        self.rejects(self.claim())
        self.certify(self.commission(job="replacement", amount=opening))
        self.certify(self.claim(job="replacement"))
        self.assertEqual(self.chain.state["accounts"]["arbiter"]["balance"], 0)
        self.rejects(self.commission(job="overdraw", amount=1))

    def test_ordinary_transfers_deposits_and_sponsorship_are_atomic(self):
        def transfer(actor, values, proof=False):
            body = self.chain.transaction("transfer", actor, values)
            signatures = self.sign("arbiter", ledger.fee_sponsor_message(body)) if proof else {}
            return ledger.envelope(body, self.sign(actor, ledger.tx_message(body)), signatures)

        sponsor = {"account": "arbiter", "nonce": 0, "policy_version": 1}
        self.rejects(transfer("arbiter", {"to": "worker-0", "amount": 2}),
                     transfer("worker-0", {"to": "arbiter", "amount": 2}),
                     transfer("worker-0", {"to": "sponsor-0", "amount": 2, "fee_sponsor": sponsor}, proof=True))
        # Sending the fee amount back to the reserve must not enable fee sponsorship
        # even when balance conservation alone cannot detect the gross debit.
        self.rejects(transfer("worker-0", {"to": "arbiter", "amount": 2, "fee_sponsor": sponsor}, proof=True))

    def test_governor_replacement_carries_independently_cosigned_domain(self):
        new = wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS)
        governors = sorted(self.genesis["governors"])
        def replacement(domain):
            payload = {"incoming": "governor-next", "outgoing": governors[0],
                       "policy": ledger.make_policy(new.values()), "affiliation": domain}
            body = self.chain.transaction("replace_governor", "governance", payload)
            return ledger.envelope(body, approvals={
                name: self.sign(name, ledger.tx_message(body)) for name in governors[:3]},
                proof=wallet.sign_message(self.crypto, new, ledger.proof_message(body)))
        self.rejects(replacement("reviewer-0"), replacement(governors[1]))
        self.certify(replacement(governors[0]))
        order = self.commission()
        order["approvals"].pop(governors[0])
        order["approvals"]["governor-next"] = wallet.sign_message(self.crypto, new, ledger.tx_message(order["body"]))
        self.certify(order)
        self.certify(self.claim())
        _validate_state(self.chain, self.chain.state, self.chain.height)
        tampered = self.chain.state
        tampered[reserve.FIELD]["governor_successors"]["governor-next"] = governors[1]
        with self.assertRaises(ValueError):
            _validate_state(self.chain, tampered, self.chain.height)

    def test_control_domains_at_commission_and_at_payment(self):
        genesis = deepcopy(self.genesis)
        affiliations = genesis[reserve.FIELD]["affiliations"]
        affiliations["worker-0"] = affiliations["governor-0"]
        self.chain = StandardNativeLedger(genesis, self.crypto)
        self.rejects(self.commission())
        affiliations["worker-0"] = affiliations["reviewer-0"]
        self.chain = StandardNativeLedger(genesis, self.crypto)
        self.certify(self.commission())
        self.rejects(self.claim())
        self.certify(self.claim(reviewers=("reviewer-1", "reviewer-2")))
