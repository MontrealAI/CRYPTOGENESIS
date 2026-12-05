from copy import deepcopy
import unittest

from qualification import successor_observations as obs
from qualification import successor_observation_study as study


class CalibratedObservations(unittest.TestCase):
    def setUp(self):
        self.raw = {"alpha": b'{"a/b":[0,false],"x":7}', "omega": b'{"done":true}'}
        self.pins = {name: obs.digest(data) for name, data in self.raw.items()}
        self.index = obs.Index.compile(self.raw, self.pins)
        self.receipt = obs.calibrate(self.index, self.raw, self.pins)
        self.pin = obs.digest(self.receipt)

    def test_typed_values_absence_and_escaped_paths(self):
        queries = (("alpha", "/a~1b/0"), ("alpha", "/a~1b/1"), ("alpha", "/zz"), ("omega", "/a"))
        result = obs.verify(self.index.prove(queries), queries, self.receipt, self.pin)
        self.assertIs(result[queries[0]][1], 0)
        self.assertIs(result[queries[1]][1], False)
        self.assertIsNone(result[queries[2]])
        self.assertIsNone(result[queries[3]])

    def test_tampered_retargeted_and_overbroad_proofs_fail(self):
        key = (("alpha", "/x"),)
        proof = self.index.prove(key)
        tampered = deepcopy(proof)
        tampered["entries"][0][1][-1] = 8
        extra = deepcopy(proof)
        extra["siblings"].append(None)
        for candidate, request in ((tampered, key), (extra, key), (proof, (("alpha", "/a~1b/0"),))):
            with self.assertRaises(ValueError):
                obs.verify(candidate, request, self.receipt, self.pin)

    def test_calibration_rejects_source_change_and_selective_omission(self):
        with self.assertRaises(ValueError):
            obs.calibrate(self.index, {**self.raw, "alpha": b'{"x":9}'}, self.pins)
        self.index.rows.pop()
        with self.assertRaises(ValueError):
            obs.calibrate(self.index, self.raw, self.pins)
        with self.assertRaises(ValueError):
            obs.authenticated_receipt(self.receipt, "0" * 64)

    def test_joint_construction_preserves_exact_selection_and_single_charge(self):
        shared = ("alpha", "/x")
        distinct = ("omega", "/done")
        cases = {"one": frozenset([shared]), "two": frozenset([shared]), "three": frozenset([distinct])}
        def quote(keys):
            return b"x" * (4 * len(keys))
        exact = study.choose(cases, quote, 4, "exhaustive")
        actual = study.choose(cases, quote, 4, "compiled")
        self.assertEqual(exact["selected"], ["one", "two"])
        self.assertEqual(actual["selected"], exact["selected"])
        self.assertEqual(actual["bytes"], 4)
        self.assertLess(actual["states_considered"], exact["states_considered"])

    def test_full_and_selective_delivery_agree(self):
        keys = (("alpha", "/x"), ("omega", "/done"))
        wire = study.wire_message(("alpha",), self.raw, self.index.prove(keys[1:]))
        self.assertEqual(study.decode(wire, keys, self.pins, self.receipt, self.pin),
                         study.direct(keys, self.raw, self.pins))
