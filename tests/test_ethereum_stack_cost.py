"""Keep the shared sync stack separate from signer clients in a single epoch."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from scripts.scale_test.ethereum_stack_cost import PINS, audit, split


def samples():
    return [
        {"beacon": [{"node": 0, "head_slot": slot, "syncing": False}],
         "process_resources": {
             name: {"pid": i + 10, "cpu_s": (i + 1) * slot / 10, "write_bytes": slot * 4096, "pss_kib": pss}
             for i, (name, pss) in enumerate(zip(["bn-0", "el-0", "vc-0", "vc-1"], memory, strict=True))}}
        for slot, memory in enumerate(([55, 45, 2, 2], [30, 60, 18, 20], [10, 20, 29, 31]), 8)
    ]


class StackCosts(TestCase):
    def test_attribution_is_simultaneous(self):
        costs = split(samples(), 8, 10, 1, 2)
        self.assertEqual(costs["combined_peak_slot"], 9)
        self.assertEqual(costs["beacon_and_execution"]["pss_kib_at_combined_peak"], 90)
        self.assertEqual(costs["validator_clients"]["pss_kib_at_combined_peak"], 38)
        self.assertEqual(costs["all_clients"]["pss_kib_at_combined_peak"], 128)
        self.assertEqual(costs["all_clients"]["cpu_seconds"], 2)
        self.assertEqual(costs["all_clients"]["sampled_write_bytes_delta"], 32768)

    def test_reject_incomplete_frames_restart_and_counter_resets(self):
        for key, value in (("pid", 10), ("pid", 98), ("cpu_s", 0), ("write_bytes", -1),
                           ("pss_kib", None), ("cpu_s", float("nan"))):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                rows = samples()
                rows[1]["process_resources"]["vc-0"][key] = value
                split(rows, 8, 10, 1, 2)
        for rows in [samples()[:-1], samples()[::2], samples() + samples()]:
            with self.assertRaises(ValueError):
                split(rows, 8, 10, 1, 2)

    def test_check_archive_binary_pins_and_summary(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "control.zip"
            for altered in ["none", "binary", "summary", "plan", "archive"]:
                plan = b'{"signers":2,"beacon_execution_pairs":1}'
                steady = {"start_slots": [8], "end_slots": [10], "signer_identities_active": 2,
                          "peak_pss_kib": 128, "child_cpu_s": 2 if altered != "summary" else 5,
                          "loopback_rx_bytes": 200}
                summary = {"resources": {"steady": steady}, "duties": {"included_attester_duties": 2},
                           "plan_sha256": sha256(plan).hexdigest()}
                with ZipFile(path, "w") as packet:
                    packet.writestr("fault-plan.json", plan + (b" " if altered == "plan" else b""))
                    packet.writestr("evaluation.json", json.dumps(summary))
                    packet.writestr("binary-sha256.txt", ("x" if altered == "binary" else "")
                                    + "".join(f"{value}  {name}\n" for name, value in PINS.items()))
                    packet.writestr("public-slot-observations.jsonl", "\n".join(map(json.dumps, samples())))
                digest = sha256(path.read_bytes()).hexdigest()
                if altered == "none":
                    self.assertEqual(audit(path, digest)["steady"], split(samples(), 8, 10, 1, 2))
                else:
                    with self.subTest(altered=altered), self.assertRaises(ValueError):
                        audit(path, digest if altered != "archive" else "0" * 64)
