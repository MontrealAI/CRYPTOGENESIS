from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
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

    def test_return_receipts_survive_pruning_and_rebuild_from_certified_history(self):
        from cryptogenesis import commission_index, monetary_audit
        from qualification.wallet_journey import SealingFixture

        genesis = {**self.genesis, institution.FIELD: institution.RECEIPT_PROFILE}
        self.chain = StandardNativeLedger(genesis, self.crypto)
        network = SealingFixture(self.chain, self.validators, self.keys)
        blocks = {}

        def certify(envelope):
            network.include(envelope)
            self.chain = network.ledger
            self.index.record(envelope, self.chain.height)
            blocks[self.chain.height] = network.seals[-1]["native_block"]
            self.assertEqual(self.index.root, self.chain.state["omega_reserve"]["archive"]["root"])

        supply = sdk.native_supply(self.chain)["total"]
        certify(self.fund(5))
        steps = [{"job": name, "work_id": sha256(name.encode()).hexdigest(), "criteria": "a" * 64,
                  "payee": "worker-0", "beneficiary": "worker-1", "amount": amount, "category": "invention",
                  "deadline": deadline, "funding": "sponsored"}
                 for name, amount, deadline in [("first", 2, 6), ("later", 3, 25)]]
        instrument = institution.prepare(self.chain, self.index, "research", "b"*64, steps)
        certify(fixture.govern(self.chain, self.keys, institution.ISSUE, instrument, "program-cash"))
        certify(self.request("canceled", 1))
        terms = institution.cancel(self.chain, "canceled", "c"*64, index=self.index)
        cancel = fixture.govern(self.chain, self.keys, institution.CANCEL, terms, "worker-0")
        for invalid in ({**cancel, "proof": {}}, {**cancel, "approvals": {}}):
            with self.assertRaises(ValueError):
                self.chain.prepare_block([invalid])
        invalid = fixture.govern(self.chain, self.keys, institution.CANCEL, {**terms, "receipt_path": []}, "worker-0")
        with self.assertRaisesRegex(ValueError, "proof differs"):
            self.chain.prepare_block([invalid])
        certify(cancel)

        def refund(name):
            payload = institution.refund(self.chain, name, index=self.index)
            return fixture.signed(self.chain, self.keys, contribution_pool.REFUND, "worker-2", payload)

        with self.assertRaisesRegex(ValueError, "not eligible"):
            self.chain.prepare_block([refund("first")])
        for name in ("other-work", "new-work", "after-expiry"):
            certify(self.request(name, 1))
        state = self.chain.state
        self.assertIn("first", state["omega_reserve"]["commissions"])
        state["omega_reserve"]["commissions"].pop("first")
        with self.assertRaisesRegex(ValueError, "funded native escrows disagree"):
            _validate_state(self.chain, state, self.chain.height)
        certify(refund("first"))
        # Returning the prerequisite releases its otherwise unexpired successor.
        certify(refund("later"))
        certify(fixture.award(self.chain, self.keys, self.index, "new-work", "d"*64, "e"*64))
        certify(self.request("compact", 1))
        final = self.chain
        _validate_state(final, final.state, final.height)
        self.assertEqual(sdk.native_supply(final)["total"], supply)
        self.assertEqual(final.state[institution.FIELD], {"returned": 3})
        self.assertEqual(final.state["accounts"]["program-cash"]["balance"], 5)
        for name in ("first", "later", "canceled", "new-work"):
            self.assertNotIn(name, final.state["omega_reserve"]["commissions"])
        self.assertNotIn(institution.job_id("later", "sponsored"), final.state["compute"]["jobs"])

        pins = {"height": final.height, "chain_id": final.chain_id, "block_id": final.tip,
                "state_root": final.state_commitment()}
        report = monetary_audit.verify_history(genesis, network.seals, pins=pins, backend=self.crypto)
        closed = report["checkpoints"][-1]
        self.assertEqual(closed["cumulative_principal_returned_by_source"], {"endowment": "1", "sponsored": "5"})
        self.assertEqual(closed["reward_count"], 1)
        with TemporaryDirectory() as directory, commission_index.open_index(Path(directory) / "index.db") as stored:
            root = self.index.root
            stored.extend({**pins, "archive_root": root}, blocks.__getitem__)
            for name in ("first", "later", "canceled", "new-work"):
                proof = stored.prove("receipt", name, root)
                record = commission_index.verify(proof, "receipt", name, root)
                self.assertEqual(record, self.index.receipt(name)["record"])
                if name == "new-work":
                    self.assertIn("reward_height", record)
                else:
                    self.assertIn("return_height", record)
                    self.assertNotIn("reward_height", record)
                    if name == "canceled":
                        self.assertEqual((record["resolution"], record["reason"]), (institution.CANCEL, "c"*64))
                        self.assertEqual(record["return_approvals"], sorted(cancel["approvals"]))
                    else:
                        self.assertEqual((record["resolution"], record["requested_by"]),
                                         (contribution_pool.REFUND, "worker-2"))
                with self.assertRaises(ValueError):
                    commission_index.verify({**proof, "value": {**record, "amount": 0}}, "receipt", name, root)
        with self.assertRaises(ValueError):
            self.request("first", 1, True)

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
