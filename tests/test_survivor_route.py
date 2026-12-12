"""Targeted operator wiring checks. No network, validator, backup or site credit."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]/"scripts/scale_test/receipts/site-49"
with patch.object(sys, "path", [str(HERE), *sys.path]):
    import site_reader as reader
    import verify_site as verifier

fp = reader.op.FP
write = reader.wallet.write_json


class Receiver(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        control = self.root/"control"
        control.mkdir()
        self.args = a = SimpleNamespace(
            trial="route-preflight", output=self.root/"evidence", backup=self.root/"backup",
            arm=control/"arm.json", confirmation=control/"confirmation.json", arm_pin=fp("arm"),
            attempt=fp("attempt"), entered_ns=300, admission_pin=fp("admission"))
        a.output.mkdir()
        a.backup.write_bytes(b"fixture")
        self.rules = json.loads(reader.PINS.read_bytes())
        self.plan = dict(self.rules["build"],valid_from_ms=1, expires_ms=80000, clock_uncertainty_ms=1)
        shared = {k+"_sha256": fp(k) for k in ("outside_clock","failed_provider","survivor")}
        self.arm = dict(shared, armed_ms=10, attempt_sha256=a.attempt, store_bytes=10,
                        pin=dict(archive_bytes=7, bytes=10, archive_sha256=reader.cold.digest(a.backup)),
                        route_sha256=fp("route"), checkpoint={"height":420}, isolated_tip=fp("tip"))
        self.trigger = dict(shared, trial=a.trial, arm_sha256=a.arm_pin, attempt_sha256=a.attempt,
                            provider_unavailable=True, time_ms=100, monotonic_ns=100)
        self.receipt = {"phases_ns":{}}

    @contextmanager
    def mounts(self, readonly=True, separate=True, media="ext4"):
        # Simulate mount metadata only. Keep the exact installed op.storage,
        # resolved paths, ordinary filesystem operations and receipt writes.
        stat = Path.stat
        source = self.args.backup
        target_dev = self.args.output.stat().st_dev
        device = f"{os.major(target_dev)}:{os.minor(target_dev)}"
        def metadata(path, *args, **kwargs):
            result = stat(path, *args, **kwargs)
            if path == source and separate:
                fields = list(result)
                fields[2] = target_dev + 1
                return os.stat_result(fields)
            return result
        def space(path):
            return SimpleNamespace(f_flag=os.ST_RDONLY if path == source and readonly else 0,
                                   f_bavail=1000000, f_frsize=4096)
        mount = f"1 0 {device} / / rw - {media} test rw\n"
        with patch.object(Path,"stat",metadata), patch.object(os,"statvfs",space), \
             patch.object(Path,"read_text",return_value=mount):
            yield

    def recover(self, source, dest, request):
        dest.mkdir()
        (dest/"received.zip").write_bytes(source.read_bytes())
        write(dest/"outcome.json",dict(checkpoint=request["checkpoint"],native_signer=False))
        return dict(complete=True,reference=False,offline_unavailable_copy=False,
                    elapsed_ns=28_000_000_000,phases_ns=dict.fromkeys(reader.cold.STEPS,4_000_000_000))

    def measure(self, elapsed=30_000_000_000, **mount):
        write(self.args.confirmation,self.trigger)
        with self.mounts(**mount), patch.object(reader,"verify_arm",return_value=(self.plan,self.arm)), \
             patch.object(reader,"monotonic_ns",side_effect=[1000000100,100+elapsed]), \
             patch.object(reader.op,"now",return_value=30100), \
             patch.object(reader.cold,"recover",side_effect=self.recover):
            reader.measure(self.args,self.rules,self.receipt)

    def test_disjoint_source_control_output_reaches_durable_readback(self):
        self.measure()
        receipt = self.args.output/"verified-receipt.json"
        self.assertEqual(self.receipt["receipt_sha256"],reader.cold.digest(receipt))
        self.assertTrue(self.receipt["reader_complete"])
        self.assertEqual(self.receipt["elapsed_ns"],30_000_000_000)
        self.assertEqual(list(self.receipt["phases_ns"]),self.rules["phases"])

    def test_site_loss_uses_same_guard_and_receipt_boundary(self):
        self.args.trial = "site-loss"
        self.arm["checkpoint"] = {"height":415}
        self.trigger.update(trial=self.args.trial,site_unavailable=True)
        write(self.args.confirmation,self.trigger)
        def simulate(source,dest,arm,mark):
            self.recover(source,dest,arm)
            for step in reader.cold.STEPS:
                mark(step)
        ticks = [100+1_000_000_000*n for n in range(1,10)]
        with self.mounts(), patch.object(reader,"verify_arm",return_value=(self.plan,self.arm)), \
             patch.object(reader,"monotonic_ns",side_effect=ticks), patch.object(reader.op,"now",return_value=9100), \
             patch.object(reader,"isolated_restore",side_effect=simulate):
            reader.measure(self.args,self.rules,self.receipt)
        self.assertEqual(self.receipt["phases_ns"],dict.fromkeys(self.rules["phases"],1_000_000_000))
        self.assertEqual(self.receipt["restored"],self.arm["checkpoint"])
        self.assertEqual(self.receipt["receipt_sha256"],reader.cold.digest(self.args.output/"verified-receipt.json"))

    def test_late_by_one_ns_preserves_receipt(self):
        with self.assertRaisesRegex(ValueError, "late"):
            self.measure(elapsed=30_000_000_001)
        self.assertEqual(self.receipt["elapsed_ns"],30_000_000_001)
        self.assertFalse(self.receipt.get("reader_complete"))
        self.assertTrue((self.args.output/"verified-receipt.json").is_file())

    def test_control_cannot_hold_output(self):
        self.args.output = self.args.confirmation.parent/"nested"
        self.args.output.mkdir()
        with self.assertRaisesRegex(ValueError, "separate read-only"):
            self.measure()

    def test_control_cannot_hold_source(self):
        self.args.backup = self.args.backup.rename(self.args.confirmation.parent/"copy")
        with self.assertRaisesRegex(ValueError, "separate read-only"):
            self.measure()

    def test_writable_refused(self):
        with self.assertRaisesRegex(ValueError, "separate read-only"):
            self.measure(readonly=False)

    def test_same_device_refused(self):
        with self.assertRaisesRegex(ValueError, "separate read-only"):
            self.measure(separate=False)

    def test_volatile_refused(self):
        with self.assertRaisesRegex(ValueError, "volatile destination"):
            self.measure(media="tmpfs")

    def test_prepositioned_restore_refused(self):
        (self.args.output/"restore").mkdir()
        with self.assertRaisesRegex(ValueError, "separate read-only"):
            self.measure()


class ReplayWindow(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.hosts = [dict(pool_ids=[slot],reserved_from_ms=50,reserved_until_ms=2000) for slot in (0,1)]
        self.plan = dict(valid_from_ms=50,expires_ms=1500,verification_until_ms=2000)

    def check(self, changed=None):
        self.plan["verified"] = dict(hosts=[fp(h) for h in self.hosts])
        if changed:
            self.hosts[0].update(changed)
        write(self.root/"hosts.json",self.hosts)
        return reader.replay_reservations(self.root,self.plan)

    def test_read_only_check_never_requires_a_capture_or_issues_credit(self):
        rules = json.loads(reader.PINS.read_bytes())
        self.plan.update(rules["build"],clock_uncertainty_ms=1)
        self.check()
        args = SimpleNamespace(reservations_only=True,admission=self.root,pin=fp("test"),wheel=self.root/"wheel",
                               directory=self.root/"absent",capture_pin=None)
        slots = [dict(measured_at_ms=10,measurement_valid_until_ms=500) for _ in self.hosts]
        profile = SimpleNamespace(pools=2,members=49)
        with patch.object(reader.stage,"admit",return_value=(self.plan,profile,{"slots":slots})), \
             patch.object(reader.op,"verify_install"), patch.object(reader.op,"now",return_value=100):
            self.assertEqual(verifier.verify(args),
                             dict(reservations_through_replay=2,launch_authorized=False,live_credit=0))
            self.assertFalse(args.directory.exists())
            args.capture_pin = fp("capture")
            with self.assertRaisesRegex(ValueError,"cannot verify"):
                verifier.verify(args)
            args.capture_pin = None
            slots[0]["measurement_valid_until_ms"] = 99
            with self.assertRaisesRegex(ValueError,"stale"):
                verifier.verify(args)

    def test_equality_at_replay_end(self):
        self.assertEqual(self.check(), self.hosts)

    def test_recovery_only_refused(self):
        self.hosts[0]["reserved_until_ms"] = self.plan["expires_ms"]
        with self.assertRaisesRegex(ValueError,"through replay"):
            self.check()

    def test_one_millisecond_short_on_second_site(self):
        self.hosts[1]["reserved_until_ms"] -= 1
        with self.assertRaisesRegex(ValueError,"through replay"):
            self.check()

    def test_setup_missed(self):
        self.hosts[1]["reserved_from_ms"] += 1
        with self.assertRaisesRegex(ValueError,"through replay"):
            self.check()

    def test_substituted_allocation(self):
        with self.assertRaisesRegex(ValueError,"original host"):
            self.check(dict(reserved_until_ms=3000))

    def test_missing_slot(self):
        self.hosts[1]["pool_ids"] = [0]
        with self.assertRaisesRegex(ValueError,"original host"):
            self.check()


class EvidenceStore(TestCase):
    def setUp(self):
        self.plan = dict(verification_until_ms=50000)
        self.hosts = [dict(site=fp(["site",slot]),storage=fp(["storage",slot])) for slot in (0,1)]
        a = dict(hosts=self.hosts,witness_sha256=fp("witness"),outside_clock_sha256=fp("clock"))
        route = dict(evidence_site_sha256=self.hosts[1]["site"],evidence_storage_sha256=self.hosts[1]["storage"],
                     backup_storage_sha256=fp("backup"),backup_read_sha256=fp("read"),
                     clock_observation_sha256=fp("clock-record"),network_observation_sha256=fp("network"))
        self.obs = dict(admission=a,surviving_route=route,preflight=self.row("route-preflight"))
        self.live = self.row("site-loss")

    def row(self, trial):
        shared = dict(attempt_sha256=fp(["attempt",trial]),receipt_sha256=fp(["receipt",trial]),
                      outside_clock_sha256=fp("clock"))
        store = dict(shared,site_sha256=self.hosts[1]["site"],storage_sha256=self.hosts[1]["storage"],
                     witness_sha256=fp("witness"),observation_sha256=fp(["observed",trial]),
                     target_excluded=True,direct_durable_readback=True,keyless_access_verified=True,
                     available_through_ms=50000)
        return dict(shared,trial=trial,evidence_store=store)

    def test_both_stages(self):
        for row in (self.obs["preflight"], self.live):
            self.assertEqual(verifier.evidence_access(self.obs,row,self.plan),
                             row["evidence_store"]["observation_sha256"])

    def test_even_consistently_named_failed_storage_refused(self):
        for field in ("site","storage"):
            key = field+"_sha256"
            with self.subTest(field=field), \
                 patch.dict(self.obs["surviving_route"],{"evidence_"+key:self.hosts[0][field]}), \
                 patch.dict(self.live["evidence_store"],{key:self.hosts[0][field]}), \
                 self.assertRaisesRegex(ValueError, "evidence store"):
                verifier.evidence_access(self.obs,self.live,self.plan)

    def test_changed_or_inaccessible_store(self):
        for key,value in (("storage_sha256",fp("other")),("site_sha256",fp("other")),
                          ("witness_sha256",fp("operator")),("outside_clock_sha256",fp("wrong clock")),
                          ("attempt_sha256",fp("prior")),("receipt_sha256",fp("different")),
                          ("target_excluded",False),("direct_durable_readback",False),
                          ("keyless_access_verified",False),("available_through_ms",49999),
                          ("observation_sha256",fp("read")),
                          ("observation_sha256",self.obs["preflight"]["evidence_store"]["observation_sha256"])):
            with self.subTest(key=key), patch.dict(self.live["evidence_store"],{key:value}), \
                 self.assertRaises(ValueError):
                verifier.evidence_access(self.obs,self.live,self.plan)
