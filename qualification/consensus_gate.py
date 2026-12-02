"""Require actual SSH four- and seven-validator tests and standby recovery."""

import sys
import unittest


def main():
    suite = unittest.defaultTestLoader.loadTestsFromNames(
        ("tests.test_multihost", "tests.test_continuation")
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.skipped:
        print("Incomplete consensus qualification:", result.skipped, file=sys.stderr)
    return 0 if result.wasSuccessful() and not result.skipped else 1


if __name__ == "__main__":
    raise SystemExit(main())
