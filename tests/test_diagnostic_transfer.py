"""Reproduce prospective replay, conservative freshness, and advisory authority."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis.codec import canonical
from cryptogenesis.diagnostic_review import INTAKE
from cryptogenesis.research_storage import retain, sha256
from qualification import diagnostic_transfer


def _write(path, case):
    raw = canonical({"schema": INTAKE, "cases": [case]})
    path.write_bytes(raw)
    return sha256(raw)


def _model(*, equivalent=True):
    result = {
        "id": "checkpoint-reader",
        "domains": ["sealed", "custody", "archive", "backup"],
        "requirements": [{"id": "safe-recovery", "routes": [
            ["sealed", "custody", "archive"], ["sealed", "custody", "backup"],
        ]}],
        "budget": 3,
        "installed": [{"id": "seal", "units": 1, "routes": [["sealed"]]},
                      {"id": "archive-copy", "units": 1, "routes": [["archive"]]}],
        "available": [
            {"id": "current-route", "units": 1, "routes": [["custody", "archive"], ["custody", "backup"]]},
            {"id": "proof", "units": 2, "routes": [["sealed", "custody", "archive"], ["sealed", "custody", "backup"]]},
        ],
    }
    if equivalent:
        result["available"].extend([
            {"id": "redundant-route", "units": 2, "routes": [["custody", "archive"], ["custody", "backup"]]},
            {"id": "inverted-route", "units": 2, "routes": [["!custody"], ["!archive", "!backup"]]},
        ])
    return result


class DiagnosticTransfer(TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        folder = Path(work.name)
        self.state = folder / "advisory"
        self.development = folder / "development.json"
        self.fresh = folder / "fresh.json"
        baseline = {
            "id": "development-reader", "domains": ["owner", "policy"],
            "requirements": [{"id": "complete", "routes": [["owner", "policy"]]}],
            "budget": 2, "installed": [{"id": "identity", "units": 1, "routes": [["owner"]]}],
            "available": [{"id": "policy", "units": 1, "routes": [["policy"]]}],
        }
        self.development_pin = _write(self.development, baseline)

    def freeze(self, case):
        future = _write(self.fresh, case)
        return diagnostic_transfer.freeze(self.state, self.development, self.development_pin, future)["plan_receipt"]

    def test_representative_screen_reduces_full_evaluations_with_matched_quality(self):
        plan = self.freeze(_model())
        proposal = diagnostic_transfer.propose(self.state, plan, self.fresh)["proposal_receipt"]
        verdict = diagnostic_transfer.verify(self.state, plan, self.fresh, proposal)
        self.assertEqual(verdict["disposition"], "reviewed-research-improvement")
        self.assertEqual((verdict["baseline_evaluations"], verdict["proposed_evaluations"]), (4, 2))
        self.assertTrue(verdict["cases"][0]["matched_quality"])
        self.assertEqual(verdict["cases"][0]["equivalent_probes"],
                         {"inverted-route": "current-route", "redundant-route": "current-route"})
        self.assertFalse(verdict["approval_authority"])
        self.assertFalse(verdict["production_authority"])
        self.assertEqual(diagnostic_transfer.verify(self.state, plan, self.fresh, proposal), verdict)

    def test_unchanged_portfolio_retains_negative_and_refuses_changed_inputs(self):
        plan = self.freeze(_model(equivalent=False))
        proposal = diagnostic_transfer.propose(self.state, plan, self.fresh)
        self.assertEqual(diagnostic_transfer.verify(self.state, plan, self.fresh,
                                                   proposal["proposal_receipt"])["disposition"], "no-improvement")
        tampered = deepcopy(proposal)
        tampered.pop("proposal_receipt")
        tampered["production_authority"] = True
        receipt = retain(self.state / "diagnostic-transfer-proposals", tampered)
        with self.assertRaisesRegex(ValueError, "committed advisory trial"):
            diagnostic_transfer.verify(self.state, plan, self.fresh, receipt)
        _write(self.fresh, _model())
        with self.assertRaisesRegex(ValueError, "expected pin"):
            diagnostic_transfer.propose(self.state, plan, self.fresh)

    def test_a_relabeling_does_not_establish_freshness(self):
        self.development_pin = _write(self.development, _model())
        copied = _model()
        copied["id"] = "renamed-checkpoint"
        copied["domains"].reverse()
        copied["installed"].reverse()
        for number, probe in enumerate(copied["available"]):
            probe["id"] = f"renamed-{number}"
        plan = self.freeze(copied)
        with self.assertRaisesRegex(ValueError, "reuses a case identity or observable workload profile"):
            diagnostic_transfer.propose(self.state, plan, self.fresh)
