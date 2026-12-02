"""Spawned validator workers load the qualification entry module as __mp_main__."""

from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


class QualificationEntrypointTests(unittest.TestCase):
    def test_loading_in_validator_worker_does_not_start_test_runner(self):
        entry = Path(__file__).resolve().parents[1] / "qualification" / "consensus_gate.py"
        with patch.object(unittest.TextTestRunner, "run", side_effect=AssertionError("nested test runner")):
            runpy.run_path(str(entry), run_name="__mp_main__")
