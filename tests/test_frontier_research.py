from pathlib import Path
import tempfile
import unittest

from cryptogenesis.frontier_research import (ObservedVerifier, load_seed, observe_sources,
                                            retain, retained, signature_identity)


class Backend:
    def __init__(self):
        self.calls = []

    def verify(self, algorithm, key, signature, message):
        arguments = (algorithm, key, signature, message)
        self.calls.append(arguments)
        return arguments == ("ed25519", "key", "signature", b"message")


class FrontierResearchTests(unittest.TestCase):
    def test_retained_work_is_exact_and_failures_always_use_backend(self):
        valid = ("ed25519", "key", "signature", b"message")
        backend = Backend()
        verifier = ObservedVerifier(backend, [signature_identity(*valid)])
        self.assertTrue(verifier.verify(*valid))
        self.assertEqual(backend.calls, [])
        for changed in (
            ("ml-dsa-65", *valid[1:]),
            (valid[0], "other_key", *valid[2:]),
            (*valid[:2], "changed_signature", valid[3]),
            (*valid[:3], b"different_message"),
        ):
            self.assertFalse(verifier.verify(*changed))
            self.assertFalse(verifier.verify(*changed))
        self.assertEqual(verifier.calls, 8)
        self.assertEqual(verifier.retained_hits, 1)

    def test_scope_and_integrity_are_rechecked(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            scope = {"archive": "archive1"}
            value = {"schema": "cryptogenesis.research.archive-signatures.v1",
                     "scope": scope, "accepted_signature_inputs": ["1" * 64]}
            receipt = retain(root / "receipts", value)
            self.assertEqual(load_seed(root, receipt, scope), value)
            with self.assertRaisesRegex(ValueError, "does not match"):
                load_seed(root, receipt, {"archive": "archive2"})
            with self.assertRaisesRegex(ValueError, "independently retained"):
                retained(root / "receipts", "../other")
            (root / "receipts" / (receipt + ".json")).write_text("{}")
            with self.assertRaisesRegex(ValueError, "content verification"):
                load_seed(root, receipt, scope)

    def test_source_observation_preserves_change_and_unavailable(self):
        before = {"status": "observed", "sha256": "a" * 64, "bytes": 1}
        after = {"status": "observed", "sha256": "b" * 64, "bytes": 1}
        missing = {"status": "unavailable", "error": "offline"}
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            first = observe_sources(root, fetch=lambda _: before)
            second = observe_sources(
                root, first["receipt_sha256"],
                fetch=lambda url: after if "8610" in url else missing if "ietf" in url else before,
            )
            self.assertEqual(second["prior_receipt"], first["receipt_sha256"])
            self.assertEqual(second["sources"]["nist_ir_8610"]["change"], "review_source_change")
            self.assertEqual(second["sources"]["ietf_composite_signatures"]["change"], "unavailable")
            self.assertEqual(second["sources"]["nist_fips_204"]["change"], "same_bytes")
            self.assertNotEqual(second["receipt_sha256"], first["receipt_sha256"])


if __name__ == "__main__":
    unittest.main()
