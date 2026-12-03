import importlib.util
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from copy import deepcopy
from importlib.resources import files

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_app import WalletApplication
from cryptogenesis.wallet_sdk import Vault
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, frontier_capture as capture, job_workspace, native, native_jobs, native_sdk, omega_campaign, proof_bundle


SOURCE = "75fac79ccd18bba49451e3dff907519eced84f32"


def pin(name):
    return digest("frontier-capture-fixture", name)


def policies():
    policy = {"schema": capture.POLICY, "classes": ["A", "B"],
              **{name: pin(name) for name in ("criterion", "baseline", "method", "trust", "disputes")},
              "limits": {"evidence_bytes": 50000, "verification_cpu_ms": 1000}}
    rights = {"schema": capture.RIGHTS, "mode": "controlled", "asset": None,
              **{name: pin(name) for name in ("attribution", "licence", "operations", "ownership", "revenue")}}
    return policy, rights


def agreement(chain_id, reward="FC-I"):
    opportunity = capture.opportunity_id("pfc-tests", "fixture", pin("origin"))
    policy, rights = policies()
    return {"schema": capture.AGREEMENT, "route": capture.ROUTE, "chain_id": chain_id, "source": SOURCE,
            "opportunity": opportunity, "revision": capture.revision_id(opportunity, None, pin("v1")),
            "reward_class": reward, "milestone": "milestone-a", "sponsor": "sponsor-0", "worker": "worker-0",
            "reviewer": "reviewer-0", "arbiter": "arbiter", "amount": 25, "expires": 30,
            "policy": capture.policy_id(policy), "rights": capture.rights_id(rights), "dependencies": [pin("dependency")]}


def claim(terms):
    fields = ("artifact", "inputs", "outputs", "measurements", "costs", "adverse", "attribution", "availability")
    return {"schema": capture.EVIDENCE, "agreement": capture.agreement_id(terms), "retention": None,
            **{name: pin(name) for name in fields}}


def verdict(terms, evidence, salt, reviewer, approve=True):
    return {"schema": capture.VERDICT, "agreement": capture.agreement_id(terms),
            "evidence": capture.evidence_id(terms, evidence, salt), "policy": terms["policy"],
            "reviewer": reviewer, "approve": approve, "review": pin("review:" + reviewer)}


class CaptureCommitments(unittest.TestCase):
    def test_packaged_schema_distinguishes_settlement_and_refund_receipts(self):
        schema = json.loads(files("qualification").joinpath("frontier_capture_certificate.schema.json").read_bytes())
        self.assertEqual(schema["properties"]["schema"]["const"], capture.CERTIFICATE)
        variants = schema["$defs"]
        refund = variants["refund_certificate"]
        self.assertEqual(refund["properties"]["schema"]["const"], capture.REFUND_CERTIFICATE)
        self.assertEqual(refund["$anchor"], "refund")
        self.assertEqual(variants["outcome_certificate"]["$anchor"], "outcome")
        self.assertEqual({item["$ref"] for item in variants["outcome_certificate"]["oneOf"]}, {"#", "#refund"})

    def test_entitlement_slot_stable_across_revised_terms_and_distinct_for_reward_classes(self):
        a = agreement(pin("chain"))
        amended = {**a, "amount": 27, "worker": "worker-1", "policy": pin("new-policy"),
                   "revision": capture.revision_id(a["opportunity"], a["revision"], pin("v2"))}
        self.assertEqual(capture.job_id(a), capture.job_id(amended))
        self.assertNotEqual(capture.agreement_id(a), capture.agreement_id(amended))
        self.assertEqual(len({capture.job_id({**a, "reward_class": reward}) for reward in capture.REWARDS}), 4)
        self.assertNotEqual(capture.job_id(a), capture.job_id({**a, "sponsor": "sponsor-1"}))

    def test_opening_binds_exact_document_and_requires_successor_retention(self):
        terms = agreement(pin("chain"), "FC-S")
        evidence = claim(terms)
        salt = capture.new_salt()
        with self.assertRaisesRegex(ledger.LedgerError, "commitment"):
            capture.evidence_id(terms, evidence, salt)
        evidence["retention"] = pin("retained capability")
        commitment = capture.evidence_id(terms, evidence, salt)
        self.assertNotEqual(commitment, capture.evidence_id(terms, evidence, capture.new_salt()))
        self.assertNotEqual(commitment, capture.evidence_id(terms, {**evidence, "costs": pin("modified-costs")}, salt))
        with self.assertRaisesRegex(ledger.LedgerError, "salt"):
            capture.evidence_id(terms, evidence, "0" * 64)
        with self.assertRaisesRegex(ledger.LedgerError, "distinct native accounts"):
            capture.agreement_id({**terms, "reviewer": "worker-0"})


