"""Read old certified ownership without acquiring current signing authority."""

from hashlib import sha256
from unittest import TestCase

from cryptogenesis import codec, ledger
from qualification import cryptographic_continuity_status
from tests import test_dynamic_roster_handoff


class CryptographicContinuityStatusTests(TestCase):
    @classmethod
    def setUpClass(cls):
        test_dynamic_roster_handoff.DynamicRosterHandoffTests.setUpClass()

    def setUp(self):
        fixture = test_dynamic_roster_handoff.DynamicRosterHandoffTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.fixture = fixture
        case = fixture.case
        payload = case.add_scope()
        case.change(payload, incoming="entrant", payee="new-payee")
        self.bundle = fixture.checkpoint()
        self.pin = sha256(codec.canonical(self.bundle)).hexdigest()

    def retained(self, unavailable, pin):
        fixture = self.fixture
        case = fixture.case
        return cryptographic_continuity_status.verify_retained(
            case.genesis, lambda height: codec.loads(case.seals[height - 1]), fixture.policy, fixture.policy_pin,
            self.bundle, pin, unavailable, account="founder", backend=case.fixture.crypto)

    def test_archival_ownership_is_readable_when_either_native_family_is_unavailable(self):
        chain = self.fixture.case.chain
        for unavailable in ledger.PQ_ONLY_ALGORITHMS:
            with self.subTest(unavailable=unavailable):
                receipt = self.retained((unavailable,), self.pin)
                self.assertEqual(receipt["checkpoint"]["state_root"], chain.state_commitment())
                self.assertEqual(receipt["account"]["balance_atoms"], str(chain.state["accounts"]["founder"]["balance"]))
                self.assertFalse(receipt["account"]["spend_policy_available"])
                self.assertFalse(receipt["account"]["recovery_policy_available"])
                self.assertEqual(receipt["eligible_validators"], 0)
                self.assertEqual(receipt["eligible_governors"], 0)
                self.assertTrue(receipt["safe_halt_required"])
                self.assertFalse(receipt["signing_authorized"])

    def test_archival_check_requires_the_separately_retained_bundle_fingerprint(self):
        with self.assertRaisesRegex(ValueError, "retained fingerprint"):
            self.retained((), "0" * 64)
        receipt = self.retained((), self.pin)
        self.assertFalse(receipt["safe_halt_required"])
        self.assertFalse(receipt["signing_authorized"])
