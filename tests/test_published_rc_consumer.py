from pathlib import Path
from hashlib import sha256
from io import BytesIO
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from qualification import published_rc_download as consumer


class PublishedConsumer(unittest.TestCase):
    def setUp(self):
        self.commit = "a" * 40
        self.names = {"SHA256SUMS", "SHA256SUMS.sigstore.json", "provenance.json", "operator-documentation.zip",
                      consumer.WHEEL, consumer.OPERATOR_KIT, "SOVEREIGN-WALLET-aaaaaaaaaaaa.tar.gz"}
        self.digest = "d" * 64
        self.data = {"tag_name": consumer.TAG, "prerelease": True, "immutable": True, "draft": False,
                     "target_commitish": self.commit, "published_at": "2026-01-01T00:00:00Z",
                     "assets": [{"name": n, "digest": "sha256:" + self.digest, "state": "uploaded"}
                                for n in sorted(self.names)]}

    def test_source_requires_tag_and_independent_branch_agreement(self):
        with patch.object(consumer, "output", return_value=self.commit.encode()), patch.object(consumer, "api") as api:
            api.return_value = {"object": {"sha": self.commit, "type": "commit"}}
            self.assertEqual(consumer.source_pin(Path("."), self.commit), self.commit)
            with self.assertRaisesRegex(ValueError, "selected release source"):
                consumer.source_pin(Path("."), "b" * 40)
            api.return_value["object"]["sha"] = "b" * 40
            with self.assertRaisesRegex(ValueError, "public release tag differs"):
                consumer.source_pin(Path("."), self.commit)

    def test_release_flags_inventory_and_platform(self):
        rows, names = consumer.select_rows(self.data, "Linux", self.commit)
        self.assertEqual(set(names), self.names)
        with self.assertRaisesRegex(ValueError, "missing platform"):
            consumer.select_rows(self.data, "Windows", self.commit)
        for key, value in (("immutable", False), ("draft", True), ("target_commitish", "main")):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "identity"):
                consumer.select_rows({**self.data, key: value}, "Linux", self.commit)
        signed = sorted(self.names - {"SHA256SUMS", "SHA256SUMS.sigstore.json"})
        content = "\n".join(self.digest + "  " + name for name in signed)
        self.assertEqual(set(consumer.authenticated_inventory(content, rows)), set(signed))
        for modified in (content + "\n" + content, content.split("\n", 1)[1], content.replace(self.digest, "b" * 64, 1)):
            with self.subTest(modified=modified[:70]), self.assertRaises(ValueError):
                consumer.authenticated_inventory(modified, rows)

    def test_worldwide_kit_matches_git_documentation_and_each_internal_member(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            kit, docs = root / consumer.OPERATOR_KIT, root / "documentation.zip"
            content = b"guide"
            line = (sha256(content).hexdigest() + "  guides/operator.html\n").encode()
            for manifest, passes in ((line, True), (line + line, False), (b"", False),
                                     (line.replace(b"operator", b"reader"), False)):
                with self.subTest(manifest=manifest), ZipFile(kit, "w") as archive:
                    archive.writestr("guides/operator.html", content)
                    archive.writestr("SHA256SUMS", manifest)
                with ZipFile(docs, "w") as archive:
                    archive.writestr("SOVEREIGN/explorer/" + consumer.OPERATOR_KIT, kit.read_bytes())
                if passes:
                    self.assertEqual(consumer.verify_operator_kit(kit, docs, kit.read_bytes())["verified_members"], 1)
                    with self.assertRaisesRegex(ValueError, "Git commit"):
                        consumer.verify_operator_kit(kit, docs, b"another release")
                else:
                    with self.assertRaisesRegex(ValueError, "manifest"):
                        consumer.verify_operator_kit(kit, docs, kit.read_bytes())

    def test_predecessor_uses_its_original_signed_branch_source_and_main_push_checkpoint(self):
        previous = "b" * 40
        prefix = f"https://github.com/{consumer.PROJECT}/actions/runs/"
        original = {"id": 91, "url": prefix + "91"}
        origin = {"schema": "sovereign.valueless-source-prerelease.v1", "source": previous, "tag": consumer.PREDECESSOR,
                  "repository": consumer.PROJECT, "financial_activation": False,
                  "qualified_main_runs": {"frontier-capture": original}}
        head = b'{"height":25}\n'
        zipped = BytesIO()
        with ZipFile(zipped, "w") as archive:
            archive.writestr("head.json", head)
        history_hash = sha256(zipped.getvalue()).hexdigest()
        origin["actions_artifacts"] = [{"workflow": "frontier-capture", "name": "sovereign-frontier-capture-history",
                                        "id": 71, "run": 91, "sha256": "sha256:" + history_hash}]
        files = {"frontier-capture.zip": zipped.getvalue(), "provenance.json": json.dumps(origin).encode()}
        files["SHA256SUMS"] = "".join(f"{sha256(b).hexdigest()}  {n}\n" for n, b in sorted(files.items())).encode()
        files["SHA256SUMS.sigstore.json"] = b"fixture"
        items = [{"name": n, "size": len(b), "digest": "sha256:" + sha256(b).hexdigest(), "state": "uploaded"}
                 for n, b in files.items()]
        registry = {**self.data, "target_commitish": previous, "tag_name": consumer.PREDECESSOR, "id": 31,
                    "html_url": "https://example.invalid/fixture", "assets": items}
        run = {"id": 91, "head_sha": previous, "head_branch": "main", "event": "push", "html_url": original["url"],
               "path": ".github/workflows/frontier-capture.yml", "conclusion": "success", "status": "completed",
               "repository": {"full_name": consumer.PROJECT}, "head_repository": {"full_name": consumer.PROJECT}}
        paths = {"git/ref/tags/" + consumer.PREDECESSOR: {"object": {"type": "commit", "sha": previous}},
                 "releases/tags/" + consumer.PREDECESSOR: registry, "actions/runs/91": run}
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            qualification = root / "qualification"
            qualification.mkdir()
            packed = qualification / consumer.PREDECESSOR_HEAD
            with ZipFile(packed, "w") as archive:
                archive.writestr("frontier-capture-head.json", head)
            pins = {"schema": "sovereign.rc.immutable-predecessor-pins.v1", "tag": consumer.PREDECESSOR,
                    "source": previous, "release_id": 31, "run_id": 91, "history_artifact_id": 71, "head_artifact_id": 72,
                    "manifest_sha256": sha256(files["SHA256SUMS"]).hexdigest(), "archive_sha256": history_hash,
                    "provenance_sha256": sha256(files["provenance.json"]).hexdigest(),
                    "producer_head_archive_sha256": consumer.digest(packed), "checkpoint_sha256": sha256(head).hexdigest()}
            pin_path = qualification / consumer.PREDECESSOR_PINS
            with self.assertRaisesRegex(ValueError, "independently retained pins"):
                consumer.predecessor_pins(root)
            pin_path.write_text(json.dumps({**pins, "source": consumer.FAILED_RC6_CANDIDATE}))
            with self.assertRaisesRegex(ValueError, "disqualified"):
                consumer.predecessor_pins(root)
            pin_path.write_text(json.dumps(pins))

            def download(args, check):
                destination = Path(args[args.index("--dir") + 1])
                for name, body in files.items():
                    (destination / name).write_bytes(body)
            with patch.object(consumer, "api", side_effect=paths.__getitem__), patch.object(consumer, "output", return_value=b"[{}]") as out, \
                    patch.object(consumer.subprocess, "run", side_effect=download):
                consumer.predecessor_capture(root, self.commit, root / "rc6")
                calls = [call.args for call in out.call_args_list]
                self.assertIn(("git", "merge-base", "--is-ancestor", previous, self.commit), calls)
                attestation, = (c for c in calls if c[0] == "gh")
                self.assertEqual(attestation[attestation.index("--source-ref") + 1], "refs/heads/release/" + consumer.PREDECESSOR)
                self.assertEqual(attestation[attestation.index("--source-digest") + 1], previous)
                entry = json.loads((root / "rc6/acquisition.json").read_text())
                self.assertEqual(entry["checkpoint_sha256"], sha256(head).hexdigest())
                run["head_branch"] = "other"
                with self.assertRaisesRegex(ValueError, "main-push producer"):
                    consumer.predecessor_capture(root, self.commit, root / "wrong")

    def test_disqualified_main_receipt_is_kept_only_as_historical_evidence(self):
        source = Path(consumer.__file__).resolve().parents[1]
        artifact = source / "evidence/frontier-capture-main-046fca4/producer-head.zip"
        self.assertEqual(consumer.digest(artifact), "4b2ef8c0cdc0cbd3f6226c87616be5d58334e196bc005eaf550bef81bccc0284")
        with ZipFile(artifact) as archive:
            self.assertEqual(sha256(archive.read("frontier-capture-head.json")).hexdigest(),
                             "bd93b4d79d1290775e7fdb2a7c23b850a7a97f71e53e179c2f6807e0447439a6")
