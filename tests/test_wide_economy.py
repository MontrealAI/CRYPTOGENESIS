"""Exercise the economic fabric through native owner signatures and finality."""

from copy import deepcopy
from importlib.util import find_spec
import os
from pathlib import Path
from types import SimpleNamespace
import sys
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import economic_amount as quantity, history, ledger, state_pages, submission, wallet, wallet_sdk
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.wallet_app import WalletApplication
from qualification import checkpoint_sync, compute_commissioning
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native_sdk, omega_assets, omega_protocol, proof_bundle, wide_economy as fabric
from tests import test_completion_profile


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "strict native Compute requires Linux")
class WideEconomicFabricTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = test_completion_profile.SovereignCompletionTests
        fixture.setUpClass()
        cls.crypto, cls.keys, cls.validators = fixture.crypto, fixture.keys, fixture.validators
        cls.genesis = deepcopy(fixture.genesis)
        cls.genesis["native_compute"].update(
            omega_assets=omega_protocol.PROFILE,
            wide_economy={"profile": fabric.PROFILE, "domains": {"upstream": "reviewer", "downstream": "arbiter"},
                          "issuers": ["member"], "records": 64},
        )

    def setUp(self):
        initial = StandardNativeLedger(self.genesis, self.crypto)
        self.fixture = SealingFixture(initial, self.validators, self.keys)
        self.terms = digest("economic-term-fixture", "exact test rights and liabilities")
        self.proof_of_work = digest("economic-delivery-fixture", "independently checked output")

    @property
    def chain(self):
        return self.fixture.ledger

    def packet(self, actor, operation, **fields):
        body = self.chain.transaction("compute", actor, {"action": fabric.ACTION,
                                      "input": {"operation": operation, **fields}}, valid_for=1)
        return self.sign(body)

    def sign(self, body):
        return ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[body["actor"]],
                                                          ledger.tx_message(body)))

    def send(self, actor, operation, **fields):
        return self.commit(self.packet(actor, operation, **fields))

    def commit(self, packet):
        self.fixture.include(packet)
        return self.chain._state["compute"]["receipts"][submission.transaction_id(packet)]

    def refuse(self, actor, operation, pattern, **fields):
        pin = (self.chain.height, self.chain.tip, self.chain.state_commitment())
        with self.assertRaisesRegex(ValueError, pattern):
            self.send(actor, operation, **fields)
        self.assertEqual((self.chain.height, self.chain.tip, self.chain.state_commitment()), pin)

    def issue(self, atoms, name="service-unit"):
        identity = fabric.asset_identity(self.chain.chain_id, "member", name, 18, self.terms)
        self.send("member", "issue", name=name, supply=self.amount(identity, atoms), terms=self.terms)
        return identity

    @staticmethod
    def amount(asset, atoms):
        return quantity.Amount(asset, 18, atoms).record()

    def allocate(self, asset, atoms, *, parent=None, domain="upstream", recipient="worker", deadline=40, licence=None):
        fields = {"amount": self.amount(asset, atoms), "domain": domain, "recipient": recipient,
                  "deadline": deadline, "terms": self.terms}
        if parent is not None:
            event = self.send("member", "delegate", **fields, parent=parent)
        else:
            event = self.send("member", "fund", **fields, licence=licence)
        return event[fabric.FIELD]["instrument"]

    def write_archive(self, folder):
        wallet.write_json(folder / "genesis.json", self.genesis)
        for number, seal in enumerate(self.fixture.seals, 1):
            wallet.write_json(folder / "seals" / f"{number:08d}.json", seal)
        return {"chain_id": self.chain.chain_id, "height": self.chain.height,
                "tip": self.chain.tip, "root": self.chain.state_commitment()}

    def retain_archive(self, workload):
        if output := os.getenv("SOVEREIGN_WIDE_ECONOMY_EVIDENCE"):
            folder = Path(output) / workload
            folder.mkdir(parents=True)
            wallet.write_json(folder / "pins.json", self.write_archive(folder))
            wallet.write_json(folder / "accounting.json", fabric.reconcile(self.chain))

    def test_signed_hierarchy_refund_wallet_exactness_and_independent_replay(self):
        native_supply = sum(row["balance"] for row in self.chain.state["accounts"].values())
        supply, payout = 128 * 10**36, 15 * 10**33
        asset = self.issue(supply)
        root = self.allocate(asset, payout + 2)
        child = self.allocate(asset, payout, parent=root, domain="downstream", deadline=20)
        refund = self.allocate(asset, 1, parent=root, domain="downstream", deadline=6)
        self.refuse("member", "delegate", "prefunded parent", parent=root, amount=self.amount(asset, 2),
                    domain="downstream", recipient="worker", deadline=19, terms=self.terms)
        self.refuse("member", "refund", "after expiry", instrument=refund, amount=self.amount(asset, 1))
        self.refuse("worker", "deliver", "child-free", instrument=root, evidence=self.proof_of_work)
        self.send("worker", "deliver", instrument=child, evidence=self.proof_of_work)
        settlement = {"instrument": child, "evidence": self.proof_of_work, "amount": self.amount(asset, payout),
                      "licence": False}
        self.refuse("reviewer", "settle", "enrolled reviewer", **settlement)
        self.refuse("arbiter", "settle", "certified evidence", **{**settlement, "evidence": self.terms})
        self.refuse("arbiter", "settle", "residual liability", **{**settlement, "amount": self.amount(asset, payout - 1)})
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            app = WalletApplication(SimpleNamespace(ledger=lambda: self.chain), wallet_sdk.Vault(folder / "vault"))
            proposal = native_sdk.proposal(self.chain, "arbiter", fabric.ACTION, {"operation": "settle", **settlement})
            preview = app.prepare_compute({"account": "arbiter", "proposal": canonical(proposal).decode()})
            details = loads(preview["review"]["compute"])
            self.assertEqual(details["certified_instrument"]["available"]["atoms"], str(payout))
            self.assertEqual(details["certified_instrument"]["reviewer"], "arbiter")
            self.assertEqual(preview["review"]["fee"], "2")
            request = loads(preview["request"])
            self.assertEqual(preview["review"]["compute"], app.inspect({"request": preview["request"]})["compute"])
            self.commit(self.sign(request["transaction"]))
            self.refuse("arbiter", "settle", "already closed", **settlement)
            self.send("worker", "transfer", amount=self.amount(asset, 1), recipient="member")
            self.send("member", "refund", instrument=refund, amount=self.amount(asset, 1))
            escrow = fabric.reconcile(self.chain)[asset]
            self.assertEqual(escrow["liability_atoms"], "2")
            verified_asset = loads(app.inspect_compute({"section": fabric.FIELD, "key": f"asset/{asset}"})["document"])
            self.assertEqual(verified_asset["accounting"], escrow)
            self.assertEqual(verified_asset["accounting"]["liquid_atoms"], str(supply - 2))
            self.assertEqual(verified_asset["state_root"], self.chain.state_commitment())
            mid = self.chain
            self.send("worker", "deliver", instrument=root, evidence=self.proof_of_work)
            self.send("reviewer", "settle", instrument=root, evidence=self.proof_of_work,
                      amount=self.amount(asset, 2), licence=False)
            key = f"balance/{asset}/worker"
            inspected = loads(app.inspect_compute({"section": fabric.FIELD, "key": key})["document"])
            self.assertEqual(inspected["record"]["atoms"], str(payout + 1))
            self.assertNotIn("accounting", inspected)
            proof = native_sdk.record_proof(self.chain, fabric.FIELD, key)
            self.assertEqual(native_sdk.verify_record_proof(proof, self.chain.state_commitment(),
                                                             fabric.FIELD, key), inspected["record"])
            selection = [[fabric.FIELD, f"asset/{asset}"], [fabric.FIELD, key]]
            batch = proof_bundle.create(self.chain, selection)
            verified = proof_bundle.verify(batch, self.chain.state_commitment(), selection)
            self.assertEqual(verified[1]["value"], inspected["record"])
            tampered = deepcopy(proof)
            tampered["page"][0][1]["atoms"] = "0"
            with self.assertRaisesRegex(ValueError, "authenticated section"):
                native_sdk.verify_record_proof(tampered, self.chain.state_commitment(), fabric.FIELD, key)
            self.assertEqual(sum(row["balance"] for row in self.chain.state["accounts"].values()), native_supply)
            self.assertEqual(fabric.reconcile(self.chain)[asset]["liability_atoms"], "0")

            pins = self.write_archive(folder)
            recovered = proof_bundle.load_history(folder, pins)
            self.assertEqual(fabric.reconcile(recovered), fabric.reconcile(self.chain))
            self.assertEqual(recovered.tip, self.chain.tip)
            snapshot = checkpoint_sync.publish(mid, folder / "snapshot")
            witness_keys = {f"witness-{i}": wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS) for i in range(4)}
            policies = {name: {key: val for key, val in ledger.make_policy(keys.values()).items() if key != "version"}
                        for name, keys in witness_keys.items()}
            policy = {"schema": history.POLICY, "chain_id": mid.chain_id, "witnesses": policies, "version": 1,
                      "minimum_height": mid.height, "maximum_age_seconds": 80, "witness_threshold": 3}
            pin = history.policy_digest(policy)
            anchor = snapshot["head"] | {"schema": history.STATEMENT, "issued_at": 10, "valid_until": 50,
                                         "policy_version": 1, "policy_digest": pin}
            bundle = {"schema": history.BUNDLE, "statement": anchor, "approvals": {
                name: wallet.sign_message(self.crypto, witness_keys[name], history.checkpoint_message(anchor))
                for name in list(witness_keys)[:3]}}
            fetch = lambda commitment: wallet.read_json(folder / "snapshot/pages" / checkpoint_sync.page_name(commitment))
            restored, _ = checkpoint_sync.restore_ledger(self.genesis, mid.chain_id, policy, pin,
                                                         bundle, snapshot, fetch, at_unix=20)
            self.assertEqual(fabric.reconcile(restored)[asset], escrow)
            for seal in self.fixture.seals[mid.height:]:
                restored = verify_certified(restored, seal)
            self.assertEqual(fabric.reconcile(restored), fabric.reconcile(self.chain))
        self.retain_archive("hierarchy")

    def test_turnover_carries_past_uint256_and_refuses_noncanonical_quantities(self):
        asset = self.issue(quantity.MAX_ATOMS, name="rolling-unit")
        full = self.amount(asset, quantity.MAX_ATOMS)
        self.send("member", "transfer", amount=full, recipient="worker")
        self.send("worker", "transfer", amount=full, recipient="member")
        current = native_sdk.inspect_application(self.chain, fabric.FIELD, f"asset/{asset}")["accounting"]
        self.assertEqual(current["gross_atoms"], str(2 * quantity.MAX_ATOMS))
        self.assertEqual(int(current["gross_atoms"]).bit_length(), 257)
        malformed = (True, 1, "01", "-1", str(quantity.MODULUS), "1e38")
        for atoms in malformed:
            with self.subTest(atoms=atoms):
                self.refuse("member", "transfer", "quantity|canonical", amount={**full, "atoms": atoms}, recipient="worker")
        self.refuse("member", "transfer", "denomination", amount={**full, "decimals": 17}, recipient="worker")
        self.refuse("member", "issue", "new exact identity", name="rolling-unit", supply=full, terms=self.terms)
        wrong = self.chain.state
        wrong["compute"][fabric.FIELD][f"balance/{asset}/member"]["atoms"] = "1"
        with self.assertRaisesRegex(ValueError, "liquid balances"):
            checkpoint_sync._validate_state(self.chain, wrong, self.chain.height)
        self.retain_archive("turnover")

    def test_signed_record_reservation_refuses_new_liability_without_side_effects(self):
        genesis = deepcopy(self.genesis)
        genesis["native_compute"][fabric.FIELD]["records"] = 3
        self.fixture = SealingFixture(StandardNativeLedger(genesis, self.crypto), self.validators, self.keys)
        asset = self.issue(400)
        root = self.allocate(asset, 300)
        self.refuse("member", "delegate", "signed reservation", parent=root, amount=self.amount(asset, 1),
                    domain="downstream", recipient="worker", deadline=12, terms=self.terms)
        self.assertEqual(fabric.reconcile(self.chain)[asset]["liability_atoms"], "300")
        self.assertEqual(fabric.reconcile(self.chain)[asset]["liquid_atoms"], "100")

    def test_exact_wide_payment_and_sealed_licence_commit_together(self):
        asset = self.issue(128 * 10**36)
        document = {"schema": omega_assets.SCHEMA, "type": "instrument", "version": "v1",
                    "rights": self.terms, "implementation": self.proof_of_work, "capabilities": ["operate"]}
        register = omega_assets.prepare(self.chain, "worker", "register", 1, {"description": document})["proposal"]
        self.commit(self.sign(self.chain.transaction("compute", "worker", register["payload"])))
        packed = omega_assets.terms(["operate"], 50, exclusive=False, revocable=True)
        code = self.chain.state["compute"]["contracts"]["1"]["code"]
        amount = 15 * 10**33
        instrument = self.allocate(asset, amount, licence={"contract": 1, "code": code, "terms": packed, "revision": 1})
        self.refuse("member", "authorize_licence", "asset owner", instrument=instrument)
        self.refuse("worker", "deliver", "separate authorization", instrument=instrument, evidence=self.proof_of_work)
        self.send("worker", "authorize_licence", instrument=instrument)
        with self.assertRaises(ValueError):
            omega_assets.prepare(self.chain, "member", "accept-licence", 1, {"exact_terms": packed})
        self.send("worker", "deliver", instrument=instrument, evidence=self.proof_of_work)
        settle = {"instrument": instrument, "amount": self.amount(asset, amount), "evidence": self.proof_of_work}
        self.refuse("reviewer", "settle", "exact terms", **settle, licence=False)
        self.assertFalse(omega_assets.inspect(self.chain, 1, document, account="member")["principal"]["can_operate"])
        receipt = self.send("reviewer", "settle", **settle, licence=True)
        self.assertTrue(omega_assets.inspect(self.chain, 1, document, account="member")["principal"]["can_operate"])
        self.assertGreater(receipt["fuel_used"], 0)
        self.assertEqual(fabric.reconcile(self.chain)[asset]["gross_atoms"], str(amount))
        self.assertEqual(self.chain.state["compute"][fabric.FIELD][f"balance/{asset}/worker"]["atoms"], str(amount))
        self.assertEqual(fabric.reconcile(self.chain)[asset]["liability_atoms"], "0")
        self.assertIn("wide_authorize_licence", compute_commissioning.commerce_operations(self.chain.compute_config()))
        self.retain_archive("licence")
