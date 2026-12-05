from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qualification.retained_parity_boundary import compile_boundary, covers


EVIDENCE = Path("docs/evidence/state-transcendence/evidence/h97-geth")


class RetainedParityBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boundary = compile_boundary(EVIDENCE)

    def test_exact_real_message_has_scoped_readback(self):
        self.assertTrue(covers(self.boundary, self.boundary["request"]))
        effects = self.boundary["matched_effects"]
        self.assertEqual(effects["settled_message_gas"], 213_863)
        self.assertEqual(effects["log_count"], 3)
        self.assertEqual(effects["output_checkpoint"]["height"], 97)

    def test_new_context_requires_fresh_comparison(self):
        for context in ({}, {"TIMESTAMP": 1740013469},
                        {"TIMESTAMP": 1740013468, "NUMBER": 97},
                        {"TIMESTAMP": 1740013468, "BLOCKHASH": "0x00"}):
            with self.subTest(context=context):
                request = {**self.boundary["request"], "observed_context": context}
                self.assertFalse(covers(self.boundary, request))

    def test_reject_substituted_checkpoint_call_source_or_trace(self):
        for field in ("source", "checkpoint", "transaction", "call_digest", "trace_sha256"):
            with self.subTest(field=field):
                request = deepcopy(self.boundary["request"])
                request[field] = "different"
                self.assertFalse(covers(self.boundary, request))

    def test_changed_retained_input_refused(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "h96-h97-native-projection.json"
            path.write_bytes((EVIDENCE / path.name).read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "unreviewed retained evidence"):
                compile_boundary(path.parent)
