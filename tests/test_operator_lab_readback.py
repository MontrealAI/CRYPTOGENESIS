"""TEST evidence invariants. No dispatch or admission."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts.scale_test import operator_replay as replay
from qualification import operator_sync_lab as lab

PATH = Path(replay.__file__).parent


def receipt(name):
    return json.loads((PATH / "receipts" / (name + ".json")).read_bytes())


class OperatorLabTests(TestCase):
    def test_scope_and_checksums(self):
        for name, expected in {
            "operator-comparison": "ca712446cf7600cdfd4c54abd3077d0241b3966a542c510f3c33372ef3336074",
            "operator-replay": "443ea5076983ea5c507bf5c617c15e8edd8756601829f839bb953a3bcbf28322",
            "two-seat-fault": "5dfa2315f37937c07a1c3485ba232333957c6051da33bd18117d6de4ee0d15b5",
            "two-seat-verified-duties": "73b8a129f0e702dff6cdb9a7670a79a3c045d85559a14b4c4a4d506223b5f0c4",
        }.items():
            self.assertEqual(replay.digest(PATH / "receipts" / (name + ".json")), expected)
            if name != "two-seat-verified-duties":
                row = receipt(name)
                self.assertEqual((row["source"], row["tree"]), (replay.LAB, replay.TREE))
                self.assertEqual(row["qualifying_trials"], 0)
                if "script_sha256" in row:
                    self.assertEqual(row["script_sha256"], replay.digest(PATH / (name.replace("-", "_") + ".py")))

    def test_same_work_and_no_promotional_credit(self):
        data = receipt("operator-comparison")
        self.assertIs(data["promotion_authorized"], False)
        for mode in ("direct", "shared"):
            row = data[mode]
            self.assertEqual((row["verified_duties"], row["included_duties"]), (98, 78))
            self.assertEqual((row["performers"], row["certificate_included"]), (9, 9))
            self.assertEqual((row["replay_height"], row["costs"]["kernel_oom_kills"]), (41, 0))
            self.assertEqual(row["costs"]["duty_resource_cost"]["operators"]["processes"], 9)
        self.assertTrue(data["shared"]["service_installs"] > 0)
        self.assertGreater(data["shared"]["costs"]["cpu_seconds"], data["direct"]["costs"]["cpu_seconds"])

    def test_identical_signed_work(self):
        rows = receipt("operator-replay")["rows"]
        self.assertEqual([r["mode"] for r in rows], ["direct", "shared", "shared", "direct"])
        self.assertEqual(len({r["signed_trace_sha256"] for r in rows}), 1)
        self.assertEqual([r["subscriber_verifications"] for r in rows], [164] * 4)
        self.assertEqual([r["additional_service_verifications"] for r in rows], [0, 41, 41, 0])

    def test_missing_stale_or_torn_packet_misses(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIsNone(lab.cached(root, {"height": 1}))
            slot = lab.slot(root, 1)
            slot.write_bytes(b'{"anchor":')
            self.assertIsNone(lab.cached(root, {"height": 1}))
            slot.write_bytes(b'{"anchor":{"height":1,"parent":"A"},"seal":{}}')
            for scope in ({"height": 3, "parent": "A"}, {"height": 1, "parent": "B"}):
                self.assertIsNone(lab.cached(root, scope))

    def test_fallback_and_separate_quorum_hold(self):
        row, audit = receipt("two-seat-fault"), receipt("two-seat-verified-duties")
        self.assertEqual(audit["checkpoint"], row["keyless_checkpoint"])
        self.assertEqual(audit["observed_heights"], [21, 22])
        self.assertTrue(row["same_processes_through_vote"] and row["service_loss_pass"])
        self.assertEqual(row["service_lost_at_tip"], 19)
        targets = set(row["targets"])
        self.assertEqual(len(targets), 2)
        self.assertTrue(targets.isdisjoint(row["controls"]))
        for h in ("17", "18", "19"):
            self.assertEqual(set(row["cached_before_loss"][h]), targets)
        for target in targets:
            self.assertGreater(row["handoff_h20_fallback"][target]["discovery_bytes"], 0)
        for decision in row["decisions"]:
            self.assertEqual(decision["performed"], audit["duty_identities"]["performed"])
            self.assertEqual(len(decision["performed"]), 5)
            self.assertEqual(len(decision["included"]), 4)
            self.assertEqual(set(decision["target_outboxes"]), targets)
        hold = row["below_quorum"]
        self.assertEqual((hold["available"], row["quorum"]), (3, 4))
        self.assertEqual(hold["height_before"], hold["height_after"])
        self.assertGreaterEqual(hold["elapsed_ms"], 2000)
