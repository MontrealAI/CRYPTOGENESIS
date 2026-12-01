"""Keep exact outage and repair semantics tied to independent replay."""

from copy import deepcopy
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis.codec import loads
from cryptogenesis.readiness_review import SCHEMA, parse_case, read_case, verify
from qualification.correlated_readiness import construct, specialist


PILOT = Path(__file__).resolve().parents[1] / "qualification" / "emergence_readiness_pilot.json"


class CorrelatedReadinessTest(unittest.TestCase):
    def test_published_single_domain_gate_can_miss_every_minimal_outage(self):
        raw = loads(PILOT.read_bytes())
        case = parse_case(raw)
        output, counters = construct(case)
        self.assertEqual(output, specialist(case)[0])
        self.assertTrue(verify(case, output)["verified"])
        self.assertEqual(len(output["baseline_minimal_outages"]), 6)
        self.assertTrue(all(len(row["failed"]) == 2 for row in output["baseline_minimal_outages"]))
        self.assertEqual(output["repair"]["cost"], 22)
        self.assertEqual(counters["baseline_scenarios"], 22)
        self.assertEqual(construct(parse_case({**raw, "fault_limit": 1}))[0],
                         {"baseline_minimal_outages": [], "repair": {"options": [], "cost": 0}})

    def test_exact_maximal_frontier_keeps_multiple_options_to_same_role_distinct_from_seats(self):
        raw = {
            "schema": SCHEMA, "domains": ["a", "b", "c", "d"], "fault_limit": 1,
            "roles": {"validator-a": [["a"]], "validator-b": [["a"]]},
            "requirements": {"finality": {"roles": ["validator-a", "validator-b"], "minimum": 2}},
            "options": {
                "spare-a-one": {"role": "validator-a", "route": ["b"], "cost": 1},
                "spare-a-two": {"role": "validator-a", "route": ["c"], "cost": 1},
                "spare-b": {"role": "validator-b", "route": ["d"], "cost": 3},
            }, "budget": 3,
        }
        case = parse_case(raw)
        result, _counters = construct(case)
        self.assertIsNone(result["repair"])
        self.assertTrue(verify(case, result)["verified"])
        forged = {**result, "repair": {"options": ["spare-a-one", "spare-a-two"], "cost": 2}}
        with self.assertRaisesRegex(ValueError, "independent exhaustive replay"):
            verify(case, forged)
        changed = parse_case({**raw, "budget": 5})
        repaired, _cost = construct(changed)
        self.assertEqual(repaired["repair"], {"options": ["spare-a-one", "spare-b"], "cost": 4})
        self.assertTrue(verify(changed, repaired)["verified"])

    def test_seeded_small_models_match_independent_complete_enumeration(self):
        rng = Random(4501)
        names, roles = ["a", "b", "c", "d"], ["role-a", "role-b", "role-c"]
        for number in range(100):
            task = {
                "schema": SCHEMA, "domains": names, "fault_limit": rng.randrange(4), "budget": rng.randrange(11),
                "roles": {role: [rng.sample(names, rng.randint(1, 3)) for _ in range(rng.randint(1, 3))]
                          for role in roles},
                "requirements": {"available": {"roles": roles, "minimum": rng.randint(1, 3)},
                                 "extra": {"roles": roles[:2], "minimum": rng.randint(1, 2)}},
                "options": {f"option-{index}": {"role": rng.choice(roles), "route": rng.sample(names, rng.randint(1, 3)),
                                                "cost": rng.randint(1, 4)} for index in range(rng.randint(0, 6))},
            }
            with self.subTest(case=number):
                case = parse_case(task)
                observed, _cost = construct(case)
                self.assertEqual(observed, specialist(case)[0])
                self.assertTrue(verify(case, observed)["verified"])

    def test_boundary_rejects_target_injection_and_wrong_input_pin(self):
        good = loads(PILOT.read_bytes())
        for configuration in (
            {**good, "authority": "mainnet"},
            {**good, "budget": True},
            {**good, "domains": ["duplicate", "duplicate"]},
        ):
            with self.assertRaises(ValueError):
                parse_case(configuration)
        altered = deepcopy(good)
        altered["options"]["alternate-pin-east"]["route"] = ["foreign-provider"]
        with self.assertRaisesRegex(ValueError, "undeclared domain"):
            parse_case(altered)
        with TemporaryDirectory() as directory:
            private = Path(directory) / "input.json"
            private.write_bytes(PILOT.read_bytes())
            with self.assertRaisesRegex(ValueError, "independently supplied SHA-256"):
                read_case(private, "0" * 64)


if __name__ == "__main__":
    unittest.main()
