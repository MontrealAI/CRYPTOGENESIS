from copy import deepcopy
from unittest import TestCase

from cryptogenesis import codec
from scripts import check_ecosystem_recognition as recognition


def ref(name):
    return codec.digest("disposable-recognition-fixture", name)


class ProtectedRecognitionReview(TestCase):
    def setUp(self):
        self.policy = {"schema": recognition.POLICY, "program": ref("program"), "chain": ref("chain"),
                       "mandate": ref("mandate"), "reserve_role": "ecosystem", "eligibility_review": ref("cohort review"),
                       "assessment": ref("independent financial review"), "principal_cap_atoms": 100,
                       "gross_cap_atoms": 105, "partner_cap_atoms": None, "issued_at": 10, "valid_until": 90}
        self.award = ref("stable award")
        self.claim = {"beneficiary": ref("canonical beneficiary"), "cohorts": {"historical-customer": ref("purchase"),
                                                                             "member": ref("membership")},
                      "basis": "historical-customer", "recipient": "candidate-account", "receiver_control": ref("owner"),
                      "amount_atoms": 75, "fee_atoms": 5, "settlement": None}
        self.schedule = {"schema": recognition.SCHEDULE, "program": self.policy["program"], "chain": self.policy["chain"],
                         "mandate": self.policy["mandate"], "issued_at": 25, "valid_until": 60,
                         "claims": {self.award: self.claim}}

    def pins(self):
        self.schedule["policy"] = codec.digest(recognition.POLICY, self.policy)
        return {"policy_pin": self.schedule["policy"], "schedule_pin": codec.digest(recognition.SCHEDULE, self.schedule)}

    def verify(self, **options):
        pins = options.pop("pins", None) or self.pins()
        return recognition.verify(self.policy, self.schedule, now=30, **pins, **options)

    def request(self, pins):
        return {"schema": recognition.REQUEST, "entitlement": self.award, "schedule": pins["schedule_pin"],
                **{field: self.claim[field] for field in ("beneficiary", "recipient", "receiver_control")}}

    def second(self, **fields):
        entry = self.claim | {"beneficiary": ref("other beneficiary"), "amount_atoms": 10, "fee_atoms": 1} | fields
        self.schedule["claims"][ref("second entitlement")] = entry

    def test_overlap_one_entitlement_and_readback_no_financial_authority(self):
        pins = self.pins()
        case = deepcopy(self.schedule)
        receipt = self.verify(pins=pins, request=self.request(pins))
        self.assertEqual(self.schedule, case)
        self.assertEqual((1, 75, 80, 0), tuple(receipt[name] for name in (
            "entitlements", "reserved_principal_atoms", "gross_debit_atoms", "reconciled_atoms")))
        self.assertEqual(75, receipt["reviewed_amount_atoms"])
        self.assertIs(receipt["settlement_authorized"], False)

    def test_duplicate_beneficiary_across_different_cohorts(self):
        self.second(beneficiary=self.claim["beneficiary"], basis="member")
        with self.assertRaisesRegex(ValueError, "one beneficiary"):
            self.verify()

    def test_unapproved_partner_share_and_reviewed_excess(self):
        partner = {"partner": ref("prior agreement"), "member": ref("member record")}
        self.second(cohorts=partner, basis="partner")
        with self.assertRaisesRegex(ValueError, "separately approved limit"):
            self.verify()
        self.policy["partner_cap_atoms"] = 9
        with self.assertRaisesRegex(ValueError, "exceeds its reviewed.*limit"):
            self.verify()
        self.policy["partner_cap_atoms"] = 10
        self.assertEqual(85, self.verify()["reserved_principal_atoms"])

    def test_gross_fee_and_cumulative_principal_limit(self):
        self.second(amount_atoms=25, fee_atoms=1)
        with self.assertRaisesRegex(ValueError, "fee-inclusive"):
            self.verify()
        self.policy["gross_cap_atoms"] = 150
        self.second(amount_atoms=26, fee_atoms=0)
        with self.assertRaisesRegex(ValueError, "principal"):
            self.verify()

    def test_replay_and_substituted_receiving_account(self):
        pins = self.pins()
        request = self.request(pins)
        with self.assertRaisesRegex(ValueError, "approved receiving account"):
            self.verify(pins=pins, request=request | {"recipient": "other-account"})
        self.claim["settlement"] = ref("certified payment")
        pins = self.pins()
        with self.assertRaisesRegex(ValueError, "already has"):
            self.verify(pins=pins, request=self.request(pins))
        self.second(settlement=self.claim["settlement"])
        with self.assertRaisesRegex(ValueError, "cannot close two"):
            self.verify()

    def test_substituted_chain_stale_schedule_and_unapproved_reserve(self):
        pins = self.pins()
        self.schedule["chain"] = ref("substituted chain")
        with self.assertRaisesRegex(ValueError, "independently retained commitment"):
            self.verify(pins=pins)
        with self.assertRaisesRegex(ValueError, "native chain"):
            self.verify()
        self.schedule["chain"] = self.policy["chain"]
        self.schedule["valid_until"] = 30
        with self.assertRaisesRegex(ValueError, "schedule expired"):
            self.verify()
        self.policy["reserve_role"] = "founder"
        with self.assertRaisesRegex(ValueError, "Ecosystem reserve mandate"):
            self.verify()

    def extend(self):
        pins = self.pins()
        previous = deepcopy(self.schedule)
        self.schedule["issued_at"] += 1
        return previous, pins["schedule_pin"]

    def continuity(self, previous, previous_pin):
        return recognition.verify_continuity(self.policy, previous, self.schedule, previous_pin=previous_pin,
                                             now=30, **self.pins())

    def test_successor_preserves_entitlements_and_reconciles_one_time(self):
        previous, pin = self.extend()
        self.claim["settlement"] = ref("certified settlement")
        self.second(settlement=None)
        result = self.continuity(previous, pin)
        self.assertEqual(result["retained_entitlements"], 1)
        self.assertEqual(result["added_entitlements"], 1)
        self.assertEqual(result["newly_reconciled_entitlements"], 1)
        self.assertEqual(result["previous_schedule"], pin)
        self.assertFalse(result["settlement_authorized"])
        self.assertFalse(result["certified_settlement_verified"])

    def test_successor_cannot_remove_or_rewrite_prior_entitlements(self):
        previous, pin = self.extend()
        self.claim["amount_atoms"] -= 1
        with self.assertRaisesRegex(ValueError, "changes a retained entitlement"):
            self.continuity(previous, pin)
        self.claim["amount_atoms"] += 1
        self.schedule["claims"].clear()
        with self.assertRaisesRegex(ValueError, "omits a retained entitlement"):
            self.continuity(previous, pin)

    def test_successor_cannot_reopen_or_substitute_a_settled_entitlement(self):
        self.claim["settlement"] = ref("original settlement")
        previous, pin = self.extend()
        for changed in (None, ref("other settlement")):
            with self.subTest(changed=changed):
                self.claim["settlement"] = changed
                with self.assertRaisesRegex(ValueError, "changes a retained settlement"):
                    self.continuity(previous, pin)

    def test_successor_requires_an_exact_earlier_pinned_record(self):
        previous, pin = self.extend()
        self.schedule["issued_at"] = previous["issued_at"]
        with self.assertRaisesRegex(ValueError, "follow its retained predecessor"):
            self.continuity(previous, pin)
        self.schedule["issued_at"] += 1
        previous["claims"][self.award]["amount_atoms"] -= 1
        with self.assertRaisesRegex(ValueError, "independently retained commitment"):
            self.continuity(previous, pin)
