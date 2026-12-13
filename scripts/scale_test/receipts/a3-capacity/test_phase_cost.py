"""Run with python -IB test_phase_cost.py. No validator, network or keys."""
from pathlib import Path
import sys
import unittest
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
from phase_cost import analyze, span


def process(cpu, tick=1):
    return dict(cpu_seconds_to_date=cpu, start_ticks=tick)


class TestTrace(unittest.TestCase):
    def setUp(self):
        self.frames = [(0,{1:process(1),2:process(2),3:process(3)}),
                       (1000,{1:process(1.25),2:process(2.5),3:process(3.75)})]
        self.roles = {"a":1, "b":2, "c":3}

    def read(self):
        return span(self.frames, self.roles, {"a"}, {"a","b"})

    def test_separate_return_and_standby(self):
        v = self.read()
        self.assertEqual(v["sampled_worker_cpu_ms"],dict(restarting=250,other_committee=500,outside=750))
        self.assertEqual(v["restarting_lifetime_cpu_ms_at_last"],[1250])
        self.assertEqual(v["outside_mean_cores"],0.75)

    def test_generation_reuse(self):
        self.frames[1][1][1] = process(1.25,2)
        self.assertRaises(ValueError,self.read)

    def test_missing_worker(self):
        del self.frames[1][1][3]
        self.assertRaises(ValueError,self.read)

    def test_pid_alias(self):
        self.roles["b"] = 1
        self.assertRaises(ValueError,self.read)

    def test_counter_reset(self):
        self.frames[1][1][2] = process(0)
        self.assertRaises(ValueError,self.read)

    def test_clock_order(self):
        self.frames.reverse()
        self.assertRaises(ValueError,self.read)

    def test_wrong_inventory(self):
        with TemporaryDirectory() as d:
            (Path(d)/"inventory.json").write_bytes(b"{}")
            self.assertRaises(ValueError,analyze,Path(d))


if __name__ == "__main__":
    unittest.main()
