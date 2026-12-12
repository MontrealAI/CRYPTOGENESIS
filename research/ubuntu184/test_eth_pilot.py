"""No nodes, keys, external calls or scored data."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import eth_pilot as pilot
from ladder import schedule, NS


class TestPilot(unittest.TestCase):
    def test_w1_generation(self):
        if not (pilot.W1/"eth_net.py").is_file():
            self.skipTest("place this package beside W1 for generation check")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gen, gate, pins = pilot.stage(root, pilot.W1)
            self.assertEqual(pins, {
                "eth_net.py": "d016c99deb369a1a78627d13d3c30216111d4db9c30cff2a3fa07c77ec1b4df6",
                "eth_gate.py": "06fb0eba1081a71263fcfeaf5311d67693a05eb2b94f615cd68f5eecec750ed0"})
            self.assertIn("COUNT = 7", (gen/"eth_net.py").read_text())
            self.assertTrue(callable(gate.checkpoint))

    def test_inputs(self):
        for workload in ("payment", "job", "refund"):
            rows = schedule(workload, 1, pilot=True)
            self.assertEqual(pilot.validate(rows, 64*NS), workload != "payment")
            with self.assertRaises(ValueError):
                pilot.validate(rows, 1)
            with self.assertRaises(ValueError):
                pilot.validate(rows + rows, 64*NS)
            rows[0]["final_ns"] = 99
            with self.assertRaises(ValueError):
                pilot.validate(rows, 64*NS)
        rows = schedule("payment", 1, pilot=True)
        rows[1]["due_ns"] = 3*NS
        with self.assertRaises(ValueError):
            pilot.validate(rows, 64*NS)

    def test_open_loop_with_all_receipts_delayed(self):
        rows = schedule("payment", 1, pilot=True)
        now, accepted, phases = [NS], [], []
        release = threading.Event()

        def phase(name):
            phases.append((name, now[0]))
            if name == "drain":
                self.assertEqual(accepted, [r["id"] for r in rows])
                release.set()

        def finish(row, zero):
            self.assertTrue(release.wait(2))
            row["included_ns"] = now[0]-zero

        with patch("eth_pilot.time.monotonic_ns", side_effect=lambda: now[0]), patch(
                "eth_pilot.pause_until", side_effect=lambda x: now.__setitem__(0, x)):
            zero, deadline = pilot.schedule(rows, 64*NS, phase, lambda row: accepted.append(row["id"]),
                                            finish, lambda: None)
        self.assertEqual(deadline-zero, 364*NS)
        self.assertEqual(phases, [("service", NS), ("drain", 65*NS)])
        self.assertTrue(all(r["included_ns"] == 64*NS and r["sent_ns"] == r["due_ns"] for r in rows))

    def test_reject_nonprivate_network_before_access(self):
        with patch("socket.if_nameindex", return_value=[(1, "lo"), (2, "eth0")]):
            with self.assertRaisesRegex(ValueError, "loopback only"):
                pilot.run(None, None, [], 0, None)

    def test_duplicate_partial_and_refund(self):
        row = dict(kind="refund", txs=["a", "b"], heights=[3, 4])
        self.assertEqual(pilot.expected_actions([row]), {"a": 3, "b": 4})
        for rows in ([row, row], [dict(row, kind="paid")], [dict(row, txs=["a", "a"])],
                     [dict(row, heights=[0, 4])]):
            with self.assertRaises(ValueError):
                pilot.expected_actions(rows)


if __name__ == "__main__":
    unittest.main()
