"""Meter boundaries on the existing TEST controller. No dispatch."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tests.test_exact_ladder import exact
import block_writes as writes
import reader_recovery
import route_stage as stage


class BlockWrites(TestCase):
    def test_exact_filesystem_device_only(self):
        rows = ["8 0 parent 5 1 20 4 99 3 84 6 0 1 2",
                "8 1 partition 3 2 19 4 11 5 33 7 0 4 2",
                "8 2 other 5 7 24 6 24 5 41 8 0 3 1"]
        key = os.makedev(8,1)
        self.assertEqual(writes.sectors(key, rows),33)
        for bad in ([],rows+rows,["8 1 x 1"],["8 1 x 1 1 1 1 1 1 -2"],rows[:1]):
            self.assertIsNone(writes.sectors(key,bad))
        self.assertIsNone(writes.sectors(os.makedev(0,1),rows))

    def test_no_substitution_or_wrapped_counters(self):
        old = dict(ns=1, device=31, sectors=50)
        for new, reason in ((dict(ns=2,device=31,sectors=None),"counter_unavailable"),
                            (dict(ns=2,device=32,sectors=51),"device_changed"),
                            (dict(ns=2,device=31,sectors=49),"counter_reset"),
                            (old,"missing_boundary")):
            row = writes.interval(old,new,"produce","campaign")
            self.assertEqual(row["unavailable"],reason)
            self.assertIsNone(row["device_written_bytes"])
        self.assertEqual(writes.interval(old,dict(old,ns=2),"produce","campaign")["device_written_bytes"],0)

    def trace(self,role,counts=range(6)):
        buf = StringIO()
        stamps = dict(seal="pack-begin",package="pack-end",download="restore-begin",restore="restore-end")
        if role == "replay":
            stamps["setup"]="reader-end"
        with (TemporaryDirectory() as d, patch.dict(os.environ, GITHUB_JOB=role, RUNNER_TEMP=d),
              redirect_stdout(buf),patch.object(writes,"snapshot",side_effect=[
                  dict(ns=100+i, device=8765, sectors=n) for i,n in enumerate(counts)])):
            writes.mark("start")
            for name in writes.PHASES[role]:
                if name in stamps:
                    stage.stamp(stamps[name])
                else:
                    writes.mark(name)
            self.assertFalse(list(Path(d).iterdir()))
            self.assertNotIn(d,buf.getvalue())
            self.assertNotIn("8765",buf.getvalue())
        return [(i,s) for i,s in enumerate(buf.getvalue().splitlines()) if s.startswith(writes.LABEL)]

    def test_separate_hosts_and_complete_phases(self):
        for role in ("produce","replay"):
            record = writes.read(self.trace(role),role)
            self.assertEqual(record["device_written_bytes"],5*512)
            self.assertEqual([r["device_written_bytes"] for r in record["phases"]],[512]*5)
            partial = writes.read(self.trace(role,[0,1,None,3,4,5]),role)
            self.assertIsNone(partial["device_written_bytes"])
            self.assertEqual([r["device_written_bytes"] for r in partial["phases"]],[512,None,None,512,512])

    def test_no_cross_job_repeated_or_fractional_measurements(self):
        p,v = self.trace("produce"),self.trace("replay")
        for log in (p[:-1], p+p, p[::-1], v, [(i,s.replace("512","511")) for i,s in p],
                    [(i,s.replace('"elapsed_ns": 1','"elapsed_ns": true')) for i,s in p],
                    [(i,s.replace('"unavailable": null','"unavailable": "counter_reset"')) for i,s in p]):
            with self.assertRaises(ValueError):
                writes.read(log,"produce")

    def test_controller_and_reader_only_render(self):
        source = stage.workflow(stage.WORKFLOW.read_text(),3)
        producer, reader = source.split("\n  replay:\n")
        for src, marks in ((producer, ["start","setup","campaign","delivery"]),
                           (reader, ["start","verification","receipt"])):
            self.assertEqual([s.split()[-1] for s in src.splitlines() if "block_writes.py " in s],marks)
        self.assertLess(producer.index("block_writes.py setup"),producer.index("installed.sh "))
        self.assertLess(producer.index("block_writes.py campaign"),producer.index("ladder_index.py "))
        self.assertGreater(producer.index("block_writes.py delivery"),producer.rindex("upload-artifact@"))
        self.assertGreater(reader.index("block_writes.py receipt"),reader.rindex("upload-artifact@"))
        repair = reader_recovery.render(source,dict.fromkeys(["index","route_pin","subsets"],"a"*64))
        self.assertIn("false && github.event.created",repair)
        self.assertNotIn("installed.sh",repair.split("\n  replay:\n")[1])
        self.assertEqual(repair.count("run-id: '49030351092'"),3)
