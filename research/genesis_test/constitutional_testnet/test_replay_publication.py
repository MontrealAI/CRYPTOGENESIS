"""Offline checks for runtime provenance and durable publication. No real identity."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import native_ipfs
import replay_fixture as replay


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.runtime = self.root/"kit"
        self.runtime.mkdir()
        self.code = self.runtime/"worker.py"
        self.code.write_bytes(b"reviewed")
        self.manifest = self.runtime/"manifest.json"
        self.manifest.write_text(json.dumps(dict(authorization="NONE",
            files={"worker.py": sha256(b"reviewed").hexdigest()})))
        self.trusted = native_ipfs.sha(self.manifest)
        self.dest = self.root/"copy"

    def test_preflight_precedes_output_and_child(self):
        options = SimpleNamespace(timeout=1, cpu_seconds=1, memory_mib=1, max_bytes=1, max_blocks=1,
                                  runtime=self.runtime, output=self.dest)
        with patch.object(native_ipfs, "replay") as child, self.assertRaises(ValueError):
            native_ipfs.run(options)
        child.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_private_snapshot_cannot_change_with_original(self):
        with patch.object(replay, "RUNTIME", self.trusted):
            copied = replay.copy_runtime(self.runtime, self.dest)
        self.code.write_bytes(b"modified")
        self.assertEqual((copied/"worker.py").read_bytes(), b"reviewed")

    def test_changed_and_unlisted_files_refused(self):
        with patch.object(replay, "RUNTIME", self.trusted):
            extra = self.runtime/"extra.py"
            extra.touch()
            with self.assertRaises(ValueError):
                replay.copy_runtime(self.runtime, self.dest)
            extra.unlink()
            self.code.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                replay.copy_runtime(self.runtime, self.root/"other")
            self.code.unlink()
            with self.assertRaises(ValueError):
                replay.copy_runtime(self.runtime, self.root/"missing")

    def test_sync_both_parents_after_move(self):
        first = self.root/"tmp"
        (first/"verified").mkdir(parents=True)
        self.dest.mkdir()
        paths = []
        def synced(path):
            self.assertTrue((self.dest/"verified").is_dir())
            paths.append(path)
        with patch.object(replay, "sync_directory", side_effect=synced):
            replay.publish(first, self.dest)
        self.assertEqual(paths, [first, self.dest, self.root])
        (first/"verified").mkdir()
        with self.assertRaisesRegex(ValueError, "occupied"):
            replay.publish(first, self.dest)

    def test_evidence_label_independent_of_seal_validity(self):
        full = (3,4,5,6)
        (self.root/"header.json").write_text("{}")
        for h in range(1,7):
            (self.root/f"{h:08d}.json").write_text('{"seal":{}}')
        for incomplete in [(), (3,4,6)]:
            with patch.object(replay, "review_prefix", return_value=incomplete):
                old = replay.verified_reviews(self.root, replay.FIXTURE)
                self.assertTrue(old["historical_only"])
                self.assertFalse(old["matches"])
                for pin in (replay.REVIEWED_FIXTURE, "a"*64):
                    with self.assertRaisesRegex(ValueError, "enrolled instrument"):
                        replay.verified_reviews(self.root, pin)
        with patch.object(replay, "review_prefix", return_value=full):
            self.assertTrue(replay.verified_reviews(self.root, "b"*64)["matches"])

    @staticmethod
    def report(n=20):
        # Independent counts for the two measured histories.
        original, direct, sqlite, transfers = {20: (14, 6, 4, 9), 700: (282, 418, 416, 689)}[n]
        pins = dict(chain="chain", height=n, state="root", tip="tip", bytes=10, sha256="a"*64,
                    receipt="b"*64, origin="origin", trust="c"*64)
        result = dict(pins, authorization="NONE", full_rounds=True, supply_atoms=10**18,
                      transfers=transfers, handovers=2, checkpoints=8, sqlite=sqlite,
                      formats={"cryptogenesis.governed-live-seal.v2": original,
                               "cryptogenesis.valueless-direct-quorum-seal.v1": direct},
                      receipt=dict(state="verified", id=pins["receipt"], height=1, chain_id=pins["chain"]))
        return pins, result

    def test_exact_evolution_counts_and_receipt(self):
        for height in (20, 700):
            pins, result = self.report(height)
            replay.check_report(pins, result)
            for key, value in (("sqlite", 0), ("checkpoints", 7), ("handovers", 1), ("formats", {}),
                               ("transfers", height-10), ("supply_atoms", 10**18-1), ("full_rounds", 1),
                               ("authorization", "UNEXPECTED"), ("state", "wrong")):
                with self.subTest(height=height, key=key), self.assertRaises(ValueError):
                    replay.check_report(pins, dict(result, **{key: value}))
            for key, value in (("chain_id", "other"), ("height", True), ("state", "pending"), ("id", "bad")):
                with self.subTest(receipt=key), self.assertRaises(ValueError):
                    replay.check_report(pins, dict(result, receipt=dict(result["receipt"], **{key: value})))

    def test_offline_publication_follows_cold_and_review_checks(self):
        pins, report = self.report()
        index = self.root/"pins.json"
        index.write_text(json.dumps(pins))
        for failure in ("cold", "review", None):
            dest = self.root/str(failure)
            argv = ["replay_fixture.py", "--runtime", str(self.runtime), "--proof", str(self.root),
                    "--restore", str(dest), "--libcrypto", str(self.code), "--pins-sha256", native_ipfs.sha(index)]

            def child(args, **kwargs):
                self.assertFalse((dest/"verified").exists())
                if "--restore" in args:
                    (args[args.index("--restore")+1]/"verified").mkdir(parents=True)
                elif failure == "cold":
                    return SimpleNamespace(stdout=json.dumps(dict(report, sqlite=0)))
                return SimpleNamespace(stdout=json.dumps(report))

            def review(source, pin):
                self.assertTrue(source.is_dir())
                self.assertFalse((dest/"verified").exists())
                return replay.review_result(() if failure == "review" else (3, 4, 5, 6), pin)

            with (self.subTest(failure=failure), patch.object(replay, "RUNTIME", self.trusted),
                  patch.object(sys, "argv", argv), patch.object(replay.subprocess, "run", side_effect=child),
                  patch.object(replay, "verified_reviews", side_effect=review), patch("builtins.print")):
                if failure:
                    with self.assertRaises(ValueError):
                        replay.main()
                    self.assertEqual(list(dest.iterdir()), [])
                else:
                    replay.main()
                    self.assertEqual(list(dest.iterdir()), [dest/"verified"])

    def test_ipfs_refuses_wrong_decision_before_transport(self):
        pins, report = self.report()
        options = SimpleNamespace(timeout=1, cpu_seconds=1, memory_mib=64, max_bytes=1000, max_blocks=20,
                                  runtime=self.runtime, output=self.dest, source=self.root,
                                  pins_sha256=replay.REVIEWED_FIXTURE)
        def snapshot(root, source, *args):
            source.mkdir()
            (source/"seals.jsonl").write_bytes(b"staged test data")
            return pins, {}
        def prefix(stream):
            self.assertEqual(stream.read(), b"staged test data")
            return (3, 4, 6)
        with (patch.object(native_ipfs, "reviewed_fixture", return_value=replay),
              patch.object(replay, "RUNTIME", self.trusted),
              patch.object(native_ipfs, "snapshot", side_effect=snapshot),
              patch.object(native_ipfs, "replay", return_value=(report, {})),
              patch.object(replay, "read_reviews", side_effect=prefix),
              patch.object(native_ipfs, "transport") as transport,
              self.assertRaisesRegex(ValueError, "enrolled instrument")):
            native_ipfs.run(options)
        transport.assert_not_called()
        self.assertEqual(list(self.dest.iterdir()), [])
