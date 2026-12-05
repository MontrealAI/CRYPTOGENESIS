import json
import unittest

from qualification import calibration_inheritance as inh, successor_observations as obs
from qualification.calibration_inheritance_study import decision


def approved(sources, revision, previous=None):
    contents = obs.canonical({"schema": inh.CATALOG, "scope": "read-only engineering observations",
                              "revision": revision, "previous_catalog": previous,
                              "sources": {name: obs.digest(data) for name, data in sources.items()}})
    return contents, obs.digest(contents)


class CalibrationInheritanceTests(unittest.TestCase):
    def setUp(self):
        self.old_raw = {"unchanged": b'{"nonce":0}', "changes": b'{"height":107}', "retired": b'{"legacy":true}'}
        catalog, self.earlier_pin = approved(self.old_raw, "old")
        self.before, self.old, _ = inh.rollover(catalog, self.earlier_pin, self.old_raw)
        self.old_pin = obs.digest(self.before)
        self.new_raw = {"unchanged": self.old_raw["unchanged"], "changes": b'{"height":123}'}
        self.catalog, self.new_pin = approved(self.new_raw, "new", self.earlier_pin)
        self.previous = {"previous": self.before, "previous_pin": self.old_pin, "retained": self.old}

    def success(self):
        return inh.rollover(self.catalog, self.new_pin, {"changes": self.new_raw["changes"]}, **self.previous)

    def test_inherited_and_full_rebuild_are_identical(self):
        state, _, work = self.success()
        full, _, _ = inh.rollover(self.catalog, self.new_pin, self.new_raw,
                                  previous=self.before, previous_pin=self.old_pin)
        self.assertEqual(state, full)
        self.assertEqual(work["reused"], ["unchanged"])
        self.assertEqual(work["retired"], ["retired"])
        self.assertEqual(work["source_bytes_recalibrated"], len(self.new_raw["changes"]))

    def test_stale_response_and_removed_source_are_refused(self):
        state, active, _ = self.success()
        queries = [("changes", "/height"), ("unchanged", "/nonce")]
        old_response = inh.response(queries, self.old, self.old_pin)
        with self.assertRaises(ValueError):
            inh.verify_response(old_response, queries, state, obs.digest(state), self.catalog, self.new_pin)
        packet = inh.response(queries, active, obs.digest(state))
        self.assertEqual(inh.verify_response(packet, queries, state, obs.digest(state), self.catalog, self.new_pin),
                         {("changes", "/height"): ["scalar", 123], ("unchanged", "/nonce"): ["scalar", 0]})
        with self.assertRaises(ValueError):
            inh.verify_response(packet, [*queries, ("retired", "/legacy")], state, obs.digest(state),
                                self.catalog, self.new_pin)

    def test_changed_source_requires_raw_recalibration_and_correct_parent(self):
        with self.assertRaisesRegex(ValueError, "fresh calibration data"):
            inh.rollover(self.catalog, self.new_pin, {}, **self.previous)
        wrong_parent, wrong_pin = approved(self.new_raw, "new", "a" * 64)
        with self.assertRaisesRegex(ValueError, "predecessor"):
            inh.rollover(wrong_parent, wrong_pin, self.new_raw, **self.previous)
        with self.assertRaisesRegex(ValueError, "independently selected"):
            inh.rollover(self.catalog, "0" * 64, self.new_raw, **self.previous)

    def test_retained_rows_and_receipt_are_verified_on_restore(self):
        record = inh.snapshot(self.before, self.old_pin)["sources"]["unchanged"]
        cap = self.old["unchanged"]
        restored = inh.Capability.restore(cap.retained(), "unchanged", record)
        self.assertEqual(restored.record("unchanged", record["source_sha256"]), record)
        corrupted = json.loads(cap.retained())
        corrupted["rows"][-1][-1] = 72
        with self.assertRaisesRegex(ValueError, "retained rows differ"):
            inh.Capability.restore(obs.canonical(corrupted), "unchanged", record)

    def test_cross_source_typed_joins(self):
        case = {"id": "typed-join", "check": {"op": "equal", "left": ["one", "/n"], "right": ["two", "/n"]}}
        left = ("one", "/n")
        right = ("two", "/n")
        self.assertFalse(decision(case, {left: ["scalar", 0], right: ["scalar", False]}))
        self.assertTrue(decision(case, {left: ["scalar", 0], right: ["scalar", 0]}))
        self.assertIsNone(decision(case, {left: ["scalar", 0], right: None}))
