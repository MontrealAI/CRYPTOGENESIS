from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import extensions, ledger, monetary_activity as activity, wallet
from cryptogenesis.submission import transaction_id
from qualification import monetary_stress as stress
from qualification.unified_network import verify_certified
from tests import test_sovereign_completion as completion


class MonetaryResearchTests(unittest.TestCase):
    def test_matched_release_curves_and_first_shortfalls(self):
        result = stress.run()
        for case in result["security"].values():
            outcomes = case["outcomes"]
            schedule, issuance = outcomes["scheduled-fixed-reserve"], outcomes["capped-progressive-issuance"]
            self.assertEqual(schedule | {"newly_issued_units": issuance["newly_issued_units"]}, issuance)
            self.assertEqual(schedule["newly_issued_units"], 0)
            self.assertEqual(issuance["released_security_units"], issuance["newly_issued_units"])
            self.assertLessEqual(issuance["newly_issued_units"], stress.SECURITY_BUDGET)
        self.assertEqual(result["security"]["low-adoption"]["outcomes"]["liquid-fixed-reserve"]["first_unfunded_period"], 8)
        self.assertEqual(result["security"]["price-down-75pct"]["outcomes"]["liquid-fixed-reserve"]["first_unfunded_period"], 3)
        captured = result["contributions"]["two-false-per-period-admitted"]
        self.assertEqual(captured["verified_work_units_paid"] + captured["false_award_units_paid"], stress.CONTRIBUTION_BUDGET)
        self.assertEqual(captured["false_award_units_paid"], 160)
        self.assertEqual(result["concentration"]["seven-wallets-one-controller"]["hhi_unit_interval"], "13/25")

    def test_two_endorsements_bind_exact_sales_and_refunds_to_valueless_history(self):
        fixture = completion.CompletionTests()
        fixture.setUpClass()
        genesis = fixture.chain().genesis
        genesis["native_asset"] = {"symbol": "SOV", "decimals": 0}
        # bob needs enough funds to cover the fee on a partial reversal.
        genesis["accounts"]["bob"]["balance"] = 50
        chain = completion.StandardNativeLedger(genesis, fixture.backend)
        charged = fixture.transfer(chain, 20)
        first = fixture.seal(chain, charged)
        chain = verify_certified(chain, first)
        intent = chain.transaction("transfer", "bob", {"to": "alice", "amount": 5})
        refunded = ledger.envelope(intent, wallet.sign_message(fixture.backend, fixture.keys["bob"], ledger.tx_message(intent)))
        second = fixture.seal(chain, refunded)
        chain = verify_certified(chain, second)
        pins = {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip, "root": chain.state_commitment()}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            wallet.write_json(root / "genesis.json", genesis)
            for index, seal in enumerate((first, second), 1):
                wallet.write_json(root / "seals" / f"{index:08d}.json", seal)
            report = activity.report(root, pins)
            self.assertEqual(report["classified_native_principal_units"]["unclassified"], "25")
            self.assertEqual(report["financial_external_net_units"], "0")
            self.assertEqual(report["fee_units_separate"], "18")
            with self.assertRaises(ValueError):
                activity.report(root, {**pins, "root": chain.chain_id})

            review = root / "review"
            keys = {name: wallet.new_keys(fixture.backend, ledger.PQ_ONLY_ALGORITHMS) for name in activity.REVIEWERS}
            registry = {"schema": extensions.REGISTRY, "version": 1, "chain_id": chain.chain_id, "extensions": {
                name: {"capabilities": ["application-evidence"], "policy": ledger.make_policy(secret.values())}
                for name, secret in keys.items()}}
            pin = extensions.registry_pin(registry)
            wallet.write_json(review / "registry.json", registry)
            evidence = {}
            for role in sorted(activity.PROOFS):
                content = ("SYNTHETIC " + role).encode("ascii")
                hashed = sha256(content).hexdigest()
                (review / hashed).write_bytes(content)
                evidence[role] = {"sha256": hashed, "size": len(content), "format": "text/plain"}
            sale = {"transaction": transaction_id(charged), "buyer_group": "buyer", "seller_group": "seller",
                    "invoice_id": sha256(b"dummy invoice id").hexdigest(), "refund_transactions": [transaction_id(refunded)],
                    "offchain_offsets_units": 2, "evidence": evidence}
            case = {"schema": "sov.activity-review.v1", "chain_id": chain.chain_id, "tip": chain.tip, "sales": [sale]}

            def sign_case(document, signers):
                wallet.write_json(review / "activity.json", document, replace=True)
                raw = (review / "activity.json").read_bytes()
                for principal in signers:
                    body = {"schema": extensions.RECORD, "chain_id": chain.chain_id, "height": chain.height,
                            "tip": chain.tip, "registry": pin, "principal": principal, "capability": "application-evidence",
                            "sequence": 1, "issued_at": 1, "expires_at": 100,
                            "artifact": {"size": len(raw), "sha256": sha256(raw).hexdigest(), "format": "application/json"}}
                    signed = {"body": body, "signatures": wallet.sign_message(fixture.backend, keys[principal], extensions.message(body))}
                    wallet.write_json(review / (principal + ".json"), signed, replace=True)

            sign_case(case, keys)
            verified = activity.report(root, pins, review_directory=review, registry_pin=pin, at_unix=50)
            self.assertEqual(verified["reviewed_nominal_net_units"], "13")
            self.assertEqual(verified["classified_native_principal_units"]["customer_refund"], "5")
            self.assertEqual(verified["valueless_gross_flow_units"], "25")
            self.assertEqual(verified["financial_external_net_units"], "0")
            # A new cutoff or invoice cannot be accepted on just one endorsement.
            changed = deepcopy(case)
            changed["sales"][0]["offchain_offsets_units"] = 3
            sign_case(changed, ["commercial-witness"])
            with self.assertRaises(ValueError):
                activity.read_review(chain, review, pin, 50)
            for edits in ({"refund_transactions": [transaction_id(refunded)] * 2}, {"offchain_offsets_units": 16},
                          {"buyer_group": "seller"}, {"transaction": "0" * 64}):
                rows = {transaction_id(charged): {"payer": "alice", "recipient": "bob", "position": (1, 0),
                           "kind": "transfer", "classification": "unclassified", "amount": 20},
                        transaction_id(refunded): {"payer": "bob", "recipient": "alice", "position": (2, 0),
                           "kind": "transfer", "classification": "unclassified", "amount": 5}}
                with self.subTest(edits=edits), self.assertRaises(ValueError):
                    activity.reconcile(rows, [sale | edits], False, review)
            with self.assertRaises(ValueError):
                activity.reconcile(rows, [sale, sale], False, review)
            (review / evidence["funding"]["sha256"]).write_bytes(b"changed funding record")
            with self.assertRaises(ValueError):
                activity.reconcile(rows, [sale], False, review)
