"""Run new tests with only the isolated installed product on the import path."""
from argparse import ArgumentParser
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from qualification.validation_transcendence import require

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import useful_regression

if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("wheel", type=Path)
    cli.add_argument("--sha256", required=True)
    args = cli.parse_args()
    useful_regression.check(args.wheel, args.sha256)
    with TemporaryDirectory() as tmp:
        for name in ("scripts","tests"):
            (Path(tmp)/name).symlink_to(HERE.parents[1]/name, target_is_directory=True)
        sys.path.insert(0,tmp)
        suite = unittest.defaultTestLoader.loadTestsFromNames(["tests.test_repeat_cost","tests.test_repeat_receipts"])
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        require(result.testsRun == 8 and result.wasSuccessful() and not result.skipped, "missing regression")
    useful_regression.check(args.wheel, args.sha256)
