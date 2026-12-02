import unittest

from qualification.cross_round_signer import assess


class NativeCrossRoundTests(unittest.TestCase):
    def test_real_signer_agrees_with_certified_rule_vectors(self):
        receipt = assess()
        self.assertEqual(receipt["cases"], 240)
        self.assertEqual(receipt["accepted"] + receipt["refused_unchanged"], 240)
        self.assertGreater(receipt["refused_unchanged"], 0)
        self.assertGreater(receipt["existing_signature_replays"], 0)
        self.assertEqual(receipt["accepted"], receipt["accepted_idempotent"])
