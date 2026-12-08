"""Native constitutional TEST qualification with disposable dual-family keys."""

from copy import deepcopy
from pathlib import Path
import os
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import archive, custody, founder_control as control, governance, ledger, wallet
from cryptogenesis.codec import digest
from cryptogenesis.sov_constitution import ALLOCATION_BPS, OPENING_ATOMS
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture


class FounderControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = StandardCrypto()
        cls.validators = tuple(f"validator-{n}" for n in range(4))
        governors = tuple(f"governor-{n}" for n in range(4))
        cls.roles = dict(zip(dict(ALLOCATION_BPS), ("frontier", "security", "ecosystem", "treasury", "personal"),
                             strict=True))
        cls.authority, cls.proposer = "authority", "proposer"
        payees = dict(zip(cls.validators, ("payee-0", "payee-1", "payee-2", "payee-3"), strict=True))
        accounts = (*cls.roles.values(), cls.authority, cls.proposer, "worker-2", "worker-3", "collector",
                    *payees.values())
        cls.keys = {name: wallet.new_keys(cls.crypto, ledger.PQ_ONLY_ALGORITHMS)
                    for name in (*accounts, *governors, *cls.validators)}
        balances = {cls.roles[role]: OPENING_ATOMS * bps // 10_000 for role, bps in ALLOCATION_BPS}

        def policy(name):
            return ledger.make_policy(cls.keys[name].values())

        cls.genesis = ledger.make_genesis(
            {name: {"balance": balances.get(name, 0), "policy": policy(name)} for name in accounts},
            {name: policy(name) for name in cls.validators}, "SOVEREIGN founder control rehearsal",
            governors={name: policy(name) for name in governors}, native_asset={"symbol": "TEST", "decimals": 9},
            pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
            native_fees={"collector": "collector", "registration": 3, "transfer": 2, "sponsorship": ledger.FEE_SPONSORSHIP},
            validator_economics={"share_bps": 5_000, "payees": payees},
            founder_control={"profile": control.PROFILE, "authority": cls.authority, "proposer": cls.proposer,
                             "allocations": cls.roles,
                             "spending_caps": dict.fromkeys(set(cls.roles) - {"founder"}, 40)})
        cls.keys["founder-renewal"] = wallet.new_keys(cls.crypto, ledger.PQ_ONLY_ALGORITHMS)

    def setUp(self):
        self.initial = StandardNativeLedger(self.genesis, self.crypto)
        self.network = SealingFixture(self.initial, self.validators, self.keys)
        self.obligation = digest("test-obligation", "independently retained service agreement")
        self.evidence = digest("test-evidence", "complete terms presented to the founder")

    @property
    def chain(self):
        return self.network.ledger

    def sign(self, role, message):
        return wallet.sign_message(self.crypto, self.keys[role], message)

    def spend(self, role="treasury", amount=15, obligation=None):
        return {"institution": role, "recipient": "worker-2", "amount": amount,
                "obligation": self.obligation if obligation is None else obligation}

    def account_entry(self, kind, actor, payload, *, signer=None):
        body = self.chain.transaction(kind, actor, payload)
        return ledger.envelope(body, self.sign(signer or actor, ledger.tx_message(body)))

    def governance_entry(self, kind, payload, possessor, signers=3):
        body = self.chain.transaction(kind, "governance", payload)
        return ledger.envelope(body, proof=self.sign(possessor, ledger.proof_message(body)), approvals={
            name: self.sign(name, ledger.tx_message(body)) for name in sorted(self.chain.state["governors"])[:signers]})

    def propose(self, kind, action, *, window=20):
        terms = control.proposal_payload(kind, action, self.evidence, self.chain.height + window)
        entry = self.account_entry(control.PROPOSE, self.proposer, terms)
        self.network.include(entry)
        key = control._decision_key(self.chain.chain_id, kind, action)
        return key, control.inspect(self.chain, key)["id"]

    def decision_entry(self, proposal, decision, *, signer=None):
        key, reviewed = proposal
        return self.account_entry(control.DECIDE, self.authority, {
            "decision_key": key, "proposal_id": reviewed, "decision": decision}, signer=signer)

    def test_exact_native_spending_and_keyless_replay(self):
        for role in ("frontier-reserve", "network-security", "ecosystem", "treasury"):
            with self.subTest(role=role):
                obligation = digest("test-obligation", role)
                payload = self.spend(role, obligation=obligation)
                proposal = self.propose(control.DISBURSE, payload)
                tx = self.governance_entry(control.DISBURSE, payload, self.roles[role])
                with self.assertRaisesRegex(ValueError, "previously certified founder approval"):
                    self.chain.prepare_block([tx])
                decision = self.decision_entry(proposal, "approve")
                request = custody.prepare_request(self.chain, control.DECIDE, self.authority, decision["body"]["payload"])
                self.assertEqual(custody.inspect_request(self.chain, request)["institutional_proposal"]["payload"], payload)
                self.network.include(decision)
                req = governance.prepare_request(self.chain, control.DISBURSE, payload)
                requirements = governance.inspect_request(self.chain, req)
                self.assertEqual(requirements["possession_policy"], self.chain.state["accounts"][self.roles[role]]["policy"])
                with self.assertRaises(ValueError):
                    self.chain.prepare_block([self.governance_entry(control.DISBURSE, payload, self.roles[role], signers=2)])
                with self.assertRaises(ValueError):
                    self.chain.prepare_block([self.governance_entry(control.DISBURSE, payload, "worker-2")])
                self.network.include(self.governance_entry(control.DISBURSE, payload, self.roles[role]))
                self.assertEqual(control.inspect(self.chain, proposal[0])["effective_status"], "executed")
                self.assertEqual(self.chain.state[control.FIELD]["spent"][role], 15)
        restored = StandardNativeLedger(self.genesis)
        for seal in self.network.seals:
            restored = verify_certified(restored, seal)
        self.assertEqual(restored.tip, self.chain.tip)
        self.assertEqual(restored.state_commitment(), self.chain.state_commitment())
        self.assertEqual(sum(row["balance"] for row in restored.state["accounts"].values()), OPENING_ATOMS)
        self.assertEqual(restored.state["accounts"][self.roles["founder"]]["balance"], 52_200_000 * 10**9)
        self.assertEqual(restored.state["accounts"]["worker-2"]["balance"], 60)
        self.assertEqual(control.status(restored)["supply_atoms"], str(OPENING_ATOMS))
        self.assertEqual(control.status(restored)["allocations"]["treasury"]["available_to_authorize_atoms"], "25")

    def test_veto_orders_execution_and_survives_resubmission(self):
        payload = self.spend()
        proposal = self.propose(control.DISBURSE, payload)
        approve = self.decision_entry(proposal, "approve")
        tx = self.governance_entry(control.DISBURSE, payload, self.roles["treasury"])
        with self.assertRaises(ValueError):
            self.chain.prepare_block([approve, tx])
        self.network.include(approve)
        stale = self.governance_entry(control.DISBURSE, payload, self.roles["treasury"])
        veto = self.decision_entry(proposal, "veto")
        with self.assertRaises(ValueError):
            self.chain.prepare_block([veto, stale])
        self.network.include(veto)
        with self.assertRaisesRegex(ValueError, "previously certified founder approval"):
            self.chain.prepare_block([stale])
        with self.assertRaisesRegex(ValueError, "controlling decision"):
            self.propose(control.DISBURSE, self.spend("ecosystem", 16))
        with self.assertRaises(ValueError):
            self.chain.prepare_block([self.decision_entry(proposal, "withdraw_veto", signer=self.proposer)])
        with self.assertRaises(ValueError):
            self.chain.prepare_block([self.decision_entry(proposal, "approve")])
        self.network.include(self.decision_entry(proposal, "withdraw_veto"))
        self.assertEqual(control.inspect(self.chain, proposal[0])["effective_status"], "pending")
        with self.assertRaises(ValueError):
            self.chain.prepare_block([stale])
        self.network.include(self.decision_entry(proposal, "approve"))
        self.network.include(stale)
        with self.assertRaises(ValueError):
            self.chain.prepare_block([self.decision_entry(proposal, "veto")])

    def test_ordinary_fees_and_founder_personal_custody_continue(self):
        owner = self.roles["founder"]
        before = self.chain.state["accounts"][owner]["balance"]
        self.network.include(self.account_entry("transfer", owner, {"to": "worker-2", "amount": 3}))
        self.assertEqual(self.chain.state["accounts"][owner]["balance"], before - 5)
        self.assertEqual(self.chain.state["accounts"]["collector"]["balance"], 1)
        self.assertEqual(sum(self.chain.state["accounts"][name]["balance"]
                             for name in self.chain.state["validator_payees"].values()), 1)
        reserve = self.roles["treasury"]
        with self.assertRaisesRegex(ValueError, "cannot originate"):
            self.chain.prepare_block([self.account_entry("transfer", reserve, {"to": "worker-2", "amount": 1})])
        sponsor = {"account": reserve, "nonce": 0, "policy_version": 1}
        body = self.chain.transaction("transfer", owner, {"to": "worker-2", "amount": 1, "fee_sponsor": sponsor})
        with self.assertRaisesRegex(ValueError, "cannot sponsor fees"):
            self.chain.prepare_block([ledger.envelope(body, self.sign(owner, ledger.tx_message(body)),
                                                      proof=self.sign(reserve, ledger.fee_sponsor_message(body)))])
        with self.assertRaisesRegex(ValueError, "balance movement"):
            self.chain.prepare_block([self.account_entry("transfer", owner, {"to": self.authority, "amount": 1})])

    def test_key_renewal_preserves_veto_and_invalidates_old_approvals(self):
        hold = self.propose(control.DISBURSE, self.spend())
        self.network.include(self.decision_entry(hold, "veto"))
        different = self.spend(obligation=digest("test-obligation", "second"))
        pending = self.propose(control.DISBURSE, different)
        self.network.include(self.decision_entry(pending, "approve"))
        new = ledger.make_policy(self.keys["founder-renewal"].values(), version=2)
        payload = {"policy": new}
        renewal = self.propose(control.RENEW, payload)
        self.network.include(self.decision_entry(renewal, "approve"))
        self.network.include(self.governance_entry(control.RENEW, payload, "founder-renewal"))
        self.assertEqual(self.chain.state["accounts"][self.authority]["policy"], new)
        self.assertEqual(control.inspect(self.chain, hold[0])["effective_status"], "vetoed")
        self.assertEqual(control.inspect(self.chain, pending[0])["effective_status"], "superseded")
        with self.assertRaises(ValueError):
            self.chain.prepare_block([self.decision_entry(hold, "withdraw_veto")])
        with self.assertRaises(ValueError):
            self.chain.prepare_block([self.governance_entry(control.DISBURSE, different, self.roles["treasury"])])
        self.network.include(self.decision_entry(hold, "withdraw_veto", signer="founder-renewal"))

    def test_deferral_and_cumulative_spending_cap(self):
        payload = self.spend(amount=30)
        proposal = self.propose(control.DISBURSE, payload)
        self.network.include(self.decision_entry(proposal, "defer"))
        payment = self.governance_entry(control.DISBURSE, payload, self.roles["treasury"])
        with self.assertRaisesRegex(ValueError, "previously certified founder approval"):
            self.chain.prepare_block([payment])
        self.network.include(self.decision_entry(proposal, "approve"))
        self.network.include(payment)
        with self.assertRaisesRegex(ValueError, "exceeds the available"):
            self.propose(control.DISBURSE, self.spend(amount=11, obligation=digest("test-obligation", "over-cap")))
        with self.assertRaisesRegex(ValueError, "controlling decision"):
            self.propose(control.DISBURSE, self.spend("ecosystem", amount=7))

    def test_expiry_exact_terms_and_wrong_chain(self):
        payload = self.spend()
        proposal = self.propose(control.DISBURSE, payload, window=2)
        self.network.include(self.decision_entry(proposal, "approve"))
        self.assertEqual(control.inspect(self.chain, proposal[0])["effective_status"], "expired")
        with self.assertRaises(ValueError):
            self.chain.prepare_block([self.governance_entry(control.DISBURSE, payload, self.roles["treasury"])])
        next_proposal = self.propose(control.DISBURSE, self.spend(amount=16))
        self.assertNotEqual(next_proposal[1], proposal[1])
        with self.assertRaises(ValueError):
            self.chain.prepare_block([self.decision_entry(proposal, "approve")])
        self.network.include(self.decision_entry(next_proposal, "approve"))
        with self.assertRaises(ValueError):
            self.chain.prepare_block([self.governance_entry(control.DISBURSE, payload, self.roles["treasury"])])
        body = self.decision_entry(next_proposal, "veto")
        other = StandardNativeLedger({**self.genesis, "name": "separate TEST chain"}, self.crypto)
        with self.assertRaisesRegex(ValueError, "another chain"):
            other.prepare_block([body])

    def test_governor_approval_cannot_override_validator_payee_veto(self):
        payload = {"validator": self.validators[0], "payee": "worker-3"}
        proposal = self.propose("set_validator_payee", payload)
        self.network.include(self.decision_entry(proposal, "veto"))
        with self.assertRaisesRegex(ValueError, "previously certified founder approval"):
            self.chain.prepare_block([self.governance_entry("set_validator_payee", payload, "worker-3", signers=4)])
        self.assertNotEqual(self.chain.state["validator_payees"][self.validators[0]], "worker-3")

    @unittest.skipUnless(os.name == "posix", "durable native peer intake uses POSIX files")
    def test_live_veto_and_disbursement_survive_peer_restart_and_replay(self):
        from qualification.live_admission import submit
        from qualification.live_admission_campaign import LiveNetwork

        keys = {name: self.keys[name] for name in self.validators}
        ingress = self.validators[-1]
        with TemporaryDirectory() as root:
            root = Path(root)
            with LiveNetwork(root / "nodes", self.initial, keys, governed=True) as network:
                self.network = network
                network.start(self.validators)

                def include(transaction):
                    receipt = submit(network.root / ingress, transaction, governed=True, standard=True)
                    self.assertTrue(receipt["accepted"], receipt)
                    network.collect(self.chain.height + 1, self.validators)

                action = self.spend()
                terms = control.proposal_payload(control.DISBURSE, action, self.evidence, 20)
                include(self.account_entry(control.PROPOSE, self.proposer, terms))
                key = control._decision_key(self.chain.chain_id, control.DISBURSE, action)
                proposal = (key, control.inspect(self.chain, key)["id"])
                include(self.decision_entry(proposal, "approve"))
                stale = self.governance_entry(control.DISBURSE, action, self.roles["treasury"])
                include(self.decision_entry(proposal, "veto"))
                refusal = submit(network.root / ingress, stale, governed=True, standard=True)
                self.assertFalse(refusal["accepted"])
                self.assertEqual(self.chain.height, 3)
                include(self.account_entry("transfer", self.roles["founder"], {"to": "worker-2", "amount": 3}))
                pid = network.stop(ingress)
                network.start((ingress,))
                recovered = network.status(ingress, 4)
                self.assertNotEqual(recovered["pid"], pid)
                self.assertEqual(recovered["tip"], self.chain.tip)
                self.assertFalse(submit(network.root / ingress, stale, governed=True, standard=True)["accepted"])

                next_action = self.spend(obligation=digest("test-obligation", "separately reviewed work"))
                include(self.account_entry(control.PROPOSE, self.proposer,
                                           control.proposal_payload(control.DISBURSE, next_action, self.evidence, 20)))
                next_key = control._decision_key(self.chain.chain_id, control.DISBURSE, next_action)
                include(self.decision_entry((next_key, control.inspect(self.chain, next_key)["id"]), "approve"))
                include(self.governance_entry(control.DISBURSE, next_action, self.roles["treasury"]))
                public = root / "public.jsonl"
                archive.write_archive(public, self.genesis, [seal["native_block"] for seal in network.seals])
                restored = custody.load_pinned_history(public, self.chain.chain_id, self.chain.tip)
                self.assertEqual(restored.state_commitment(), self.chain.state_commitment())
                self.assertEqual(control.inspect(restored, key)["effective_status"], "vetoed")
                self.assertEqual(control.inspect(restored, next_key)["effective_status"], "executed")
                self.assertEqual(control.status(restored)["supply_atoms"], str(OPENING_ATOMS))

    def test_profile_refuses_real_value_and_unclassified_extensions(self):
        for patch in ({"native_asset": {"symbol": "SOV", "decimals": 9}},
                      {"omega_treasury": {"schema": "sov.valueless-treasury.v1", "account": "collector"}}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                StandardNativeLedger({**self.genesis, **patch}, self.crypto)
        changed = deepcopy(self.genesis)
        changed["accounts"][self.roles["founder"]]["balance"] += 1
        with self.assertRaisesRegex(ValueError, "exact five opening balances"):
            StandardNativeLedger(changed, self.crypto)
