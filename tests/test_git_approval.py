import unittest

from cryptogenesis import git_approval


class GitApprovalTest(unittest.TestCase):
    def test_signed_release_with_retirement(self):
        evidence = git_approval.exercise()
        self.assertTrue(evidence["passed"], evidence["checks"])
        self.assertNotEqual(evidence["commit"], evidence["alternate_commit"])
        self.assertEqual(evidence["final_epoch"], 1)
        self.assertEqual(len(evidence["checks"]), 7)


if __name__ == "__main__":
    unittest.main()
