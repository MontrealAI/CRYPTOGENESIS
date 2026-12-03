"""Regression checks for the independent, read-only institutional evidence tool."""

import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path

from portable.cryptogenesis_assess import cryptogenesis_assess as pilot

EXAMPLES = Path(pilot.__file__).parent / "examples"
DAY = "2026-12-03"


def example(name):
    return pilot.read_document(EXAMPLES / name)


class PortableEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.inventory = example("inventory.json")
        self.policy = example("policy.json")
        self.before = example("records-before.json")

    def assess(self, root=None):
        return pilot.assess(
            self.inventory, self.policy, root or EXAMPLES / "evidence", DAY
        )

    def test_live_reference_plan_and_missing_data(self):
        report = self.assess()
        rows = {r["asset"]: r for r in report["rows"]}
        self.assertEqual(
            report["migration_assets"], ["archive-signer", "payment-transport"]
        )
        self.assertEqual(
            report["transitive_dependants"], ["records-export", "statement-verifier"]
        )
        self.assertEqual(
            report["shared_custodians"],
            {"vault-A": ["archive-signer", "payment-transport"]},
        )
        self.assertEqual(
            report["shared_providers"],
            {
                "provider-A": ["archive-signer", "payment-transport"],
                "provider-B": ["candidate-signer", "statement-verifier"],
            },
        )
        self.assertEqual(rows["candidate-signer"]["required_evidence_gaps"], [])
        self.assertEqual(
            rows["vendor-module"]["unknown_fields"], ["provider", "custodian"]
        )
        self.assertEqual(rows["vendor-module"]["action"], "unmapped")
        self.assertEqual(
            rows["payment-transport"]["checks"]["compatibility"], "reported-fail"
        )
        self.assertEqual(
            rows["archive-signer"]["checks"]["recovery"], "outside-date-window"
        )

    def test_wrong_context_refuses_unchanged_receipt(self):
        target = self.inventory["assets"][2]
        target["provider"] = "different-provider"
        row = next(r for r in self.assess()["rows"] if r["asset"] == target["id"])
        self.assertEqual(set(row["checks"].values()), {"wrong-context"})

    def test_unresolvable_artifact_and_descriptor(self):
        pin = self.inventory["assets"][2]["evidence"]["performance"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "evidence"
            shutil.copytree(EXAMPLES / "evidence", root)
            descriptor = root / pin
            artifact = root / json.loads(descriptor.read_bytes())["artifact_sha256"]
            for expected, op in [
                (
                    "artifact-digest-mismatch",
                    lambda: artifact.write_bytes(b"changed public test evidence"),
                ),
                ("artifact-missing-bytes", artifact.unlink),
                (
                    "digest-mismatch",
                    lambda: descriptor.write_bytes(b"changed public descriptor"),
                ),
                ("missing-bytes", descriptor.unlink),
            ]:
                op()
                row = next(
                    r
                    for r in self.assess(root)["rows"]
                    if r["asset"] == "candidate-signer"
                )
                self.assertEqual(row["checks"]["performance"], expected)

    def test_wrong_purpose_and_unresolved_dependency(self):
        self.inventory["assets"][0]["purpose"] = "other"
        self.assertEqual(
            next(r for r in self.assess()["rows"] if r["asset"] == "archive-signer")[
                "action"
            ],
            "unmapped",
        )
        self.inventory["assets"][0]["depends_on"] = ["absent"]
        with self.assertRaisesRegex(ValueError, "unresolved dependency"):
            self.assess()

    def test_cycle_is_bounded_and_dependencies_unordered(self):
        row = self.inventory["assets"][0]
        row["depends_on"] = ["records-export", "candidate-signer"]
        pin = pilot.subject_digest("synthetic-payment-archive", row)
        row["depends_on"].reverse()
        self.assertEqual(pilot.subject_digest("synthetic-payment-archive", row), pin)
        self.assertEqual(
            self.assess()["transitive_dependants"],
            ["records-export", "statement-verifier"],
        )

    def test_duplicate_json_fields_and_names_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            pilot.parse(b'{"purpose":1,"purpose":2}')
        self.inventory["assets"].append(deepcopy(self.inventory["assets"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate asset"):
            self.assess()
        self.before["records"].append(deepcopy(self.before["records"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate financial"):
            pilot.compare_records(self.before, self.before)

    def test_equal_balances_do_not_hide_owner_and_obligation_changes(self):
        after = example("records-altered.json")
        result = pilot.compare_records(self.before, after)
        self.assertEqual(result["before_totals"], result["after_totals"])
        self.assertEqual(result["status"], "different")
        observed = {r["id"]: r["fields"] for r in result["changed"]}
        self.assertEqual(
            observed,
            {
                "escrow-A": ["amount_minor", "owner"],
                "escrow-B": ["amount_minor"],
                "claim-C": ["obligation_state"],
            },
        )

    def test_scope_identity_addition_removal_and_handoff(self):
        after = deepcopy(self.before)
        after["records"][0]["id"] = "other"
        result = pilot.compare_records(self.before, after)
        self.assertEqual(result["missing"], ["escrow-A"])
        self.assertEqual(result["added"], ["other"])
        after["scope"] = "unrelated"
        with self.assertRaisesRegex(ValueError, "scopes differ"):
            pilot.compare_records(self.before, after)

    def test_pin_and_reordered_recovery(self):
        after = example("records-recovered.json")
        first = pilot.compare_records(self.before, after)
        self.assertEqual(first["baseline_pin"], "not-supplied")
        good = pilot.compare_records(self.before, after, first["before_sha256"])
        self.assertEqual((good["baseline_pin"], good["status"]), ("matched", "equal"))
        with self.assertRaisesRegex(ValueError, "supplied pin"):
            pilot.compare_records(self.before, after, "0" * 64)

    def test_large_minor_units_and_fraction_refusal(self):
        self.before["records"][0]["amount_minor"] = "9" * 38
        result = pilot.compare_records(self.before, self.before)
        self.assertEqual(result["before_totals"]["CAD"], str(int("9" * 38) + 90000))
        for value in ("01", "-0", "1.25", "1e7", 13, True):
            self.before["records"][0]["amount_minor"] = value
            with self.assertRaisesRegex(ValueError, "minor-unit"):
                pilot.compare_records(self.before, self.before)

    def test_cli_returns_machine_readable_difference_and_exit_two(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = pilot.main(
                [
                    "continuity",
                    str(EXAMPLES / "records-before.json"),
                    str(EXAMPLES / "records-altered.json"),
                ]
            )
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out.getvalue())["status"], "different")
