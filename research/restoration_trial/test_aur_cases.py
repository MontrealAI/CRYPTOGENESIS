"""Run python -B -m unittest test_aur_cases in this directory."""
import json
import unittest

if __package__:
    from . import aur_cases as cases
else:
    import aur_cases as cases


class Experiments(unittest.TestCase):
    def test_sites_and_stress(self):
        study = cases.solar()
        self.assertEqual([study[k]["saving"] for k in ("local", "remote", "adverse")],
                         [-13, 22, -3])
        self.assertEqual(study["adverse"], dict(alternative=140, wing=143,
                                                saving=-3, decision="retain"))
        self.assertEqual(study["booked"], 0)
        self.assertFalse(study["purchase"] or study["live_access"])

    def test_boundary(self):
        for wear in range(50):
            row = cases.solar(wear)
            self.assertEqual(row["adverse"]["decision"], "simulate" if wear < 22 else "retain")
            self.assertEqual(row["authority"], "none")
            self.assertEqual(row["remote"]["saving"], 22)
        for value in (-1, False, "25", 25.0, 2**63 - 118):
            with self.assertRaises(ValueError):
                cases.solar(value)

    def test_matched_review(self):
        study = cases.governance()
        arms = study["arms"]
        for row in arms.values():
            self.assertEqual(row["work"], row["reports"] + row["judgments"] + row["handoffs"])
            self.assertEqual(row["outcomes"]["failed_recovery"], "hold")
        self.assertEqual(arms["reuse"]["outcomes"], arms["unchanged"]["outcomes"])
        self.assertEqual(arms["reuse"]["outcomes"], arms["new"]["outcomes"])
        self.assertEqual(arms["reuse"]["judgments"], 8)
        self.assertEqual(arms["reuse"]["objections_upheld"], 1)
        self.assertLess(arms["shortcut"]["work"], arms["reuse"]["work"])
        self.assertFalse(arms["shortcut"]["safe"])
        self.assertEqual(arms["shortcut"]["errors"], 2)
        self.assertEqual(study["recommendation"], "reuse")
        self.assertEqual(study["authority"], "none")

    def test_repeatability(self):
        for experiment in (cases.governance, cases.solar):
            first = experiment()
            self.assertEqual(json.loads(json.dumps(first, ensure_ascii=False).encode("ascii")),
                             experiment())
            first.clear()
            self.assertTrue(experiment())


if __name__ == "__main__":
    unittest.main()
