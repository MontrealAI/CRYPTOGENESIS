"""Regression checks for reproducible public display data and participant bundle publication."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from qualification import participant_bundle, participant_release_audit, participant_snapshot

ROOT = Path(__file__).resolve().parents[1]


class ParticipantEditionTests(unittest.TestCase):
    def test_distribution_snapshot_preserves_ownership_and_exact_public_integers(self):
        script = (ROOT / "participant" / "history.js").read_text()
        snapshot = json.loads(script.removeprefix("const participantHistory = ").removesuffix(";\n"))
        self.assertEqual(script, participant_snapshot.render_script(snapshot))
        states = snapshot["states"]
        self.assertEqual(snapshot["chain_id"], states[0]["tip"])
        self.assertEqual(snapshot["tip"], states[-1]["tip"])
        self.assertEqual(list(range(20)), [state["height"] for state in states])
        for height in (3, 16):
            self.assertEqual(states[height]["kind"], "retire_family")
            self.assertEqual(states[height-1]["accounts"], states[height]["accounts"])
        self.assertEqual(states[-1]["accounts"]["alice"]["balance"], "963")
        self.assertEqual(states[-1]["accounts"]["bob"]["balance"], "37")
        for state in states:
            for account in state["accounts"].values():
                self.assertEqual(set(account), {"balance", "nonce", "version"})
            if state["height"]:
                self.assertGreaterEqual(len(state["voters"]), state["quorum"])

    def test_bundle_rejects_wrong_source_or_original_preserving_destination(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            evidence = root / "original.zip"
            evidence.write_bytes(b"incomplete evidence")
            destination = root / "result.zip"
            destination.write_bytes(b"retained")
            with self.assertRaisesRegex(ValueError, "full independently"):
                participant_bundle.build("HEAD", evidence, destination)
            # Source identity and archive bytes are distinct verification gates.
            with patch("qualification.participant_bundle.subprocess.check_output", side_effect=["commit", "2" * 40, b""]):
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    participant_bundle.build("1" * 40, evidence, destination)
            self.assertEqual(destination.read_bytes(), b"retained")


    def test_source_substitution_refused_even_after_recomputing_manifest(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            for name in ("START-HERE.html", "participant/edition.css", "participant/edition.js", "participant/history.js"):
                path = repo / name
                path.parent.mkdir(exist_ok=True)
                path.write_text("approved")
            subprocess.run(["git", "-C", repo, "add", "."], check=True)
            subprocess.run(["git", "-C", repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "commit", "-qm", "qualification fixture"], check=True)
            revision = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
            original, package, altered = (root / name for name in ("original.zip", "package.zip", "altered.zip"))
            with ZipFile(original, "w") as fixture:
                for name in participant_bundle.PUBLIC_FILES:
                    fixture.writestr(participant_bundle.CAMPAIGN + name, b"test-fixture")
            digest = sha256(original.read_bytes()).hexdigest()
            with patch.object(participant_bundle, "ROOT", repo), patch.object(participant_bundle, "EVIDENCE_SHA256", digest):
                from os import environ
                with patch.dict(environ, {"TZ": "America/Toronto"}):
                    participant_bundle.build(revision, original, package)
                utc_package = root / "utc.zip"
                with patch.dict(environ, {"TZ": "UTC"}):
                    participant_bundle.build(revision, original, utc_package)
                self.assertEqual(package.read_bytes(), utc_package.read_bytes())
            confirmed = participant_release_audit.audit(revision, original, digest, package, repo)
            self.assertEqual(confirmed["git_blobs_checked"], 4)
            with ZipFile(package) as source, ZipFile(altered, "w") as changed:
                for item in source.infolist():
                    data = source.read(item)
                    if item.filename == "START-HERE.html":
                        data = b"modified"
                    if item.filename == "SHA256SUMS":
                        old = sha256(b"approved").hexdigest() + "  START-HERE.html"
                        new = sha256(b"modified").hexdigest() + "  START-HERE.html"
                        data = data.replace(old.encode(), new.encode())
                    changed.writestr(item, data)
            with self.assertRaisesRegex(ValueError, "authoritative bytes or mode"):
                participant_release_audit.audit(revision, original, digest, altered, repo)
