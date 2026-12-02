import unittest

from cryptogenesis.sovereign_pq import LabError
from qualification.frontier_math_scope import mldsa_like_minimum_degree


class FrontierMathScopeTest(unittest.TestCase):
    def test_requires_the_reviewed_namespace_and_degree(self):
        scoped = (
            "namespace MLDSALike\n"
            "def KeyRecoveryInFamiliesTheorem : Prop :=\n"
            "  ∀ n ≥ 2 ^ 30, True\n"
            "end MLDSALike\n"
        )
        self.assertEqual(mldsa_like_minimum_degree(scoped), 1 << 30)
        for changed in (scoped.replace("MLDSALike", "Unrelated"), scoped.replace("^ 30", "^ 8")):
            with self.subTest(source=changed), self.assertRaises(LabError):
                mldsa_like_minimum_degree(changed)
