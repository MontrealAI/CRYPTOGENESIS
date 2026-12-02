from copy import deepcopy
from hashlib import sha256
import unittest

from cryptogenesis import commission_archive, contribution_pool, frontier_institution as institution
from cryptogenesis import ledger, monetary_constitution as policy, sdk
from cryptogenesis.codec import digest
from qualification import institution_fixture as fixture
from qualification.checkpoint_sync import _validate_state
from qualification.unified_rules import StandardNativeLedger


class MonetaryInstitutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto, cls.validators, cls.keys, cls.genesis = fixture.material()

    def setUp(self):
        self.chain = StandardNativeLedger(self.genesis, self.crypto)
        self.index = commission_archive.Index()

    def include(self, packet):
        return fixture.certify(self.chain, self.keys, self.validators, self.index, packet)

    def request(self, name, amount, sponsored=False):
        terms = {"job": name, "work_id": sha256(name.encode()).hexdigest(), "criteria": "a" * 64,
                 "payee": "worker-0", "beneficiary": "worker-1", "amount": amount,
                 "category": "verification", "deadline": self.chain.height + 18}
        if sponsored:
            terms["funding"] = "sponsored"
        body = institution.prepare(self.chain, self.index, "grant", "b" * 64, [terms])
        return fixture.govern(self.chain, self.keys, institution.ISSUE, body, "program-cash" if sponsored else None)

    def fund(self, amount):
        return fixture.signed(self.chain, self.keys, contribution_pool.FUND, "worker-2",
                              {"amount": amount, "source": "voluntary"})

    def test_exact_supply_quorum_and_two_funding_tranches(self):
        supply = sdk.native_supply(self.chain)["total"]
        self.include(self.fund(10))
        self.include(self.request("scope-original", 37))
        before = self.chain.state
        with self.assertRaisesRegex(ValueError, "unencumbered source funds"):
            self.chain.prepare_block([self.request("too-large", 11, True)])
        sponsored = self.request("scope-second", 10, True)
        with self.assertRaises(ValueError):
            self.chain.prepare_block([{**sponsored, "proof": {}}])
        self.assertEqual(before, self.chain.state)
        self.include(sponsored)
        with self.assertRaisesRegex(ValueError, "annual"):
            self.chain.prepare_block([self.request("excess", 1)])
        award = fixture.award(self.chain, self.keys, self.index, "scope-original", "c" * 64, "d" * 64)
        with self.assertRaises(ValueError):
            self.chain.prepare_block([{**award, "proof": {**award["proof"], "beneficiary": {}}}])
        self.include(award)
        consent = institution.cancel(self.chain, "scope-second", "e" * 64)
        self.include(fixture.govern(self.chain, self.keys, institution.CANCEL, consent, "worker-0"))
        view = sdk.monetary_inspection(self.chain)
        self.assertEqual((view["reserve_paid"], view["reserve_committed"], view["calendar"]["annual_available"]),
                         ("37", "0", "10"))
        self.assertEqual(view["sponsored_pool"]["liquid"], "10")
        self.assertEqual(supply, sdk.native_supply(self.chain)["total"])
        _validate_state(self.chain, self.chain.state, self.chain.height)
        with self.assertRaisesRegex(ValueError, "already been used"):
            self.request("scope-second", 1, True)

    def test_calendar_and_immutability_are_set_by_public_genesis(self):
        genesis = deepcopy(self.genesis)
        config = genesis[policy.FIELD]
        config["annual_limit"] = 29
        config["vesting"]["test-vesting"] = {"cliff_months": 2, "term_months": 5}
        self.chain = StandardNativeLedger(genesis, self.crypto)
        self.assertEqual(sdk.monetary_inspection(self.chain)["calendar"]["annual_available"], "29")
        before = fixture.signed(self.chain, self.keys, "transfer", "test-vesting", {"to": "worker-1", "amount": 1})
        with self.assertRaisesRegex(ValueError, "unvested"):
            self.chain.prepare_block([before])
        roster = config["time_attestors"]
        march = 59 * 86400
        body = self.chain.transaction(policy.CLOCK, roster[0], {"utc": march})
        signatures = {name: policy.sign_observed_time(self.chain, name, self.keys[name], body) for name in roster[:3]}
        primary = signatures.pop(roster[0])
        with self.assertRaises(ValueError):
            self.chain.prepare_block([ledger.envelope(body, primary, proof={})])
        self.include(ledger.envelope(body, primary, proof=signatures))
        self.assertEqual(sdk.monetary_inspection(self.chain)["vesting"]["test-vesting"], {"vested": "33", "locked": "50"})
        self.include(before)
        _validate_state(self.chain, self.chain.state, self.chain.height)

    def test_program_budgets_require_custodian_and_governor(self):
        kind = "budget_disbursement"
        allocation = {"budget": "field-study", "recipient": "worker-2", "amount": 3, "purpose": digest("fixture", "sampling")}
        packet = fixture.govern(self.chain, self.keys, kind, allocation, "field-budget")
        for invalid in ({**packet, "proof": {}}, {**packet, "approvals": {}},
                        fixture.signed(self.chain, self.keys, "transfer", "field-budget", {"to":"worker-2","amount":3})):
            with self.assertRaises(ValueError):
                self.chain.prepare_block([invalid])
        self.include(packet)
        self.assertEqual(self.chain.state["accounts"]["field-budget"]["balance"], 60)
        bad = deepcopy(self.genesis)
        bad[policy.FIELD]["vesting"]["field-budget"] = {"cliff_months":0,"term_months":1}
        with self.assertRaises(ValueError):
            StandardNativeLedger(bad, self.crypto)

    def test_extensions_refuse_financial_genesis(self):
        independent = deepcopy(self.genesis)
        independent["financial_authority"] = digest("example-authority", "simulation")
        with self.assertRaisesRegex(ValueError, "require a valueless genesis"):
            StandardNativeLedger(independent, self.crypto)

    def test_detached_appeal_uses_frozen_terms_and_disjoint_control(self):
        from cryptogenesis import technical_review as review
        genesis = deepcopy(self.genesis)
        panel = [f"reviewer-{i}" for i in range(4)]
        genesis["omega_reserve"]["reviewers"] = panel
        self.chain = StandardNativeLedger(genesis, self.crypto)
        self.include(self.request("sampling", 1))
        row = self.index.orders["sampling"]
        reproduced = {"work_id": row["work_id"], "criteria_sha256": row["criteria"],
                      "outcome_sha256": "c" * 64, "evidence_sha256": "d" * 64}
        first = review.statement(self.chain, "sampling", {**reproduced, "outcome_sha256": "f"*64}, reproduced)
        def vote(decision, name, interests, previous=None):
            return review.endorse(self.chain, decision, reproduced, name, self.keys[name], interests, previous)
        with self.assertRaisesRegex(ValueError, "interest"):
            vote(first, panel[0], ["worker-0"])
        original = {"statement":first, "previous":None, "endorsements":{name:vote(first,name,[]) for name in panel[:2]}}
        self.assertEqual(review.verify(self.chain, original, reproduced), "rejected")
        appeal = review.statement(self.chain, "sampling", reproduced, reproduced, original)
        with self.assertRaises(ValueError):
            vote(appeal, panel[0], [], original)
        final = {"statement":appeal, "previous":original, "endorsements":{name:vote(appeal,name,[],original) for name in panel[2:]}}
        self.assertEqual(review.verify(self.chain, final, reproduced), "accepted")
        self.assertEqual(self.chain.state["omega_reserve"]["paid"], 0)
