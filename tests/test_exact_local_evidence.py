"""Shape and storage probes only. No live or signer credit."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis import codec, wallet
from qualification import committee_rotation_campaign as campaign, public_retention_profile as profile
from scripts.scale_test.local_scale_evidence import RuntimeRows, local_records, record_bytes, sample_bytes

TIP = "0"*96 + ":" + "a"*96


def sample(n):
    return dict(observed_at_ms=10, height=1, tip=TIP, operation="register eligibility",
                submission_to_retention_ms=80, runtimes={
                    f"seat-{i}": dict(pid=i+10, active=i < 4, height=1, tip=TIP) for i in range(n)})


def retention(h, epochs):
    return dict(campaign_body_completed=True, chain_id=TIP, tip=TIP,
                checkpoints=[[i, 2, 5, 4, 4*i] for i in range(1, h+1)],
                rotations=[[i, 2*i, 8] for i in range(2, epochs+1)])


class LocalEvidence(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "public-retention.json"

    def test_exact_and_future(self):
        for n, epochs, h in ((256,160,831), (512,160,1343), (1024,207,2461),
                             (2048,412,4919), (4096,822,9835)):
            with self.subTest(n=n):
                native = self.root / str(n)
                native.mkdir()
                trace = native / "local-runtime-samples.jsonl"
                data = sample(n)
                audit = retention(h, epochs)
                with local_records(native, n=n, epochs=epochs, terminal=h):
                    raw = campaign.codec.canonical(data)
                    trace.write_bytes(raw + b"\n")
                    profile.write_json(native / self.file.name, audit)
                    saved = (native / self.file.name).read_bytes()
                    if n < 2048:
                        self.assertEqual(raw, codec.canonical(data))
                        self.assertEqual(saved, codec.canonical(audit) + b"\n")
                    else:
                        for doc in (data, audit):
                            with self.assertRaises(codec.CodecError):
                                codec.canonical(doc)
                        self.assertEqual(json.loads(saved), audit)
                self.assertEqual(list(RuntimeRows(trace, n)), [data])
                self.assertIs(campaign.codec, codec)
                self.assertIs(campaign.wallet, wallet)
                self.assertIs(profile.write_json, wallet.write_json)

    def test_guards_still_apply(self):
        audit = retention(4919, 412)
        with local_records(self.root, n=2048, epochs=412, terminal=4919):
            for path in (self.root / "ordinary.json", self.root / "nested" / self.file.name):
                with self.assertRaises(codec.CodecError):
                    profile.write_json(path, audit)
            with self.assertRaises(codec.CodecError):
                campaign.codec.canonical(audit)
            with self.assertRaises(codec.CodecError):
                campaign.wallet.write_json(self.root / "genesis.json", audit)
            with self.assertRaises(ValueError):
                profile.write_json(self.file, retention(4920, 412))
            profile.write_json(self.file, audit)
            with self.assertRaises(FileExistsError):
                profile.write_json(self.file, audit)
            with self.assertRaises(ValueError):
                campaign.codec.canonical(sample(2049))

    def test_invalid_sample(self):
        data = sample(4)
        for status in ({"pid": True}, {"active": 1}, {"tip": "bad"}, {"other": True}):
            with self.assertRaises(ValueError):
                sample_bytes(dict(data, runtimes={"seat-0": data["runtimes"]["seat-0"] | status}), 4)
        with self.assertRaises(ValueError):
            sample_bytes(dict(data, runtimes={"seat-04": data["runtimes"]["seat-0"]}), 4)

    def test_trace_integrity(self):
        data = sample_bytes(sample(4), 4)
        for damaged in (data, data + b" \n", b'{"height":1,' + data[1:] + b"\n"):
            self.file.write_bytes(damaged)
            with self.assertRaises(ValueError):
                list(RuntimeRows(self.file, 4))

    def test_local_forecast_and_duties(self):
        roles = sorted(f"seat-{i}" for i in range(8192))
        coverage = dict.fromkeys(("common_synchronized", "scheduled", "performed", "certificate_included"), roles)
        coverage["without_verified_duty"] = []
        rotation = dict(epoch=1, height=1, incoming=roles[:5], outgoing=roles[:4], tip=TIP)
        forecast = dict(eligible=roles, missing=[], rotations=[rotation]*1641)
        with local_records(self.root, n=8192, epochs=1641, terminal=19665):
            for name, doc in (("rotation-preflight.json",forecast), ("duty-coverage.json",coverage)):
                path = self.root / name
                with self.assertRaises(codec.CodecError):
                    codec.canonical(doc)
                campaign.wallet.write_json(path, doc)
                self.assertEqual(json.loads(path.read_bytes()), doc)
            with self.assertRaises(ValueError):
                campaign.wallet.write_json(self.root / "rotation-preflight.json",forecast,replace=True)
            campaign.wallet.write_json(self.root / "duty-coverage.json",coverage,replace=True)
            with self.assertRaises(ValueError):
                record_bytes("duty-coverage.json",coverage,8191,1641,19665)