@unittest.skipUnless(importlib.util.find_spec("wasmtime"), "native Compute dependencies required")
class CaptureNativeSettlement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto, cls.seats, cls.keys, cls.genesis = batch_campaign.material()
        cls.genesis["native_compute"] = {"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1}
        cls.fixture = SealingFixture(StandardNativeLedger(cls.genesis, cls.crypto), cls.seats, cls.keys)
        cls.terms = agreement(cls.fixture.ledger.chain_id)
        cls.evidence = claim(cls.terms)
        cls.salt = capture.new_salt()
        cls.denial = verdict(cls.terms, cls.evidence, cls.salt, cls.terms["reviewer"], False)
        cls.approval = verdict(cls.terms, cls.evidence, cls.salt, cls.terms["arbiter"])
        cls.challenge = pin("calibration-and-retest")
        cls.transactions = {}
        cls.initial = sdk.native_supply(cls.fixture.ledger)["total"]
        for phase, details in (
            ("commission", {}), ("submit", {"evidence": cls.evidence, "salt": cls.salt}),
            ("earlier_review", {"evidence": cls.evidence, "salt": cls.salt, "verdict": cls.denial}),
            ("dispute", {"challenge": cls.challenge}),
            ("review", {"evidence": cls.evidence, "salt": cls.salt, "verdict": cls.approval}),
            ("accept", {"evidence": cls.evidence, "salt": cls.salt, "verdict": cls.approval}),
            ("settle", {"actor": cls.terms["worker"]}),
        ):
            suggested = capture.prepare(cls.fixture.ledger, cls.terms,
                                        "review" if phase == "earlier_review" else phase, **details)
            cls.transactions[phase] = cls.include(cls.fixture, suggested)
            if sdk.native_supply(cls.fixture.ledger)["total"] != cls.initial:
                raise AssertionError("native supply changed during the funded lifecycle")
        cls.head = state_head(cls.fixture.ledger)
        cls.history = NativeHistory(cls.genesis, cls.head["chain_id"], lambda height: cls.fixture.seals[height - 1],
                                    retain_blocks=False, backend=cls.crypto)
        cls.history.advance(cls.head["height"], cls.head["block_id"])
        cls.certificate = capture.certificate(cls.history, cls.terms, cls.evidence, cls.salt, cls.approval,
                                              cls.transactions, challenge=cls.challenge)

    @classmethod
    def include(cls, fixture, proposed):
        actor = proposed["actor"]
        body = fixture.ledger.transaction("compute", actor, proposed["payload"], valid_for=1)
        packet = ledger.envelope(body, wallet.sign_message(cls.crypto, cls.keys[actor], ledger.tx_message(body)))
        fixture.include(packet)
        return {"height": fixture.ledger.height, "transaction": transaction_id(packet)}

    def test_signed_dispute_acceptance_and_settlement_replay_to_independent_root(self):
        policy, rights = policies()
        result = capture.verify(self.history, self.head, SOURCE, self.certificate, policy=policy, rights=rights)
        self.assertEqual(result["beneficiary"], "worker-0")
        self.assertEqual(result["reviewer"], "arbiter")
        self.assertEqual(result["accounting"], {"principal": 25, "available": 0, "reserved": 0, "paid": 25,
                                               "authorized_costs": 0, "refunded": 0, "native_fees": "21",
                                               "native_fees_by_payer": {"arbiter": "3", "reviewer-0": "3",
                                                                        "sponsor-0": "9", "worker-0": "6"}})
        self.assertEqual(self.history.ledger._state["accounts"]["worker-0"]["balance"], 20000 + 25 - 6)
        self.assertEqual(self.history.ledger._state["accounts"]["sponsor-0"]["balance"], 20000 - 25 - 9)

    def sponsor_bound_network(self):
        genesis = omega_campaign.policies(deepcopy(self.genesis))
        genesis["native_compute"][native_jobs.BOUND_FIELD] = native_jobs.BOUND_PROFILE
        return SealingFixture(StandardNativeLedger(genesis, self.crypto), self.seats, self.keys)

    def test_bound_job_is_inspectable_from_wallet_and_cli(self):
        net = self.sponsor_bound_network()
        terms = {**agreement(net.ledger.chain_id), "route": capture.BOUND_ROUTE}
        self.include(net, capture.prepare(net.ledger, terms, "commission"))
        key = capture.job_id(terms)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = WalletApplication(SimpleNamespace(ledger=lambda: net.ledger), Vault(root / "vault"))
            document = json.loads(app.inspect_compute({"section": "jobs", "key": key})["document"])
            self.assertEqual(document["state_root"], net.ledger.state_commitment())
            self.assertEqual(document["record"]["sponsor"], terms["sponsor"])
            self.assertEqual(document["record"]["escrow"], terms["amount"])

            wallet.write_json(root / "genesis.json", net.ledger.genesis)
            wallet.write_json(root / "seals" / "00000001.json", net.seals[0])
            cli = run([sys.executable, "-m", "sovereign_compute.native_cli", "inspect",
                       str(root / "genesis.json"), str(root / "seals"), "--chain", net.ledger.chain_id,
                       "--tip", net.ledger.tip, "--height", "1", "--section", "jobs", "--key", key],
                      capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(cli.stdout), document)
            for section, bad_key in (("jobs", key[:-1]), ("contracts", key)):
                with self.subTest(section=section), self.assertRaises(ledger.LedgerError):
                    app.inspect_compute({"section": section, "key": bad_key})

    def test_sponsor_bound_escrow_licenses_and_recovery(self):
        net = self.sponsor_bound_network()
        legacy = agreement(net.ledger.chain_id)
        terms = {**legacy, "route": capture.BOUND_ROUTE}
        separately_funded = {**terms, "sponsor": "sponsor-1"}
        self.assertEqual(capture.entitlement_id(terms), capture.entitlement_id(legacy))
        self.assertEqual(capture.job_id(terms), native_jobs.bound_id(terms["sponsor"], capture.job_id(legacy)))
        self.assertNotEqual(capture.job_id(terms), capture.job_id(separately_funded))
        salt = capture.new_salt()
        evidence = claim(terms)
        authorized = verdict(terms, evidence, salt, terms["reviewer"])
        details = {"evidence": evidence, "salt": salt}
        refs = {"commission": self.include(net, capture.prepare(net.ledger, terms, "commission"))}
        other = {"commission": self.include(net, capture.prepare(net.ledger, separately_funded, "commission"))}
        for phase, fields in (("submit", details), ("review", {**details, "verdict": authorized}),
                              ("accept", {**details, "verdict": authorized}), ("settle", {})):
            refs[phase] = self.include(net, capture.prepare(net.ledger, terms, phase, **fields))
        other["resolution"] = self.include(net, capture.prepare(net.ledger, separately_funded, "cancel"))
        head = state_head(net.ledger)
        replay = NativeHistory(net.ledger.genesis, head["chain_id"], lambda height: net.seals[height-1],
                               retain_blocks=False, backend=self.crypto)
        replay.advance(head["height"], head["block_id"])
        self.assertEqual(state_head(replay.ledger), head)
        self.assertEqual(sdk.native_supply(replay.ledger)["total"], self.initial)
        native.validate_snapshot(replay.ledger, replay.ledger.state, head["height"])
        proof = job_workspace.proof(replay.ledger, terms["sponsor"], capture.job_id(terms), head["state_root"])
        self.assertEqual(proof["proof"]["key"], capture.job_id(terms))
        records = [["jobs", capture.job_id(terms)], ["jobs", capture.job_id(separately_funded)]]
        bundle = proof_bundle.create(replay.ledger, records)
        self.assertEqual(len(proof_bundle.verify(bundle, head["state_root"], records)), 2)
        paid = capture.certificate(replay, terms, evidence, salt, authorized, refs)
        refund = capture.refund_certificate(replay, head, SOURCE, separately_funded, other)
        self.assertEqual(capture.verify(replay, head, SOURCE, paid)["accounting"]["paid"], 25)
        self.assertEqual(capture.verify(replay, head, SOURCE, refund)["accounting"]["refunded"], 25)
        for repeated in (terms, legacy):
            with self.assertRaises(ledger.LedgerError):
                capture.prepare(replay.ledger, repeated, "commission")
        self.assertEqual(state_head(replay.ledger), head)

    def test_protected_route_requires_enrollment_and_respects_earlier_sponsor_payment(self):
        historic = {**self.terms, "route": capture.BOUND_ROUTE}
        with self.assertRaises(ledger.LedgerError):
            capture.prepare(self.fixture.ledger, historic, "commission")
        net = self.sponsor_bound_network()
        legacy = agreement(net.ledger.chain_id)
        self.include(net, capture.prepare(net.ledger, legacy, "commission"))
        self.include(net, capture.prepare(net.ledger, legacy, "cancel"))
        with self.assertRaisesRegex(ledger.LedgerError, "already funded the legacy entitlement"):
            capture.prepare(net.ledger, {**legacy, "route": capture.BOUND_ROUTE}, "commission")
        proposed = {**legacy, "sponsor": "sponsor-1", "route": capture.BOUND_ROUTE}
        request = capture.prepare(net.ledger, proposed, "commission")["payload"]["input"]
        with self.assertRaisesRegex(ledger.LedgerError, "named sponsor"):
            capture.Workbench._prepare(net.ledger, "sponsor-0", "job_commission", request)
        self.include(net, capture.prepare(net.ledger, proposed, "commission"))
        self.assertEqual(net.ledger.state["compute"]["jobs"][capture.job_id(proposed)]["sponsor"], "sponsor-1")

    def test_substituted_head_source_opening_policy_proof_and_native_action_fail(self):
        controls = [
            ({**self.head, "state_root": pin("wrong-root")}, SOURCE, self.certificate, {}),
            (self.head, "0" * 40, self.certificate, {}),
            (self.head, SOURCE, {**self.certificate, "salt": capture.new_salt()}, {}),
            (self.head, SOURCE, self.certificate, {"policy": {**policies()[0], "criterion": pin("wrong-policy")}}),
            (self.head, SOURCE, {**self.certificate, "proof": {**self.certificate["proof"], "key": "wrong"}}, {}),
            (self.head, SOURCE, {**self.certificate, "transactions": {**self.transactions,
                                                                       "settle": self.transactions["accept"]}}, {}),
        ]
        for head, source, packet, documents in controls:
            with self.subTest(source=source, head=head == self.head, changed=packet != self.certificate, documents=bool(documents)):
                with self.assertRaises(ledger.LedgerError):
                    capture.verify(self.history, head, source, packet, **documents)

    def test_duplicate_or_incompetent_native_attempts_fail_without_state_change(self):
        current = self.fixture.ledger
        for phase, parameters in (("commission", {}), ("settle", {}), ("settle", {"actor": "sponsor-1"}),
                                  ("refund", {}), ("cancel", {})):
            with self.subTest(phase=phase, parameters=parameters), self.assertRaises(ledger.LedgerError):
                capture.prepare(current, self.terms, phase, **parameters)
        self.assertEqual(state_head(current), self.head)

    def test_dispute_certificate_cannot_hide_prior_negative_review_or_fee(self):
        reduced = dict(self.transactions)
        del reduced["earlier_review"]
        with self.assertRaisesRegex(ledger.LedgerError, "omits the prior signed review and its fee"):
            capture.verify(self.history, self.head, SOURCE, {**self.certificate, "transactions": reduced})

    def test_refund_certificate_authenticates_expiry_and_cancellation_without_disclosure(self):
        fresh = SealingFixture(StandardNativeLedger(deepcopy(self.genesis), self.crypto), self.seats, self.keys)
        expired = {**self.terms, "expires": 4}
        cancelled = {**self.terms, "milestone": "worker-cancellation"}
        opening = claim(expired)
        salt = capture.new_salt()
        denial = verdict(expired, opening, salt, expired["reviewer"], False)

        expired_commission = self.include(fresh, capture.prepare(fresh.ledger, expired, "commission"))
        self.include(fresh, capture.prepare(fresh.ledger, expired, "submit", evidence=opening, salt=salt))
        self.include(fresh, capture.prepare(fresh.ledger, expired, "review", evidence=opening, salt=salt, verdict=denial))
        cancelled_commission = self.include(fresh, capture.prepare(fresh.ledger, cancelled, "commission"))
        cancellation = self.include(fresh, capture.prepare(fresh.ledger, cancelled, "cancel"))
        refund = self.include(fresh, capture.prepare(fresh.ledger, expired, "refund", actor=expired["worker"]))
        self.assertEqual(sdk.native_supply(fresh.ledger)["total"], self.initial)
        head = state_head(fresh.ledger)
        history = NativeHistory(self.genesis, head["chain_id"], lambda height: fresh.seals[height - 1],
                                retain_blocks=False, backend=self.crypto)
        history.advance(head["height"], head["block_id"])

        refs = {"commission": expired_commission, "resolution": refund}
        packet = capture.refund_certificate(history, head, SOURCE, expired, refs)
        policy, rights = policies()
        checked = capture.verify(history, head, SOURCE, packet, policy=policy, rights=rights)
        self.assertNotIn(salt, str(packet))
        self.assertEqual(checked["status"], "refunded")
        self.assertEqual(checked["reason"], "expired")
        self.assertEqual(checked["refund_recipient"], expired["sponsor"])
        self.assertEqual(checked["evidence_commitment"], capture.evidence_id(expired, opening, salt))
        self.assertEqual(checked["verdict_commitment"], capture.verdict_id(expired, checked["evidence_commitment"], denial))
        self.assertEqual(checked["accounting"], {"principal": 25, "available": 0, "reserved": 0, "paid": 0,
                                                "authorized_costs": 0, "refunded": 25,
                                                "commission_fee": {"payer": expired["sponsor"], "units": "3"},
                                                "resolution_fee": {"payer": expired["worker"], "units": "3"}})
        cancel_refs = {"commission": cancelled_commission, "resolution": cancellation}
        cancel = capture.refund_certificate(history, head, SOURCE, cancelled, cancel_refs)
        cancelled_result = capture.verify(history, head, SOURCE, cancel)
        self.assertEqual(cancelled_result["reason"], "worker-cancelled")
        self.assertIsNone(cancelled_result["evidence_commitment"])

        with self.assertRaisesRegex(ledger.LedgerError, "signed native refund"):
            capture.verify(history, head, SOURCE, {**packet, "transactions": {**refs, "resolution": cancellation}})
        with self.assertRaisesRegex(ledger.LedgerError, "independently selected chain or source"):
            capture.verify(history, head, "0" * 40, packet)
        settled_refs = {"commission": self.transactions["commission"], "resolution": self.transactions["settle"]}
        with self.assertRaisesRegex(ledger.LedgerError, "record does not verify a refund"):
            capture.refund_certificate(self.history, self.head, SOURCE, self.terms, settled_refs)

    def test_private_frontier_draft_emits_only_exact_wallet_input_and_certifies_direct_dispute(self):
        fresh = SealingFixture(StandardNativeLedger(deepcopy(self.genesis), self.crypto), self.seats, self.keys)
        requested = {"evidence": self.evidence, "salt": self.salt}
        packet = {"schema": capture.FRONTIER_HANDOFF, "stage": "PRIVATE_DRAFT", "sovereign_status": "UNVERIFIED",
                  "commercial_status": "UNVERIFIED", "agreement": self.terms, **requested,
                  "agreement_id": capture.agreement_id(self.terms), "entitlement_id": capture.entitlement_id(self.terms),
                  "native_job_id": capture.job_id(self.terms),
                  "evidence_commitment": capture.evidence_id(self.terms, self.evidence, self.salt), "local": {}, "flywheel": None}
        references = {"commission": self.include(fresh, capture.prepare(fresh.ledger, self.terms, "commission"))}
        for field, value in (("agreement_id", pin("other agreement")), ("entitlement_id", pin("other entitlement")),
                             ("native_job_id", "a" * 64), ("evidence_commitment", pin("other evidence"))):
            with self.subTest(field=field), self.assertRaisesRegex(ledger.LedgerError, "handoff commitments"):
                capture.prepare_handoff(fresh.ledger, {**packet, field: value})
        draft = capture.prepare_handoff(fresh.ledger, packet)
        self.assertEqual(draft, capture.prepare(fresh.ledger, self.terms, "submit", **requested))
        self.assertNotIn(self.salt, str(draft))
        references["submit"] = self.include(fresh, draft)
        requested["verdict"] = self.approval
        for phase, values in (("dispute", {"challenge": self.challenge}),
                              ("review", requested), ("accept", requested), ("settle", {})):
            references[phase] = self.include(fresh, capture.prepare(fresh.ledger, self.terms, phase, **values))
        pinned = state_head(fresh.ledger)
        history = NativeHistory(self.genesis, pinned["chain_id"], lambda height: fresh.seals[height - 1],
                                retain_blocks=False, backend=self.crypto)
        history.advance(pinned["height"], pinned["block_id"])
        certified = capture.certificate(history, self.terms, self.evidence, self.salt, self.approval, references,
                                        challenge=self.challenge)
        result = capture.verify(history, pinned, SOURCE, certified)
        self.assertEqual(result["accounting"]["native_fees"], "18")
        self.assertEqual(result["claims"]["external_economic_value"], "unverified")

    def test_raw_generic_job_preemption_blocks_native_slot_without_qualifying(self):
        fresh = SealingFixture(StandardNativeLedger(deepcopy(self.genesis), self.crypto), self.seats, self.keys)
        legitimate = capture.prepare(fresh.ledger, self.terms, "commission")
        raw = native_sdk.proposal(fresh.ledger, "sponsor-1", "job_commission", legitimate["payload"]["input"])
        self.include(fresh, raw)
        self.assertEqual(fresh.ledger._state["compute"]["jobs"][capture.job_id(self.terms)]["sponsor"], "sponsor-1")
        with self.assertRaisesRegex(ledger.LedgerError, "new ID"):
            capture.prepare(fresh.ledger, self.terms, "commission")
        with self.assertRaisesRegex(ledger.LedgerError, "frozen Frontier Capture terms"):
            capture.prepare(fresh.ledger, self.terms, "submit", evidence=self.evidence, salt=self.salt)
        pinned = state_head(fresh.ledger)
        history = NativeHistory(self.genesis, pinned["chain_id"], lambda height: fresh.seals[height - 1], backend=self.crypto)
        history.advance(pinned["height"], pinned["block_id"])
        with self.assertRaisesRegex(ledger.LedgerError, "frozen Frontier Capture terms"):
            capture.certificate(history, self.terms, self.evidence, self.salt, self.approval,
                                self.transactions, challenge=self.challenge)
