"""Require actual SSH 4/7 transport tests and automatic continuation tests."""
import sys
import unittest

suite = unittest.defaultTestLoader.loadTestsFromNames(("tests.test_multihost", "tests.test_continuation"))
result = unittest.TextTestRunner(verbosity=2).run(suite)
if result.skipped:
    print("Incomplete consensus qualification:", result.skipped, file=sys.stderr)
sys.exit(0 if result.wasSuccessful() and not result.skipped else 1)
