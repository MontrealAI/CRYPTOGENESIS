"""Independent local controls for tender, buyer, ordinary counterfactual and cost scenarios."""

import copy
import subprocess
import tempfile
import unittest
from pathlib import Path

from qualification.civilization_economy import accounting, customer, ordinary


class ProcurementTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.terms_path = customer.HERE / "terms.json"
        self.terms = customer.load(self.terms_path)
        self.receipt = self.root / "fixture.json"
        pins = {name: customer.sha(name.encode()) for name in customer.FIELDS}
        self.technical = {
            "schema": "sovereign.civilization.evaluation-receipt.v1",
            "stage": "FC-C",
            "decision": "GO",
            "eligible": True,
            "correctness": {"complete_delivery": True},
            **pins,
            "fixture": "generated program control only",
        }
        self.technical["matched_references"] = {
            "registered_owner": "worker-0",
            "registration_sha256": "2" * 64,
        }
        self.receipt.write_bytes(customer.encode(self.technical))
        self.pins = {
            **pins,
            "technical_receipt_sha256": customer.sha(self.receipt.read_bytes()),
        }

        quote = {
            "schema": "sovereign.civilization.prospective-certified-quote.v1",
            "asset_registration_sha256": "2" * 64,
            "amount_test": 12000,
            "technical_instrument_sha256": self.technical["instrument_sha256"],
            "eligible_qualification": "exact-settled-job",
            "buyer": "sponsor-2",
            "seller": "worker-0",
            "buyer_preexisting_operation_right": False,
            "buyer_balance_before_purchase_test": 20000,
            "rights": {
                "rights": ["operate"],
                "exclusive": False,
                "revocable": False,
                "expires": 180,
            },
            "native_transaction": "3" * 64,
            "source_checkpoint_sha256": "4" * 64,
        }
        self.pins.update(
            certified_native_offer=quote,
            certified_native_offer_sha256=customer.sha(customer.encode(quote)),
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_fresh_signed_ordinary_and_customer(self):
        proof = ordinary.run(
            self.terms, self.receipt, self.pins["technical_receipt_sha256"]
        )
        self.pins["ordinary_checkpoint_sha256"] = customer.sha(
            customer.encode(proof["detached_checkpoint"])
        )
        summary = customer.prepare(
            self.terms_path, self.receipt, self.pins, ordinary_proof=proof
        )
        secret = self.root / "fresh-disposable-control" / "test.pem"
        enrolled = customer.enroll(self.terms_path, secret, self.root / "enrollment")
        packet = customer.sign(summary, enrolled, secret)
        self.assertEqual(
            customer.verify(packet, enrolled, enrolled["spki_sha256"])[
                "native_amount_authorized_test"
            ],
            12000,
        )
        self.assertEqual(summary["primary"]["native_all_in_test"], 14406)
        self.assertEqual(summary["primary"]["ordinary_minus_native_test"], 597)
        self.assertEqual(
            summary["mandatory_incumbent_counterfactual"]["decision"], "ORDINARY"
        )
        self.assertEqual(
            summary["self_service_equivalence_control"]["lowest_ordinary"][
                "all_in_test"
            ],
            0,
        )
        self.assertEqual(proof["terminal_accounts"]["future-commission"], 3200)
        self.assertTrue(all(proof["functional_controls"].values()))
        forged = copy.deepcopy(packet)
        forged["statement"]["native_amount_authorized_test"] += 1
        with self.assertRaises(subprocess.CalledProcessError):
            customer.verify(forged, enrolled, enrolled["spki_sha256"])
        with self.assertRaisesRegex(ValueError, "enrollment"):
            customer.verify(packet, enrolled, "0" * 64)
        with self.assertRaisesRegex(ValueError, "substituted detached"):
            customer.prepare(
                self.terms_path,
                self.receipt,
                {**self.pins, "ordinary_checkpoint_sha256": "0" * 64},
                ordinary_proof=proof,
            )
        with self.assertRaisesRegex(ValueError, "independent technical"):
            customer.prepare(
                self.terms_path,
                self.receipt,
                {**self.pins, "delivery_sha256": "0" * 64},
                ordinary_proof=proof,
            )
        with self.assertRaisesRegex(ValueError, "wrong conventional"):
            ordinary.readback(proof, self.pins["ordinary_checkpoint_sha256"], "0" * 64)

    def test_ordinary_refusal_lowers_and_boundaries(self):
        result = customer.tender(self.terms, eligible=False)
        self.assertEqual(result["decision"], "REFUSE")
        result = customer.tender(self.terms, eligible=True, native_bid=14999)
        self.assertEqual(result["decision"], "REFUSE")
        for price, decision in [
            (14405, "ORDINARY"),
            (14406, "ORDINARY"),
            (14407, "BUY"),
        ]:
            result = customer.tender(
                self.terms,
                eligible=True,
                cheaper_equivalent_bids=[
                    {
                        "supplier": "equal service",
                        "all_in_test": price,
                        "equivalent_rights": True,
                        "complete_service": True,
                    }
                ],
            )
            self.assertEqual(result["decision"], decision)
        self.technical.update(
            decision="NO-GO", eligible=False, correctness={"complete_delivery": False}
        )
        self.receipt.write_bytes(customer.encode(self.technical))
        pin = customer.sha(self.receipt.read_bytes())
        output = ordinary.run(self.terms, self.receipt, pin)
        self.assertEqual(output["terminal_accounts"], ordinary.ACCOUNTS)
        self.assertEqual(output["same_receipt_commercial_result"]["decision"], "REFUSE")

    def test_signed_cost_break_even_and_competitor(self):
        report = accounting.price(self.terms, [], paid_orders=1)
        base = report["scenarios"][0]
        self.assertEqual(base["hypothetical_break_even_distinct_paid_sites"], 12)
        self.assertEqual(base["net_value_at_observed_order_count_usd"], -727.333333)
        self.assertIsNone(
            report["scenarios"][-1]["hypothetical_break_even_distinct_paid_sites"]
        )
        self.assertEqual(report["actual_external_revenue_usd"], 0)
        attestation = accounting.attest(report)
        pin = attestation["statement"]["spki_sha256"]
        self.assertTrue(
            accounting.check_attestation(report, attestation, pin)["verified"]
        )
        with self.assertRaisesRegex(ValueError, "differs"):
            accounting.check_attestation(report, attestation, "0" * 64)
        with self.assertRaisesRegex(ValueError, "differs"):
            accounting.check_attestation(
                {**report, "actual_external_revenue_usd": 1}, attestation, pin
            )
