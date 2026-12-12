"""Synthetic timing and public control records only. No operator campaign."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import codec, wallet
from scripts.scale_test import operator_recovery as op, rehearsal as r


class OperatorRecovery(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        root = self.base/"control"
        self.exchange = SimpleNamespace(root=root, own=root/"pool-0", slot=0, margin=0,
                                        expires=op.now()+60000, archive=self.base/"archive")
        self.reply = root/"witness"/"return-0.json"
        self.armed = dict(slot=0, pin=dict(archive_bytes=128, bytes=512), store_budget_bytes=1000,
                          checkpoint=dict(height=420, tip="target", chain_id="domain",
                                                state_root="root"), operator_version=op.VERSION)
        self.request = dict(self.armed, unavailable_ms=1000)
        self.backup, self.destination = self.base/"source.zip", self.base/"new"
        self.plan = dict(valid_from_ms=500, expires_ms=90000, clock_uncertainty_ms=1)

    def ack(self, request):
        outcome = dict(request=request, checkpoint=request["checkpoint"], native_signer=False)
        timing = dict(elapsed_ns=29_990_000_000, start_ms=1005, finished_ms=30995,
                      complete=True, outcome_sha256=sha256(codec.canonical(outcome)+b"\n").hexdigest())
        return dict(outcome=outcome, timing=timing)

    def simulate(self, duration, wrong=False):
        def answer(path, deadline):
            self.assertEqual(path, self.reply)
            request = wallet.read_json(self.exchange.own/"cold-request.json")
            self.assertEqual(request, self.request)
            self.assertFalse((self.exchange.archive/"operator-clock.json").exists())
            ack = self.ack(request)
            if wrong:
                ack["outcome"]["checkpoint"]["tip"] = "other"
            return ack
        start = 12_000_000
        with patch.object(op, "wait_for", side_effect=answer), \
             patch.object(op, "now", side_effect=[1000, 1000+duration//1_000_000]), \
             patch.object(op, "monotonic_ns", side_effect=[start, start+4_000_000, start+duration]):
            return op.trigger(self.exchange, self.armed)

    def test_end_to_end_boundary_includes_dispatch_and_reply(self):
        request, clock = self.simulate(op.LIMIT_NS)
        ack = wallet.read_json(self.exchange.archive/"cold-return.json")
        self.assertEqual(clock, wallet.read_json(self.exchange.own/"operator-clock.json"))
        result = op.check_clock(request, ack, clock, self.plan)
        self.assertEqual(result["other_ns"], 6_000_000)
        self.assertEqual(result["elapsed_ns"], op.LIMIT_NS)
        self.assertEqual(clock["elapsed_ns"], sum(result[k] for k in ("dispatch_ns","reader_ns","other_ns")))
        for k, v in (("elapsed_ns", op.LIMIT_NS-1), ("dispatch_ns", True), ("start_ms", 999),
                     ("finished_ms", 30997), ("return_sha256",op.FP("other")), ("other_ns", -1)):
            with self.subTest(k=k), self.assertRaises(ValueError):
                op.check_clock(request, ack, dict(clock, **{k:v}), self.plan)

    def test_preserve_late_ack_and_exact_one_ns_miss(self):
        with self.assertRaisesRegex(ValueError, "30 seconds"):
            self.simulate(op.LIMIT_NS+1)
        clock = wallet.read_json(self.exchange.archive/"operator-clock.json")
        self.assertEqual(clock["elapsed_ns"], 30_000_000_001)
        ack = wallet.read_json(self.exchange.archive/"cold-return.json")
        self.assertLess(ack["timing"]["elapsed_ns"], op.LIMIT_NS)
        with self.assertRaises(ValueError):
            op.check_clock(self.request, ack, clock, self.plan)

    def test_preserve_wrong_or_premature_reply(self):
        with self.assertRaisesRegex(ValueError,"unverifiable"):
            self.simulate(29_999_999_999, wrong=True)
        self.assertFalse(wallet.read_json(self.exchange.archive/"operator-clock.json")["complete"])
        self.exchange.root = self.base/"second-control"
        self.exchange.own = self.exchange.root/"pool-0"
        wallet.write_json(self.exchange.root/"witness"/"return-0.json", self.ack(self.request))
        self.exchange.archive = self.base/"second"
        with self.assertRaisesRegex(ValueError, "premature"):
            op.trigger(self.exchange, self.armed)
        self.assertFalse(wallet.read_json(self.exchange.archive/"operator-clock.json")["complete"])

    def receive(self):
        op.receive(self.exchange.root, self.armed, self.backup, self.destination, self.exchange.expires)

    def test_trigger_required_before_storage_access(self):
        request = dict(self.request, slot=1)
        wallet.write_json(self.exchange.own/"cold-request.json", request)
        with patch.object(op,"storage") as storage, patch.object(op.subprocess,"run") as run:
            with self.assertRaisesRegex(ValueError, "differs"):
                self.receive()
            storage.assert_not_called()
            run.assert_not_called()
        self.destination.mkdir()
        with self.assertRaisesRegex(ValueError, "stale"):
            self.receive()

    def test_keyless_receiver_starts_fresh_reader_and_publishes_only_receipt(self):
        wallet.write_json(self.exchange.own/"cold-request.json", self.request)
        def reader(command, check, timeout):
            self.assertEqual(command[1], "-I")
            self.assertEqual(Path(command[2]).name, "cold_rehearsal.py")
            self.assertEqual(command[4], sha256(Path(command[3]).read_bytes()).hexdigest())
            self.assertEqual(command[5:], [str(self.backup), str(self.destination)])
            self.assertTrue(check and timeout > 0)
            self.assertFalse(self.reply.exists())
            for name, value in self.ack(self.request).items():
                wallet.write_json(self.destination/(name+".json"), value)
        space = SimpleNamespace(f_bavail=1000000, f_frsize=4096)
        with patch.object(op, "storage") as storage, patch.object(op.subprocess,"run",side_effect=reader), \
             patch.object(op.os, "statvfs", return_value=space):
            self.receive()
            storage.assert_called_once_with(self.backup, self.destination, self.exchange.root)
            self.assertEqual(wallet.read_json(self.reply), self.ack(self.request))
            with self.assertRaises(ValueError):
                self.receive()

    def test_refuse_lost_headroom_before_reader_launch(self):
        wallet.write_json(self.exchange.own/"cold-request.json", self.request)
        space = SimpleNamespace(f_bavail=1, f_frsize=4096)
        with patch.object(op, "storage"), patch.object(op.subprocess, "run") as run, \
             patch.object(op.os, "statvfs", return_value=space):
            with self.assertRaisesRegex(ValueError, "headroom"):
                self.receive()
            run.assert_not_called()
            self.assertFalse(self.reply.exists())

    def test_local_copy_and_control_drop_are_ineligible(self):
        for source in (self.backup, self.exchange.own/"public-backup.zip"):
            source.parent.mkdir(exist_ok=True, parents=True)
            source.write_bytes(b"fixture")
            with self.assertRaises(ValueError):
                op.storage(source, self.destination, self.exchange.root)

    def test_only_full_hashed_probe(self):
        data = b"controlled fixture"
        pin = dict(archive_bytes=len(data), archive_sha256=sha256(data).hexdigest())
        self.backup.write_bytes(data)
        with patch.object(op,"monotonic_ns", side_effect=[0,999999]):
            sample = op.probe(self.backup, pin)
        self.assertEqual(sample["bytes_per_second"], len(data)*1000)
        self.assertNotIn(str(self.backup), str(sample))
        for content in (data+b"x", data[:-1], b"x"+data[1:]):
            self.backup.write_bytes(content)
            with self.assertRaises(ValueError):
                op.probe(self.backup, pin)

    def test_no_early_archive_replication(self):
        e = r.RehearsalExchange.__new__(r.RehearsalExchange)
        e.__dict__.update(vars(self.exchange))
        e.archive.mkdir()
        e.manifest = e.plan = {}
        peer = SimpleNamespace(archive=e.archive)
        def pack(backup, destination):
            self.assertFalse(destination.is_relative_to(e.root))
            destination.write_bytes(b"keyless")
            return {}
        with patch.object(r.cold, "pack", side_effect=pack), patch.object(op, "release_source"), \
             patch.object(r, "cold_request", return_value=self.request), \
             patch.object(op, "wait_for", side_effect=ValueError("no witness approval")):
            with self.assertRaisesRegex(ValueError,"no witness approval"):
                e.prepare_cold(peer, "role", {}, {})
        self.assertEqual(list(e.root.rglob("*.zip")), [])
        self.assertEqual(wallet.read_json(e.own/"cold-arm.json"), self.armed)
        self.assertFalse((e.own/"cold-request.json").exists())

    def test_outage_is_separate_from_recovery(self):
        _, clock = self.simulate(op.LIMIT_NS)
        request = dict(self.request, unavailable_role="role")
        outage = dict(role="role",lost_ms=1000, restored_ms=64000, serving=True,
                      elapsed_ns=63_000_000_000, checkpoint=request["checkpoint"])
        self.assertEqual(r.check_outage(outage, request, clock, self.plan), 63_000_000_000)
        for k,v in (("serving",False), ("elapsed_ns",30_000_000_000), ("role","other"), ("restored_ms",2000)):
            with self.assertRaises(ValueError):
                r.check_outage(dict(outage, **{k:v}), request, clock, self.plan)
