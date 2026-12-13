"""Installed TEST wiring and fault checks. No draw, keys, service score or dispatch."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qualification import committee_rotation_campaign as live
import combined_service as probe
import service_split
from hashlib import sha256


class Tests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.trace = Path(directory.name)/"trace"
        self.stage = probe.geometry(250)

    def test_split_refusals(self):
        rows = []
        for h in range(501, 817):
            rows.append(dict(height=h, operation="commit entropy" if h%2 else "rotate committee",
                             tip=str(h), submission_to_retention_ms=100,
                             runtimes={str(i):dict(pid=i+1, height=h, tip=str(h),
                                                   active=i<(4 if h==501 else 5)) for i in range(250)}))
        def check(pin=None):
            data = "".join(json.dumps(r)+"\n" for r in rows).encode()
            self.trace.write_bytes(data)
            return service_split.split(self.trace, pin or sha256(data).hexdigest(), 250)
        self.assertFalse(check()["qualification_credit"])
        with self.assertRaises(ValueError):
            check(service_split.A3)
        for field, value in [("pid",400), ("active",True), ("height",498), ("tip","stale")]:
            with patch.dict(rows[2]["runtimes"]["200"], {field:value}), self.assertRaises(ValueError):
                check()
        with patch.dict(rows[2], {"submission_to_retention_ms":-1}), self.assertRaises(ValueError):
            check()
        rows.pop()
        with self.assertRaises(ValueError):
            check()

    def test_installed_fork(self):
        original = live.Peers.collect, live.Peers.status, live.recover_with_cold_cache, probe.return_worker.join.pool_type
        with probe.trial(live, self.stage, self.trace):
            pool = probe.return_worker.join.pool_type(live)()
            try:
                self.assertEqual(os.sched_getaffinity(pool.server.pid), os.sched_getaffinity(0))
                log = self.trace.with_suffix(".log")
                child = live.SharedOperator(pool, ["invalid-test-command"], log)
                # The installed child treats argparse SystemExit as a failed
                # operation. No genesis, wallet, command or transport is opened.
                self.assertEqual(child.wait(timeout=15), 1)
                self.assertIn("invalid-test-command", log.read_text())
                self.assertIn("SystemExit: 2", log.read_text())
            finally:
                pool.close()
            self.assertEqual(pool.server.returncode, 0)
        self.assertEqual(original, (live.Peers.collect, live.Peers.status, live.recover_with_cold_cache,
                                    probe.return_worker.join.pool_type))
        with self.assertRaises(FileExistsError), probe.trial(live, self.stage, self.trace):
            self.fail()

    def test_active_bypass(self):
        class Base:
            def _fetch_peers(self, identities, path):
                return ("native",)
        board = probe.Wake()
        self.addCleanup(board.slot.close)
        obj = probe.candidate(Base, board)()
        obj.bounded_follower_sync = obj.adaptive_poll = True
        obj.ledger = NS(committee_test=True, height=500)
        obj.federation_feed = obj.peer = None
        obj.shared_page_cache = obj.public_proof_reservation = True
        obj.active = True
        board.publish(500)
        def fetch():
            return tuple(obj._fetch_peers([], "/certified/501"))
        for _ in range(6):
            self.assertEqual(fetch(), ("native",))
        obj.active = False
        self.assertEqual([fetch() for _ in range(5)], [("native",), (), (), (), ("native",)])
        obj.active = True
        self.assertEqual(fetch(), ("native",))

    def test_meter_does_not_intercept_active_or_suppress_failure(self):
        from qualification import live_admission
        class Store:
            def commit(self, block):
                raise ValueError("native rejection")
        class Base:
            identity = "seat-0"
            ledger = NS(height=500)
            store = Store()
            active = True
            def poll(self):
                if self.active:
                    return "voter"
                self.store.commit(None)
        original = live_admission.verify_certified, Store.commit
        with probe.phases.channel(250) as fd:
            with probe.phases.instrument(Base, Store, fd, self.stage) as Metered:
                m = Metered()
                self.assertEqual(m.poll(), "voter")
                m.active = False
                with self.assertRaisesRegex(ValueError,"native rejection"):
                    m.poll()
                self.assertIsNone(probe.phases._observation.get())
                self.assertEqual(probe.phases.read(fd,250,["seat-0"])["seat-0"], (0,0,0,0))
            self.assertEqual(original,(live_admission.verify_certified,Store.commit))
        with self.assertRaises(LookupError):
            probe.phases.descriptor()

    def test_numeric_slots(self):
        with probe.phases.channel(250) as fd:
            for role in ("seat-250", "seat--1", "seat-00", "7"):
                with self.assertRaises(ValueError):
                    probe.phases.read(fd,250,[role])
            for i in (0,249):
                role = f"seat-{i}"
                record = probe.phases.ROW.pack(501,100+i,10000,5000)
                os.pwrite(fd, record, probe.phases.offset(role,250))
            rows = probe.phases.read(fd,250,["seat-0","seat-249"])
            self.assertEqual([rows[f"seat-{i}"][1] for i in (0,249)], [100,349])

    def test_real_linux_counter(self):
        peers = NS(peers={"a":NS(pid=os.getpid())})
        full = os.sched_getaffinity(0)
        first = probe.snapshot(peers, full)
        from time import process_time
        limit = process_time() + 3 / first["hz"]
        while process_time() < limit:
            sha256(b"TEST").digest()
        second = probe.snapshot(peers, full)
        a,b = first["workers"]["a"], second["workers"]["a"]
        self.assertEqual(a[:2], b[:2])
        self.assertGreater(b[2], a[2])
        with self.assertRaisesRegex(ValueError,"CPU set"):
            probe.snapshot(peers, set())
        self.assertEqual(os.sched_getaffinity(0),full)

    def test_placement(self):
        me = NS(pid=os.getpid())
        peers = NS(roles=["a"], peers={"a":me})
        full = os.sched_getaffinity(0)
        self.assertEqual(probe.placement(peers, full), {"a":me.pid})
        with self.assertRaisesRegex(ValueError, "CPU set"):
            probe.placement(peers, set())
        peers.roles.append("b")
        peers.peers["b"] = me
        with self.assertRaisesRegex(ValueError, "aliased"):
            probe.placement(peers, full)
        self.assertEqual(os.sched_getaffinity(0), full)

    def test_observation(self):
        class Peers:
            def __init__(self):
                self.chain = NS(height=496, _state={"validators":["a"]}, tip="t")
                self.roles = list(range(250))
                self.peers = {"a":None, "b":None, "c":None}
            def collect(self, item, label, *, already_submitted=None):
                self.status("a")
                if label == "fail":
                    raise RuntimeError("interrupted")
                self.status("c")
                self.status("b")
                self.chain.height += 1
                self.chain._state["validators"] = ["b"]
                return item
            def status(self, role):
                return {"height":self.chain.height+1,"tip":"t"}
            def start(self, role):
                pass
        def recover(peers, parked, plan):
            peers.chain.height = 500
            peers.start(parked)
            peers.status(parked)
        campaign = NS(Peers=Peers, recover_with_cold_cache=recover)
        p = Peers()
        with patch.object(probe, "snapshot", return_value={}), patch.object(probe, "placement", return_value={}), probe.trial(campaign, self.stage, self.trace):
            self.assertEqual(p.collect(1, "motion", already_submitted=1.0), 1)
            self.assertEqual(p.collect(2, "payment", already_submitted=1.575), 2)
            campaign.recover_with_cold_cache(p,"c",None)
            with self.assertRaisesRegex(RuntimeError,"interrupted"):
                p.collect(3, "fail")
        motion, payment, cold, failure = map(json.loads, self.trace.read_text().splitlines())
        self.assertEqual(motion["adjacent"], ["a","b"])
        self.assertEqual(motion["follower_last_ns"], motion["first_seen_ns"]["c"])
        self.assertEqual(payment["payment_offset_ns"], 575000000)
        self.assertLess(payment["start_ns"], motion["end_ns"])
        self.assertTrue(cold["complete"])
        self.assertLessEqual(cold["cold_start_ns"], cold["cold_seen_ns"])
        self.assertFalse(failure["complete"])
        self.assertEqual(failure["outstanding"], ["b","c"])
        self.assertIsNone(failure["follower_last_ns"])


if __name__ == "__main__":
    unittest.main()
