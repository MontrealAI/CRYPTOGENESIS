"""Regression controls for the offline mission boundary."""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import tempfile
import unittest

from cryptogenesis import codec
from qualification import mission_spec


def sha(data):
    return hashlib.sha256(data).hexdigest()


class MissionSpecTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.payload = b'{"state":{"validated":true,"escrow":0}}'
        self.artifact = Path(self.directory.name) / "readback.json"
        self.artifact.write_bytes(self.payload)
        self.mission = {
            "schema": mission_spec.SCHEMA,
            "id": "another-refund-audit",
            "purpose": "Verify completion of a refund",
            "evidence": {"readback": {"sha256": sha(self.payload), "max_bytes": 256}},
            "outcomes": {
                "recover-escrow": {
                    "description": "Validate the readback and empty escrow",
                    "all": [
                        {
                            "operator": "eq",
                            "left": {"evidence": "readback", "path": ["state", "validated"]},
                            "right": {"value": True},
                        },
                        {
                            "operator": "le",
                            "left": {"evidence": "readback", "path": ["state", "escrow"]},
                            "right": {"value": 0},
                        },
                    ],
                },
            },
            "execution": {"profile": "offline-json-evidence/v1", "max_evidence_bytes": 256},
            "adjudication": {"independent_acceptance_required": True, "scope": "Refund audit"},
            "economics": {
                "mode": "valueless-native-agijobmanager",
                "chain": "test-chain",
                "manager": "0x" + "a" * 40,
                "funding": None,
            },
            "rights": "Document provenance on redistribution",
            "recovery": "Reconcile the terminal receipt",
            "successor": "Retain the verifier",
        }
        self.files = {"readback": self.artifact}

    def run_assessment(self, submitted=None, pin=None):
        parsed = mission_spec.parse(codec.canonical(self.mission))
        pin = pin or mission_spec.manifest(parsed)["mission_sha256"]
        return mission_spec.assess(parsed, pin, self.files, submitted or {})

    def test_success_has_no_native_or_independent_authority(self):
        result = self.run_assessment()
        self.assertEqual(result["predicate_result"], "PASS")
        self.assertEqual(result["native_authority"], "EXTERNAL")
        self.assertEqual(result["native_funding"], "NOT EXECUTED")
        self.assertEqual(result["native_settlement"], "NOT EXECUTED")
        self.assertEqual(result["independent_acceptance"], "NOT VERIFIED")

    def test_native_binding_cannot_be_substituted(self):
        parsed = mission_spec.parse(codec.canonical(self.mission))
        original_pin = mission_spec.manifest(parsed)["mission_sha256"]
        self.mission["economics"]["manager"] = "0x" + "b" * 40
        with self.assertRaisesRegex(mission_spec.MissionError, "retained specification"):
            self.run_assessment(pin=original_pin)

    def test_evidence_mutation_fails_closed(self):
        self.artifact.write_bytes(self.payload + b" ")
        with self.assertRaisesRegex(mission_spec.MissionError, "artifact digest mismatch"):
            self.run_assessment()

    def test_prospective_artifact_requires_submission_pin(self):
        self.mission["evidence"]["readback"]["sha256"] = None
        with self.assertRaisesRegex(mission_spec.MissionError, "prospective artifact roster"):
            self.run_assessment()
        self.assertEqual(
            self.run_assessment({"readback": sha(self.payload)})["predicate_result"], "PASS"
        )
        with self.assertRaisesRegex(mission_spec.MissionError, "artifact digest mismatch"):
            self.run_assessment({"readback": sha(b"wrong submission")})

    def test_numeric_and_boolean_values_do_not_coerce(self):
        checks = self.mission["outcomes"]["recover-escrow"]["all"]
        checks[0]["right"]["value"] = 1
        self.assertEqual(self.run_assessment()["predicate_result"], "FAIL")
        checks[0]["operator"] = "le"
        with self.assertRaisesRegex(mission_spec.MissionError, "requires integer operands"):
            self.run_assessment()

    def test_unknown_paths_and_duplicate_members_are_refused(self):
        checks = self.mission["outcomes"]["recover-escrow"]["all"]
        checks[0]["left"]["path"].append("no-entry")
        with self.assertRaisesRegex(mission_spec.MissionError, "unresolved acceptance path"):
            self.run_assessment()
        self.artifact.write_bytes(b'{"same":1,"same":2}')
        self.mission["evidence"]["readback"]["sha256"] = sha(self.artifact.read_bytes())
        with self.assertRaisesRegex(codec.CodecError, "duplicate JSON object key"):
            self.run_assessment()

    def test_mission_cannot_add_execution_or_authority_fields(self):
        for section, key, value in (
            ("execution", "command", ["python", "payload.py"]),
            ("economics", "native_authority", "SELF"),
            ("adjudication", "independent_acceptance_required", False),
        ):
            with self.subTest(section=section, key=key):
                mission = copy.deepcopy(self.mission)
                mission[section][key] = value
                with self.assertRaises(mission_spec.MissionError):
                    mission_spec.parse(codec.canonical(mission))

    def test_both_declared_and_actual_evidence_are_bounded(self):
        self.mission["execution"]["max_evidence_bytes"] = 255
        with self.assertRaises(mission_spec.MissionError):
            self.run_assessment()
        self.mission["execution"]["max_evidence_bytes"] = 256
        self.artifact.write_bytes(b" " * 257)
        with self.assertRaisesRegex(mission_spec.MissionError, "file exceeds the byte budget"):
            self.run_assessment()


if __name__ == "__main__":
    unittest.main()
