"""Exercise the detached verifier with disposable native authorities and receipt fixtures."""

from copy import deepcopy
from datetime import datetime
import unittest

from cryptogenesis import codec, wallet
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from qualification import production_release as native
from qualification import repository_distribution as distribution
from qualification import repository_financial_admission as admission
from qualification.repository_release_identity import RepositoryReleaseIdentity


class RepositoryAdmissionTests(unittest.TestCase):
    identity = {"repository": native.delivery.REPO, "tag": native.TAG, "source": "a" * 40, "tree": "b" * 40}
    published_at = "2026-12-09T00:00:00Z"
    published_unix = int(datetime.fromisoformat(published_at.replace("Z", "+00:00")).timestamp())
    issued_at = published_unix + 10
    expires_at = issued_at + 60
    readback = {
        **identity, "schema": distribution.RECEIPT, "id": 42, "published_at": published_at,
        "manifest_sha256": "a" * 64, "asset_count": 14, "scope": "software-distribution-only",
        "attestation_verified": True, "immutable_release_verified": True,
        "financial_admission": False, "financial_activation": False,
    }
    acceptance = {
        **identity, "schema": native.SOFTWARE_ACCEPTANCE,
        "evidence": {name: codec.digest("repository-admission-test", name) for name in native.SOFTWARE_REVIEW_EVIDENCE},
    }
    acceptance_bytes = codec.canonical(acceptance)

    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        keys = cls.keys = {f"authority-{idx}": wallet.new_keys(cls.crypto, PQ_ONLY_ALGORITHMS) for idx in range(4)}
        cls.policy = {
            "schema": native.POLICY, "threshold": 3,
            "signers": {name: {suite: key.public_key for suite, key in pair.items()} for name, pair in keys.items()},
        }
        cls.pin = native.policy_pin(cls.policy)
        statement = admission.prepare(cls.readback, cls.acceptance_bytes, policy_pin=cls.pin,
                                      issued_at=cls.issued_at, valid_until=cls.expires_at)
        cls.approval = {
            "statement": statement,
            "signatures": {name: wallet.sign_message(cls.crypto, keys[name], admission.signing_message(statement))
                           for name in tuple(keys)[:cls.policy["threshold"]]},
        }
        cls.wrong_domain = {
            "statement": statement,
            "signatures": {name: wallet.sign_message(cls.crypto, keys[name], native.signing_message(statement))
                           for name in tuple(keys)[:cls.policy["threshold"]]},
        }

    def verify(self, **changes):
        return admission.verify(**{
            "readback": self.readback, "acceptance_bytes": self.acceptance_bytes, "policy": self.policy,
            "policy_pin": self.pin, "approval": self.approval, "at_unix": self.issued_at, "backend": self.crypto,
            **changes,
        })

    def test_exact_dual_post_quantum_quorum_and_observation_time(self):
        expected = self.issued_at, self.expires_at
        self.assertEqual(self.verify(), expected)
        self.assertEqual(self.verify(at_unix=self.expires_at - 1), expected)
        for timestamp in (self.issued_at - 1, self.expires_at, self.expires_at + 10, True):
            with self.subTest(timestamp=timestamp), self.assertRaisesRegex(ValueError, "signed window"):
                self.verify(at_unix=timestamp)

    def test_offer_no_admission_from_local_or_unverified_readback(self):
        for change in ({"immutable_release_verified": False}, {"attestation_verified": False},
                       {"financial_admission": True}, {"financial_activation": True},
                       {"scope": "financial"}, {"schema": native.MANIFEST}, {"id": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.verify(readback={**self.readback, **change})
        with self.assertRaises(ValueError):
            self.verify(readback=None)
        with self.assertRaises(ValueError):
            self.verify(approval=None)

    def test_different_release_identity_or_manifest_cannot_reuse_approval(self):
        for change in ({"id": 43}, {"source": "c" * 40}, {"tree": "c" * 40}, {"tag": "different"},
                       {"manifest_sha256": "f" * 64}, {"published_at": "2026-12-09T00:00:01Z"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.verify(readback={**self.readback, **change})

    def test_successor_identity_requires_its_own_exact_native_admission(self):
        fixture = RepositoryReleaseIdentity("sovereign-v9.8.7")
        self.assertEqual(self.verify(), (self.issued_at, self.expires_at))
        with self.assertRaisesRegex(ValueError, "independently verified immutable"):
            self.verify(identity=fixture)
        readback = {**self.readback, "tag": fixture.tag, "id": 43, "manifest_sha256": "f" * 64}
        acceptance = codec.canonical({**self.acceptance, "tag": fixture.tag})
        with self.assertRaisesRegex(ValueError, "exact independent software acceptance"):
            self.verify(readback=readback, identity=fixture)
        with self.assertRaisesRegex(ValueError, "differs from the exact immutable release"):
            self.verify(readback=readback, acceptance_bytes=acceptance, identity=fixture)
        signed = admission.prepare(readback, acceptance, policy_pin=self.pin, issued_at=self.issued_at,
                                   valid_until=self.expires_at, identity=fixture)
        proof = {"statement": signed, "signatures": {
            name: wallet.sign_message(self.crypto, self.keys[name], admission.signing_message(signed))
            for name in tuple(self.keys)[:3]
        }}
        self.assertEqual(self.verify(readback=readback, acceptance_bytes=acceptance, identity=fixture, approval=proof),
                         (self.issued_at, self.expires_at))
        with self.assertRaisesRegex(ValueError, "independently verified immutable"):
            self.verify(readback=readback, acceptance_bytes=acceptance, approval=proof)

    def test_acceptance_schema_commitments_and_exact_bytes(self):
        approval = {**self.acceptance, "schema": native.ACCEPTANCE}
        evidence = dict(self.acceptance["evidence"])
        evidence.pop(next(iter(evidence)))
        for acceptance in (codec.canonical(approval), codec.canonical({**self.acceptance, "evidence": evidence}),
                           self.acceptance_bytes + b"\n"):
            with self.subTest(acceptance=acceptance[:40]), self.assertRaises(ValueError):
                self.verify(acceptance_bytes=acceptance)

    def test_wrong_domain_schema_and_purpose_fail(self):
        with self.assertRaisesRegex(ValueError, "invalid native repository admission signature"):
            self.verify(approval=self.wrong_domain)
        for change in ({"purpose": "software-publication"}, {"schema": native.APPROVAL}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "exact immutable release"):
                self.verify(approval={**self.approval, "statement": {**self.approval["statement"], **change}})

    def test_short_quorum_or_missing_signature_family_fails(self):
        missing_authority = deepcopy(self.approval)
        missing_authority["signatures"].popitem()
        with self.assertRaisesRegex(ValueError, "enrolled native quorum"):
            self.verify(approval=missing_authority)
        missing_family = deepcopy(self.approval)
        next(iter(missing_family["signatures"].values())).pop(PQ_ONLY_ALGORITHMS[1])
        with self.assertRaisesRegex(ValueError, "unexpected fields"):
            self.verify(approval=missing_family)

    def test_publication_and_admission_window_are_separate(self):
        for issued in (self.published_unix - 1, self.published_unix):
            with self.subTest(issued=issued), self.assertRaisesRegex(ValueError, "after publication"):
                admission.prepare(self.readback, self.acceptance_bytes, policy_pin=self.pin,
                                  issued_at=issued, valid_until=self.expires_at)
        with self.assertRaisesRegex(ValueError, "expiry"):
            admission.prepare(self.readback, self.acceptance_bytes, policy_pin=self.pin,
                              issued_at=self.issued_at, valid_until=self.issued_at)

    def test_policy_pin_is_independent_and_bound_to_transcript(self):
        changed = {**self.policy, "threshold": 4}
        with self.assertRaisesRegex(ValueError, "enrolled pin"):
            self.verify(policy=changed)
        with self.assertRaisesRegex(ValueError, "exact immutable release"):
            self.verify(policy=changed, policy_pin=native.policy_pin(changed))


if __name__ == "__main__":
    unittest.main()
