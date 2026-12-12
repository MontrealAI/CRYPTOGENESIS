"""Regression for the local TEST exporter. Never start an operator."""
from copy import deepcopy
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import codec
from cryptogenesis.research_storage import sha256
from qualification import committee_evidence as ev, committee_rotation_campaign as campaign


def vector(count=519):
    def digest(n):
        return "%096x:%096x" % (n, n+1)
    def block(h):
        roles = [f"fixture-{i}" for i in range(5)]
        return dict(height=h, operation="offline", submission_to_retention_ms=5, election_epoch=0, eligible=100,
                    outgoing=roles, resulting=roles, prevote_signers=roles[:4], precommit_signers=roles[:4],
                    application_signers=roles[:4], proof_wire_bytes=567890,
                    checkpoint=dict(chain_id=digest(1), height=h, state_root=digest(h+1000), tip=digest(h+2)))
    blocks = list(map(block, range(1, count+1)))
    return dict(scope=ev.FIXTURE, source="1"*40, tree="2"*40, blocks=blocks,
                checkpoint=deepcopy(blocks[-1]["checkpoint"]))


class EvidenceTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "report.json"

    def test_both_outputs_use_identical_bytes(self):
        report = vector()
        self.assertEqual((codec.MAX_ITEMS, codec.MAX_BYTES), (20000, 2097152))
        with self.assertRaises(codec.CodecError):
            codec.canonical(report)
        out = io.BytesIO()
        with patch.object(campaign, "_measure", return_value=report):
            self.assertIs(campaign.run(self.path.parent, None, stdout=out), report)
        self.assertEqual(self.path.read_bytes(), out.getvalue())
        self.assertEqual(ev.encode(dict(reversed(list(report.items())))), out.getvalue())
        self.assertEqual(ev.read(self.path, stdout_sha256=sha256(out.getvalue())), report)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(ev.encode(vector(3)), codec.canonical(vector(3)) + b"\n")

    def test_atomic_no_overwrite_and_interruption(self):
        report = vector(2)
        for operation in ("fsync", "link"):
            with patch.object(ev.os, operation, side_effect=OSError), self.assertRaises(OSError):
                ev.publish(self.path, report)
            self.assertEqual(list(self.path.parent.iterdir()), [])
        self.path.symlink_to("missing-target")
        with self.assertRaises(FileExistsError):
            ev.publish(self.path, report)
        self.path.unlink()
        original = ev.publish(self.path, report)
        with self.assertRaises(FileExistsError):
            ev.publish(self.path, vector(3))
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_stdout_failure_propagates_after_commit(self):
        report = vector(3)
        out = io.BytesIO()
        with patch.object(campaign, "_measure", return_value=report), patch.object(out, "write", return_value=1):
            with self.assertRaises(OSError):
                campaign.run(self.path.parent, None, stdout=out)
        self.assertEqual(ev.read(self.path), report)

    def test_bindings_and_noncanonical(self):
        report = vector(3)
        data = ev.encode(report)
        self.path.write_bytes(data)
        for options in (dict(identity=("0"*40, report["tree"])), dict(identity=(report["source"], "0"*40)),
                        dict(checkpoint=vector(2)["checkpoint"]), dict(stdout_sha256=None),
                        dict(stdout_sha256="a"*64)):
            with self.assertRaises(ValueError):
                ev.read(self.path, **options)
        for changed in (data[:-1], data[:-5], b'{"blocks":[],' + data[1:], data+b"\n",
                        data.replace(b'"height":1', b'"height":2,"height":1', 1),
                        b"x"*(ev.MAX_REPORT_BYTES+1)):
            self.path.write_bytes(changed)
            with self.assertRaises(ValueError):
                ev.read(self.path)

    def test_all_bounds_and_row_shape(self):
        report = vector(3)
        for bad in (True, -1, 0.5, "1", None):
            report["blocks"][0]["submission_to_retention_ms"] = bad
            with self.assertRaises(ValueError):
                ev.encode(report)
        for field, value in (("outgoing", []), ("application_signers", ["other"]), ("height", True),
                             ("proof_wire_bytes", 0), ("operation", "x"*ev.MAX_ROW_BYTES),
                             ("eligible", 1 << 64), ("misc", "extra")):
            report = vector(3)
            report["blocks"][0][field] = value
            with self.assertRaises(ValueError):
                ev.encode(report)
        for blocks in ([], [None]*(ev.MAX_BLOCKS+1)):
            with self.assertRaises(ValueError):
                ev.encode(dict(vector(1), blocks=blocks))
        report = vector(100)
        for row in report["blocks"]:
            row["operation"] = "a"*45000
        with self.assertRaisesRegex(ValueError, "oversized TEST report"):
            ev.publish(self.path, report)
        self.assertFalse(self.path.exists())
        with self.assertRaises(codec.CodecError):
            ev.encode(dict(vector(3), header=[0]*codec.MAX_ITEMS))

    def test_noncontiguous_and_corrupt_checkpoint(self):
        for key, value in (("chain_id", "a"*96+":"+"a"*96), ("height", 3), ("tip", None)):
            report = vector(3)
            report["blocks"][1]["checkpoint"][key] = value
            with self.assertRaises(ValueError):
                ev.encode(report)
        report = vector(3)
        report["blocks"][-1]["checkpoint"]["tip"] = report["blocks"][1]["checkpoint"]["tip"]
        with self.assertRaises(ValueError):
            ev.encode(report)
        for rows in ([1,2,2], [1,3,2], [1,3]):
            report = vector(3)
            report["blocks"] = [report["blocks"][i-1] for i in rows]
            with self.assertRaises(ValueError):
                ev.encode(report)
