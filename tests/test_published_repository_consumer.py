"""Stable consumer fixture checks; no public publication or actual attestation."""
from hashlib import sha256
from pathlib import Path
from subprocess import CalledProcessError
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from cryptogenesis import codec
from qualification import published_repository_consumer as consumer
from qualification.repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity
from tests.production_qualification_fixture import qualification_records


class PublishedRepositoryConsumerTests(unittest.TestCase):
    source = "a" * 40
    tree = "b" * 40

    def setUp(self):
        self.assets = Path(self.enterContext(TemporaryDirectory())) / "assets"
        self.assets.mkdir()
        self.products = {"wallet.html": "wallet", "wallet-relay.html": "wallet", "wallet.zip": "wallet",
                         "validator": "validator", "source.tar.gz": "source", "verifier.zip": "verifier"}
        for name in self.products:
            (self.assets / name).write_bytes(("fixture: " + name).encode("ascii"))
        (self.assets / consumer.RUNS).write_bytes(codec.canonical(qualification_records()))
        self.manifest = {**consumer.expected_identity(self.source, self.tree, "0" * 64, 42),
                         "schema": consumer.SCHEMA, "financial_activation": False,
                         "qualification_sha256": self.hash(consumer.RUNS),
                         "files": {n: {"product": p, "bytes": (self.assets / n).stat().st_size,
                                        "sha256": self.hash(n)} for n, p in self.products.items()}}
        self.seal()

    def hash(self, name):
        return sha256((self.assets / name).read_bytes()).hexdigest()

    def seal(self):
        (self.assets / consumer.MANIFEST).write_bytes(codec.canonical(self.manifest))
        self.pin = self.hash(consumer.MANIFEST)
        names = set(self.products) | {consumer.MANIFEST, consumer.RUNS}
        (self.assets / consumer.SUMS).write_bytes("".join(f"{self.hash(n)}  {n}\n" for n in sorted(names)).encode("ascii"))
        (self.assets / consumer.PROOF).write_bytes(b"mock only")
        self.rows = {p.name: {"size": p.stat().st_size, "digest": "sha256:" + self.hash(p.name)}
                     for p in self.assets.iterdir()}

    def verify(self, **changes):
        return consumer.verify_portable(**{"directory": self.assets, "source": self.source,
            "tree": self.tree, "pin": self.pin, "release_id": 42, "rows": self.rows,
            "products": self.products, **changes})

    def test_verified_exact_workflow_and_software_only_scope(self):
        with patch.object(consumer.D, "gh") as gh:
            receipt = self.verify()
        gh.assert_called_once_with("attestation", "verify", str(self.assets / consumer.SUMS),
            "--bundle", str(self.assets / consumer.PROOF), "--repo", consumer.D.REPO,
            "--signer-workflow", consumer.WORKFLOW, "--source-digest", self.source,
            "--source-ref", "refs/heads/release/" + consumer.legacy.TAG, "--deny-self-hosted-runners", timeout=120)
        self.assertTrue(receipt["attestation_verified"])
        self.assertFalse(receipt["financial_admission"])
        self.assertFalse(receipt["financial_activation"])
        self.assertEqual(set(receipt["assets"]), set(self.rows))

    def test_bad_pin_and_identity(self):
        for changes in ({"pin": "0" * 64}, {"tree": "c" * 40}, {"source": "c" * 40}):
            with self.subTest(changes=changes), patch.object(consumer.D, "gh") as gh:
                with self.assertRaises(ValueError):
                    self.verify(**changes)
                gh.assert_not_called()

    def test_missing_extra_and_tampered_bytes(self):
        path = self.assets / "wallet.html"
        original = path.read_bytes()
        with patch.object(consumer.D, "gh") as gh:
            path.write_bytes(b"X" * len(original))
            with self.assertRaises(ValueError):
                self.verify()
            path.unlink()
            with self.assertRaises(ValueError):
                self.verify()
            path.write_bytes(original)
            (self.assets / "extra").write_bytes(b"extra")
            with self.assertRaises(ValueError):
                self.verify()
            gh.assert_not_called()

    def test_roster_and_financial_scope_refused_even_if_resealed(self):
        runs = qualification_records()
        runs.pop(next(iter(runs)))
        (self.assets / consumer.RUNS).write_bytes(codec.canonical(runs))
        self.manifest["qualification_sha256"] = self.hash(consumer.RUNS)
        self.seal()
        with patch.object(consumer.D, "gh") as gh:
            with self.assertRaisesRegex(ValueError, "roster"):
                self.verify()
            self.manifest["financial_activation"] = True
            self.seal()
            with self.assertRaisesRegex(ValueError, "software-only"):
                self.verify()
            gh.assert_not_called()

    def test_attestation_failure_and_toctou(self):
        with patch.object(consumer.D, "gh", side_effect=CalledProcessError(1, "gh")):
            with self.assertRaises(CalledProcessError):
                self.verify()
        def mutate(*args, **kwargs):
            path = self.assets / "wallet.html"
            path.write_bytes(b"X" * path.stat().st_size)
        with patch.object(consumer.D, "gh", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "changed during"):
                self.verify()

    def test_portable_consumer_verifies_the_selected_successor_attestation(self):
        successor = RepositoryReleaseIdentity("sovereign-v8.17.23")
        self.products[successor.wheel] = "validator"
        wheel = self.assets / successor.wheel
        with ZipFile(wheel, "w") as archive:
            archive.writestr(successor.dist_info + "/METADATA",
                             f"Name: cryptogenesis-omega\nVersion: {successor.package_version}\n")
        self.manifest.update(successor.manifest_identity(self.source, self.tree))
        (self.assets / consumer.RUNS).write_bytes(codec.canonical(qualification_records(successor=True)))
        self.manifest["qualification_sha256"] = self.hash(consumer.RUNS)
        self.manifest["files"][successor.wheel] = {"product": "validator", "bytes": wheel.stat().st_size,
                                                  "sha256": self.hash(successor.wheel)}
        self.seal()
        with patch.object(consumer.D, "gh") as gh:
            with self.assertRaisesRegex(ValueError, "software-only manifest identity"):
                self.verify(identity=LEGACY_IDENTITY)
            gh.assert_not_called()
            receipt = self.verify(identity=successor)
            self.assertEqual(receipt["tag"], successor.tag)
            self.assertIn("refs/heads/" + successor.branch, gh.call_args.args)
