from pathlib import Path
from hashlib import sha256
from io import BytesIO
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from qualification import published_rc_download as consumer
from qualification import testnet_prerelease as publisher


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

    def test_rc13_consumers_require_the_producer_receipt_on_all_platforms(self):
        tag = consumer.GENESIS_OMEGA_TAG
        release = {**self.data, "tag_name": tag}
        for system, suffix in (("Linux", ".tar.gz"), ("macOS", "-macos.zip"), ("Windows", "-windows-x64.zip")):
            wallet = "SOVEREIGN-WALLET-aaaaaaaaaaaa" + suffix
            extra = dict(self.data["assets"][0], name=wallet)
            release["assets"] = [row for row in self.data["assets"] if row["name"] != wallet] + [extra]
            with self.subTest(system=system), self.assertRaisesRegex(ValueError, "missing platform"):
                consumer.select_rows(release, system, self.commit, tag=tag)
            release["assets"].append(dict(extra, name=consumer.WALLET_RECEIPT))
            _, names = consumer.select_rows(release, system, self.commit, tag=tag)
            self.assertIn(consumer.WALLET_RECEIPT, names)

    def test_installed_receipt_binds_public_results_to_source_and_wheel(self):
        details = {"scope": "in-process native TEST certificate and wallet API qualification",
                   "payment_identity_preserved_after_recovery": True, "keyless_replay": True}
        record = {"source": self.commit, "wheel_sha256": self.digest, "tests_run": 16, "skipped": 0,
                  "payment_and_recovery": details}
        with TemporaryDirectory() as temp:
            path = Path(temp) / consumer.WALLET_RECEIPT
            consumer.record(path, record)
            consumer.verify_wallet_receipt(path, self.commit, self.digest)
            substitutions = [{"source": "b" * 40}, {"wheel_sha256": "c" * 64}, {"skipped": 1}, {"tests_run": 1}]
            for field, value in (("keyless_replay", False), ("payment_identity_preserved_after_recovery", False), ("scope", "")):
                substitutions.append({"payment_and_recovery": {**details, field: value}})
            for fields in substitutions:
                with self.subTest(fields=fields), self.assertRaises(ValueError):
                    consumer.record(path, {**record, **fields})
                    consumer.verify_wallet_receipt(path, self.commit, self.digest)

    def test_successor_refuses_incomplete_external_pins_before_access(self):
        with patch.object(consumer, "api") as api:
            for source, manifest, error in ((self.commit, "", "source and manifest pins"),
                                             ("", self.digest, "source and manifest pins"),
                                             (self.commit, "garbage", "full SHA-256")):
                with self.subTest(source=source, manifest=manifest), self.assertRaisesRegex(ValueError, error):
                    consumer.download(Path("unused"), Path("unused"), "Linux", source,
                                      tag="sovereign-testnet-v0.1.0-rc.24", manifest_sha256=manifest)
            api.assert_not_called()

    def test_original_anchors_verify_with_the_selected_publisher_contract(self):
        successor = "sovereign-testnet-v0.1.0-rc.24"
        with TemporaryDirectory() as temporary, patch.object(consumer.os, "chdir"), \
                patch.object(consumer.sys, "path", consumer.sys.path.copy()), \
                patch.object(consumer, "output", return_value=self.commit.encode()), \
                patch.object(publisher, "gate", return_value={}) as gate, \
                patch.object(publisher, "verify_directory", side_effect=ValueError("stop after manifest check")) as verify:
            work = Path(temporary)
            (work / "assets").mkdir()
            for tag, expected in ((consumer.TAG, {}), (successor, {"tag": successor})):
                with self.subTest(tag=tag):
                    consumer.record(work / "downloads.json", {"tag": tag, "source_commit": self.commit})
                    with self.assertRaisesRegex(ValueError, "stop after manifest check"):
                        consumer.original_anchors(work, work)
                    self.assertEqual(verify.call_args.args[1:], (self.commit, {}))
                    self.assertEqual(verify.call_args.kwargs, expected)
            self.assertEqual(gate.call_count, 2)

    def test_successor_download_binds_selected_tag_source_and_manifest(self):
        tag = consumer.GENESIS_OMEGA_TAG
        history = b"retained witness history"
        stored = {}
        for name in self.names - {"SHA256SUMS", "SHA256SUMS.sigstore.json", "provenance.json", consumer.OPERATOR_KIT}:
            stored[name] = b"fixture"
        kit = BytesIO()
        with ZipFile(kit, "w") as archive:
            archive.writestr("guide.txt", b"operator")
            archive.writestr("SHA256SUMS", sha256(b"operator").hexdigest() + "  guide.txt\n")
        stored[consumer.OPERATOR_KIT] = kit.getvalue()
        docs = BytesIO()
        with ZipFile(docs, "w") as archive:
            archive.writestr("SOVEREIGN/explorer/" + consumer.OPERATOR_KIT, stored[consumer.OPERATOR_KIT])
            archive.writestr("SOVEREIGN/explorer/ledger.jsonl", history)
        stored["operator-documentation.zip"] = docs.getvalue()
        stored["provenance.json"] = json.dumps({"schema": "sovereign.valueless-source-prerelease.v1",
                                                 "tag": tag, "repository": consumer.PROJECT,
                                                 "source": self.commit, "financial_activation": False}).encode()
        stored[consumer.WALLET_RECEIPT] = json.dumps({
            "source": self.commit, "wheel_sha256": sha256(stored[consumer.WHEEL]).hexdigest(),
            "tests_run": 16, "skipped": 0, "payment_and_recovery": {
                "scope": "in-process native TEST certificate and wallet API qualification",
                "payment_identity_preserved_after_recovery": True, "keyless_replay": True}}).encode()
        stored["SHA256SUMS"] = "".join(sha256(body).hexdigest() + "  " + name + "\n"
                                            for name, body in sorted(stored.items())).encode()
        stored["SHA256SUMS.sigstore.json"] = b"detached attestation fixture"
        manifest = sha256(stored["SHA256SUMS"]).hexdigest()
        release = {**self.data, "tag_name": tag, "id": 61, "html_url": "https://example.invalid/release",
                   "assets": [{"name": name, "digest": "sha256:" + sha256(body).hexdigest(),
                               "state": "uploaded", "size": len(body)} for name, body in stored.items()]}
        paths = {"git/ref/tags/" + tag: {"object": {"type": "commit", "sha": self.commit}},
                 "releases/tags/" + tag: release}
        snapshot = {"chain_id": "fixture", "tip": "fixture-tip", "height": 1,
                    "archive_sha256": sha256(history).hexdigest()}

        def command(*args, cwd=None):
            if args[:2] == ("git", "merge-base"):
                return self.commit.encode()
            if args[:2] == ("gh", "attestation"):
                return b"[{}]"
            item = args[-1].split(":", 1)[1]
            return {"explorer/" + consumer.OPERATOR_KIT: kit.getvalue(),
                    "explorer/snapshot.json": json.dumps(snapshot).encode(), "explorer/ledger.jsonl": history}[item]

        def fetch(args, check):
            self.assertEqual(args[:4], ["gh", "release", "download", tag])
            output_dir = Path(args[args.index("--dir") + 1])
            for name, body in stored.items():
                (output_dir / name).write_bytes(body)

        with TemporaryDirectory() as temporary, patch.object(consumer, "api", side_effect=paths.__getitem__), \
                patch.object(consumer, "output", side_effect=command) as cli, \
                patch.object(consumer.subprocess, "run", side_effect=fetch) as acquisition:
            output_dir = Path(temporary) / "verified"
            with self.assertRaisesRegex(ValueError, "independently retained pin"):
                consumer.download(Path(temporary), output_dir, "Linux", self.commit, tag=tag, manifest_sha256="e" * 64)
            self.assertFalse(output_dir.exists())
            acquisition.assert_not_called()
            self.assertEqual(consumer.download(Path(temporary), output_dir, "Linux", self.commit,
                                               tag=tag, manifest_sha256=manifest), self.commit)
            receipt = json.loads((output_dir / "downloads.json").read_text())
            self.assertEqual((receipt["tag"], receipt["source_commit"], receipt["manifest_sha256"]),
                             (tag, self.commit, manifest))
            self.assertEqual(receipt["downloaded"][consumer.WALLET_RECEIPT],
                             "sha256:" + sha256(stored[consumer.WALLET_RECEIPT]).hexdigest())
            attestation, = (call.args for call in cli.call_args_list if call.args[0] == "gh")
            self.assertEqual(attestation[attestation.index("--source-ref") + 1], "refs/heads/release/" + tag)
            self.assertEqual(attestation[attestation.index("--source-digest") + 1], self.commit)
            self.assertIn("--deny-self-hosted-runners", attestation)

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
