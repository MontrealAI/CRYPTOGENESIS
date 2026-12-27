"""Deterministic lifecycle classification tests. These traces are synthetic."""
import unittest

from browser_gate import assess


TRACE = """2026-01-01T00:00:00.000Z pw:browser <launched> pid=42
2026-01-01T00:00:01.000Z pw:browser [pid=42] <gracefully close start>
2026-01-01T00:00:02.000Z pw:browser [pid=42] <process did exit: exitCode=0, signal=null>
2026-01-01T00:00:03.000Z pw:browser [pid=42] <gracefully close end>
"""


class BrowserGateTests(unittest.TestCase):
    def test_one_clean_lifetime(self):
        self.assertTrue(assess(0, TRACE)["passed"])

    def test_successful_python_cannot_hide_browser_signal(self):
        for signal in ("SIGTRAP", "SIGKILL", "SIGABRT"):
            with self.subTest(signal=signal):
                output = TRACE.replace("exitCode=0, signal=null", "exitCode=null, signal=" + signal)
                self.assertFalse(assess(0, output)["passed"])

    def test_browser_exit_cannot_hide_driver_failure(self):
        self.assertFalse(assess(1, TRACE)["passed"])
        self.assertFalse(assess(-9, TRACE)["passed"])

    def test_fault_or_nonzero_browser_exit(self):
        self.assertFalse(assess(0, TRACE.replace("exitCode=0", "exitCode=1"))["passed"])
        for fault in ("GPU process exited unexpectedly", "FATAL:", "Target crashed", "Page crashed"):
            with self.subTest(fault=fault):
                self.assertFalse(assess(0, fault + "\n" + TRACE)["passed"])

    def test_unknown_ambiguous_or_incomplete_lifetime(self):
        records = TRACE.splitlines()
        for broken in ("", TRACE + TRACE, TRACE.replace("pid=42", "pid=43", 1),
                       TRACE.replace("signal=null", "signal=unknown"),
                       "\n".join(reversed(records)), TRACE + "pw:browser <process did exit: unknown>",
                       *("\n".join(records[:i] + records[i+1:]) for i in range(len(records)))):
            with self.subTest(broken=broken):
                self.assertFalse(assess(0, broken)["passed"])


if __name__ == "__main__":
    unittest.main()
