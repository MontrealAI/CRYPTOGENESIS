"""Exercise the real adapter with synthetic status callbacks. No stage or speed credit."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic, monotonic_ns
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import combined_readback as reader
import combined_service as probe


class Trace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.root = Path(cls.directory.name)
        cls.trace = cls.root/"combined-service.jsonl"
        cls.pin = cls.root/"combined-service.sha256"
        (cls.root/"native").mkdir()
        cls.stage = reader.geometry(250)
        cls.plan = dict(stage=cls.stage, host=dict(run=1), projection=dict(combined_trial=dict(
            adapter=reader.TRIAL, basis_sha256=reader.PIN, parent_run=49030351092)))
        roles = [f"seat-{i}" for i in range(250)]
        elections = []
        parked = roles[0]

        class Peers:
            def __init__(self):
                self.roles = roles
                self.peers = dict.fromkeys(roles)
                self.chain = SimpleNamespace(height=496, tip="fixture", _state={"validators":roles[:5]})

            def status(self, role):
                return dict(height=self.chain.height, tip=self.chain.tip)

            def start(self, role):
                self.peers[role] = None

            def collect(self, item, label, *, already_submitted=None):
                self.chain.height += 1
                h = self.chain.height
                if h == 497 or h >= 502 and h%2 == 0:
                    old = self.chain._state["validators"]
                    new = roles[5:9] if h == 497 else roles[10:15] if h%4 == 2 else roles[15:20]
                    elections.append(dict(height=h, outgoing=old, incoming=new))
                    self.chain._state["validators"] = new
                for role in self.peers:
                    self.status(role)

        def recover(p, role, plan):
            p.peers.pop(role)
            p.collect(None, "499")
            p.collect(None, "500")
            p.start(role)
            p.status(role)

        counter = iter(range(632))
        pids = {role:i+10 for i, role in enumerate(roles)}
        def sample(*args):
            t = monotonic_ns()
            tick = next(counter)
            data = {k:[pid, 8, tick] for k,pid in pids.items()}
            return dict(start=t, end=monotonic_ns(), workers=data, hz=100)

        with (cls.root/"native/local-runtime-samples.jsonl").open("w") as out:
            data = {k:dict(pid=v) for k,v in pids.items()}
            for h in range(1,817):
                print(json.dumps(dict(height=h,runtimes=data if h >= 501 else {})), file=out)
        p = Peers()
        campaign = SimpleNamespace(Peers=Peers, recover_with_cold_cache=recover)
        def observations(fd, n, followers):
            return {r:[p.chain.height,pids[r],100,200] for r in followers}
        with patch.object(probe.phases, "read", observations), patch.object(probe, "snapshot", sample), patch.object(probe, "placement", return_value=dict(enumerate(roles))), \
                probe.trial(campaign, cls.stage, cls.trace):
            motion = monotonic()
            payment = monotonic()
            p.collect(None, "497", already_submitted=motion)
            p.collect(None, "498", already_submitted=payment)
            campaign.recover_with_cold_cache(p, parked, None)
            for h in range(501,817):
                p.collect(None, str(h))
        cls.receipt = dict(duty_window=dict(start_utc_ms=1,end_utc_ms=10148758,
            start_after_height=500,end_height=816,common_synchronized=roles),
            duty_audit=dict(verified_elections=elections))
        cls.cold = cls.root/"native/cold-proof-recovery.json"
        cls.cold.write_text(json.dumps(dict(checkpoint=dict(height=500),returning_role=parked,recovery_ms=30_000)))
        cls.raw = cls.trace.read_bytes()
        cls.blocks = [None]*496
        for raw in cls.raw.splitlines()[:2]:
            row = json.loads(raw)
            cls.blocks.append(dict(height=row["height"],
                                   submission_to_retention_ms=round(max(row["first_seen_ns"].values())/1e6)))

    def check(self, data):
        self.trace.write_bytes(data)
        self.pin.write_text(sha256(data).hexdigest()+"  combined-service.jsonl\n")
        return reader.verify(self.root,self.plan,self.receipt,self.blocks)

    def test_round_trip(self):
        verdict = self.check(self.raw)
        self.assertEqual(verdict["duty_heights"],316)
        self.assertFalse(verdict["qualification_credit"])
        self.assertEqual(verdict["duty_cpu"]["worker_ticks"],dict(
            outgoing=1578, incoming_only=790, follower=76632, between_calls=78750))
        self.assertEqual(verdict["follower_phases"], dict(checks=76632,verify_cpu_ns=7663200,
                                                          commits=76632,commit_cpu_ns=15326400))
        self.assertLess(len(self.raw), 321*(1024+640*250))
        self.assertEqual(verdict["trace_sha256"],sha256(self.raw).hexdigest())

    def test_changed_follower_even_with_new_pin(self):
        for bad in (None, [502,10,100,200], [501,11,100,200], [501,10,True,200],
                    [501,10,0,200], [501,10,100,0], [501,10,100,10**17]):
            lines = self.raw.splitlines(keepends=True)
            row = json.loads(lines[5])
            data = row["follower_phases"]
            if bad is None:
                data.pop("seat-0")
            else:
                data["seat-0"] = bad
            lines[5] = json.dumps(row).encode()+b"\n"
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.check(b"".join(lines))

    def test_unenrolled_and_active(self):
        from follower_phases import account
        pids = {"seat-0":7,"seat-1":8}
        rows = {"seat-1":[501,8,100,0]}
        self.assertEqual(account(rows,501,pids,{"seat-0"},set(),1000),(1,100,0,0))
        with self.assertRaises(ValueError):
            account(rows,501,pids,{"seat-0"},{"seat-1"},1000)
        with self.assertRaises(ValueError):
            account(rows,501,pids,{"seat-1"},set(),1000)

    def test_bad_cpu(self):
        for key, value in (("hz",101), ("start",0), ("end",False),
                           ("workers",{}), ("seat-0",[10,9,9]), ("seat-0",[10,8,0]),
                           ("seat-0",[11,8,4]), ("seat-0",[10,8,True])):
            lines = self.raw.splitlines(keepends=True)
            row = json.loads(lines[6])
            sample = row["cpu_after"]
            (sample["workers"] if key == "seat-0" else sample)[key] = value
            lines[6] = json.dumps(row).encode()+b"\n"
            with self.subTest(key=key,value=value), self.assertRaises(ValueError):
                self.check(b"".join(lines))

    def test_duty_boundary(self):
        with patch.dict(self.receipt["duty_window"], end_utc_ms=10148759), \
                self.assertRaisesRegex(ValueError, "34.714"):
            self.check(self.raw)

    def test_retention_outside_trace(self):
        with patch.dict(self.blocks[-1], submission_to_retention_ms=100001), self.assertRaises(ValueError):
            self.check(self.raw)

    def test_spent(self):
        for run in reader.FAILED_250:
            with patch.dict(self.plan["host"],run=run), self.assertRaises(ValueError):
                self.check(self.raw)

    def test_tampered_records_even_with_new_digest(self):
        for index, change in [(0,dict(complete=False)), (1,dict(payment_offset_ns=-1)),
                (2,dict(outstanding=["seat-1"])), (3,dict(first_seen_ns={})),
                (4,dict(role="seat-99")), (4,dict(cold_seen_ns=0)),
                (5,dict(checked_leader_masks=None)), (6,dict(follower_last_ns=0)),
                (7,dict(adjacent=[])), (8,dict(start_ns=0)), (-1,dict(height=815))]:
            lines = self.raw.splitlines(keepends=True)
            lines[index] = json.dumps(json.loads(lines[index]) | change).encode()+b"\n"
            with self.subTest(index=index, change=change), self.assertRaises(ValueError):
                self.check(b"".join(lines))

    def test_incomplete_duplicate_or_extra(self):
        for data in (self.raw[:self.raw.rfind(b"\n",0,-1)+1],
                     self.raw.replace(b'{',b'{"height":497,',1), self.raw+b"{}\n"):
            with self.assertRaises(ValueError):
                self.check(data)

    def test_detached_checksum(self):
        self.check(self.raw)
        self.pin.write_text("0"*64+"  combined-service.jsonl\n")
        with self.assertRaisesRegex(ValueError,"digest"):
            reader.verify(self.root,self.plan,self.receipt,self.blocks)


if __name__ == "__main__":
    unittest.main()
