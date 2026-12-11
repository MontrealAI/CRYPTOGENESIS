import copy
from gzip import compress
from hashlib import sha256
import json
from io import BytesIO
import os
from pathlib import Path
import stat
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from qualification import public_evidence as evidence
from qualification import testnet_prerelease as release


class TestnetPrerelease(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 40
        self.profile = "omega-assets-certified-reference.zip"
        fixed, _, _ = evidence.public_layout(self.profile)
        self.files = {name: b"{}" for name in fixed}
        self.files["source.txt"] = self.sha.encode()
        self.files["usage/continuity-instrument.py"] = (Path(evidence.__file__).resolve().parents[1] /
                                                       "sovereign_compute" / "continuity_schedule.py").read_bytes()
        for prefix in ("", "commerce/", "usage/"):
            self.files[prefix + "pages/" + "3" * 96 + "-" + "c" * 96 + ".json"] = b"{}"
            self.files[prefix + "seals/00000001.json"] = b"{}"

    def check(self, files, **requirements):
        stream = BytesIO()
        with ZipFile(stream, "w") as archive:
            for name, payload in files.items():
                archive.writestr(name, payload)
        with ZipFile(stream) as archive:
            evidence.verify_members(archive, self.profile, **requirements)

    def test_genesis_omega_presentation_uses_qualified_bytes_only_for_rc13(self):
        tag = "sovereign-testnet-v0.1.0-rc.13"
        notes_path = "docs/GENESIS-OMEGA-RC13.md"
        notes = (Path(__file__).resolve().parents[1] / notes_path).read_text(encoding="utf-8").strip()
        with patch.object(release, "git", return_value=notes) as source:
            title, body = release.release_presentation(tag, self.sha)
            self.assertEqual(title, "SOVEREIGN Ω RC.13 — GENESIS OMEGA ∞")
            self.assertEqual(body, notes + f"\n\nGit · `{self.sha}`")
            self.assertIn("## English", notes)
            self.assertIn("## Français", notes)
            for prior_or_next in (release.TAG, "sovereign-testnet-v0.1.0-rc.12", "sovereign-testnet-v0.1.0-rc.14"):
                title, body = release.release_presentation(prior_or_next, self.sha)
                self.assertEqual(title, "SOVEREIGN Ω valueless testnet " + prior_or_next.removeprefix("sovereign-testnet-"))
                self.assertIn("Civilization R01", body)
            source.assert_called_once_with("show", self.sha + ":" + notes_path)

    def test_rc13_assembles_and_manifests_the_installed_linux_wallet_receipt(self):
        attempts = {"wallet-macos": 1, "wallet-windows": 1, "portable-institutional-pilot": 1, 4: 1, 7: 1}
        receipt = release.WALLET_RECEIPT
        tag = release.GENESIS_OMEGA_TAG
        prior = release.expected_files(self.sha, attempts, tag="sovereign-testnet-v0.1.0-rc.12")
        self.assertNotIn(receipt, prior)
        self.assertEqual(release.expected_files(self.sha, attempts, tag=tag), prior | {receipt})
        software, marker = release.layout(self.sha, attempts, tag=tag)["qualification"]["sovereign-qualified-software"]
        self.assertEqual((software[receipt], marker), (receipt, "commit.txt"))

    def test_worldwide_installer_entry_uses_site_authorized_release(self):
        root = Path(__file__).resolve().parents[1]
        entry = "deploy/OPERATOR-START-HERE.md"
        with ZipFile(root / "explorer" / release.OPERATOR_KIT) as kit:
            self.assertIn("sources/" + entry, kit.read("OPEN-ME.txt").decode("utf-8"))
            guide = kit.read("sources/" + entry)
            self.assertEqual(guide, (root / entry).read_bytes())
            self.assertNotIn(b"/releases/tag/", guide)
            self.assertNotIn(b"/releases/download/", guide)

    def test_release_ref_and_source_match_before_successor_qualification(self):
        tag = "sovereign-testnet-v0.1.0-rc.24"
        branch = "release/" + tag
        env = {"GITHUB_SHA": self.sha, "GITHUB_REPOSITORY": release.REPO, "GITHUB_REF": "refs/heads/" + branch,
               "GITHUB_EVENT_NAME": "workflow_dispatch"}
        ref = {"object": {"type": "commit", "sha": self.sha}}
        with patch.dict(os.environ, env), patch.object(release, "api", return_value=ref) as api, patch.object(
            release, "git", side_effect=lambda *args: self.sha if args == ("rev-parse", "HEAD") else "",
        ):
            self.assertEqual(release.canonical_source(tag=tag, approved_source=self.sha), self.sha)
            self.assertEqual([call.args[0] for call in api.call_args_list], ["git/ref/heads/" + branch, "git/ref/heads/main"])
            api.reset_mock()
            for settings, selected, approved, message in (
                ({}, tag, "", "explicitly approved source"),
                ({}, tag, self.sha[:12], "approved release source differs"),
                ({"GITHUB_EVENT_NAME": "push"}, tag, self.sha, "manual dispatch"),
                ({"GITHUB_EVENT_NAME": "create"}, tag, self.sha, "manual dispatch"),
                ({"GITHUB_REF": "refs/heads/main"}, tag, self.sha, "exact release branch"),
                ({"GITHUB_REF": "refs/tags/" + tag}, tag, self.sha, "exact release branch"),
                ({"GITHUB_REPOSITORY": "other/CRYPTOGENESIS"}, tag, self.sha, "canonical repository"),
                ({}, "sovereign-testnet-v0.1.0-rc.024", self.sha, "unsupported valueless release tag"),
                ({}, "sovereign-testnet-v0.1.0-rc.8", self.sha, "unsupported valueless release tag"),
                ({}, "sovereign-testnet-v0.1.0", self.sha, "unsupported valueless release tag"),
            ):
                with self.subTest(settings=settings, selected=selected, approved=approved), patch.dict(os.environ, settings):
                    with self.assertRaisesRegex(ValueError, message):
                        release.canonical_source(tag=selected, approved_source=approved)
            api.assert_not_called()
            ref["object"]["sha"] = "b" * 40
            with self.assertRaisesRegex(ValueError, "release branch moved"):
                release.canonical_source(tag=tag, approved_source=self.sha)
            ref["object"]["sha"] = self.sha
            with patch.dict(os.environ, GITHUB_EVENT_NAME="push", GITHUB_REF="refs/heads/release/" + release.TAG):
                self.assertEqual(release.canonical_source(), self.sha)

    def test_attestation_requires_successor_issuer_ref_and_full_source(self):
        tag = "sovereign-testnet-v0.1.0-rc.24"
        with TemporaryDirectory() as directory, patch.object(release, "gh") as cli:
            root = Path(directory)
            proof = root / "proof.json"
            proof.write_text("{}")
            release.check_attestation(root, self.sha, proof, tag=tag)
            cli.assert_called_once_with("attestation", "verify", str(root / "SHA256SUMS"), "--bundle", str(proof),
                                        "--repo", release.REPO, "--signer-workflow",
                                        release.REPO + "/.github/workflows/testnet-prerelease.yml", "--source-digest", self.sha,
                                        "--source-ref", "refs/heads/release/" + tag)

    def test_cli_refuses_incomplete_exact_qualification_before_assembly_or_publication(self):
        self.assertEqual((len(release.JOBS), sum(map(len, release.JOBS.values()))), (25, 87))
        tag = "sovereign-testnet-v0.1.0-rc.24"
        for operation in ("assemble", "publish"):
            with self.subTest(operation=operation), patch.object(release, "canonical_source", return_value=self.sha) as source, \
                    patch.object(release, "gate", side_effect=ValueError("missing exact main-push qualification")) as gate, \
                    patch.object(release, "assemble") as assemble, patch.object(release, "publish") as publish, \
                    patch("sys.argv", ["testnet_prerelease", operation, "out", "--release-tag", tag, "--approved-source", self.sha]):
                with self.assertRaisesRegex(ValueError, "missing exact main-push qualification"):
                    release.main()
                source.assert_called_once_with(tag=tag, approved_source=self.sha)
                gate.assert_called_once_with(self.sha)
                assemble.assert_not_called()
                publish.assert_not_called()

    def test_main_push_roster_retains_but_does_not_credit_conditional_skips(self):
        workflow = "stellar-state-waves"
        required, conditional = release.JOBS[workflow]
        run_id = 11
        url = f"https://github.com/{release.REPO}/actions/runs/{run_id}"
        jobs = [
            {"name": name, "id": number, "run_id": run_id, "html_url": f"{url}/job/{number}",
             "head_sha": self.sha, "status": "completed", "conclusion": verdict, "run_attempt": 1}
            for number, (name, verdict) in enumerate(((required, "success"), (conditional, "skipped")), 1)
        ]
        repository = {"full_name": release.REPO}
        run = {"id": run_id, "html_url": url, "path": f".github/workflows/{workflow}.yml",
               "head_sha": self.sha, "head_branch": "main", "event": "push", "head_repository": repository,
               "repository": repository, "status": "completed", "conclusion": "success", "run_attempt": 1}
        responses = {
            f"commits/{self.sha}/check-runs?filter=all&per_page=100": [{"check_runs": [
                {"head_sha": self.sha, "details_url": jobs[0]["html_url"], "app": {"slug": "github-actions"}},
            ]}],
            f"actions/runs/{run_id}": run,
            f"actions/runs/{run_id}/jobs?filter=latest&per_page=100": [{"jobs": jobs}],
        }
        with patch.object(release, "WORKFLOWS", (workflow,)), patch.object(
            release, "api", side_effect=lambda path, **_: responses[path],
        ):
            self.assertEqual([job["conclusion"] for job in release.gate(self.sha)[workflow]["jobs"]],
                             ["success", "skipped"])
            with self.assertRaisesRegex(ValueError, "job roster differs"):
                release.gate(self.sha, successor=True)
            candidate_review = {**jobs[1], "id": 3, "name": "candidate-reader-source-review",
                                "html_url": f"{url}/job/3"}
            jobs.append(candidate_review)
            self.assertEqual([job["conclusion"] for job in release.gate(self.sha, successor=True)[workflow]["jobs"]],
                             ["success", "skipped", "skipped"])
            with self.assertRaisesRegex(ValueError, "job roster differs"):
                release.gate(self.sha)
            for job, conclusions in ((jobs[0], ("skipped", "failure", "cancelled")),
                                     (jobs[1], ("success", "failure")), (candidate_review, ("failure",))):
                for verdict in conclusions:
                    with patch.dict(job, conclusion=verdict), self.assertRaisesRegex(ValueError, "unsuccessful"):
                        release.gate(self.sha, successor=True)
            candidate_review["conclusion"] = "success"
            with self.assertRaisesRegex(ValueError, "unsuccessful required job"):
                release.gate(self.sha, successor=True)
            jobs.pop()
            jobs[0]["conclusion"] = "skipped"
            with self.assertRaisesRegex(ValueError, "unsuccessful required job"):
                release.gate(self.sha)
            jobs[0]["conclusion"] = "success"
            jobs[1]["conclusion"] = "failure"
            with self.assertRaisesRegex(ValueError, "unsuccessful required job"):
                release.gate(self.sha)
            run["event"] = "pull_request"
            with self.assertRaisesRegex(ValueError, "missing exact main-push"):
                release.gate(self.sha)

    def test_publication_refuses_unconfirmed_immutability_before_any_release_mutation(self):
        with patch.object(release, "verify_directory"), patch.object(release, "check_attestation"), patch.object(
            release, "api",
        ) as api, patch.object(release, "gh") as gh, patch.dict(os.environ, {"IMMUTABILITY_READ_TOKEN": ""}):
            with self.assertRaisesRegex(ValueError, "Administration read credential"):
                release.publish(Path("."), self.sha, {}, None)
            gh.assert_not_called()
            with patch.dict(os.environ, {"IMMUTABILITY_READ_TOKEN": "fixture-read-credential"}):
                gh.return_value.stdout = '{"enabled":false}'
                with self.assertRaisesRegex(ValueError, "must be enabled"):
                    release.publish(Path("."), self.sha, {}, None)
                self.assertIn(f"repos/{release.REPO}/immutable-releases", gh.call_args.args)
                gh.side_effect = subprocess.CalledProcessError(1, "fixture immutable setting")
                with self.assertRaisesRegex(ValueError, "could not verify immutable releases"):
                    release.publish(Path("."), self.sha, {}, None)
            api.assert_not_called()

    def test_only_declared_complete_receipts(self):
        self.check(self.files)
        for name in ("wallet.json", "../seal.json", ".git/config", "pages/unreviewed.json", "seals/00000001.json/key"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.check(dict(self.files, **{name: b"{}"}))
        for absent in ("genesis.json", "commerce/seals/00000001.json"):
            with self.subTest(absent=absent), self.assertRaises(ValueError):
                self.check({name: payload for name, payload in self.files.items() if name != absent})

    def test_wide_economy_export_accepts_all_and_only_the_three_pinned_histories(self):
        self.check(self.files)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.check(self.files, require_wide=True)
        records = dict(self.files)
        for workload in ("hierarchy", "licence", "turnover"):
            prefix = f"wide/{workload}/"
            for path in ("accounting.json", "genesis.json", "seals/00000001.json", "seals/00000002.json"):
                records[prefix + path] = b"{}"
            records[prefix + "pins.json"] = json.dumps({"chain_id": self.sha, "height": 2,
                                                        "tip": self.sha, "root": self.sha})
        self.check(records, require_wide=True)
        for missing in ("wide/licence/accounting.json", "wide/turnover/seals/00000001.json"):
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                self.check({path: data for path, data in records.items() if path != missing})
        for path, payload, message in (
            ("wide/unreviewed/accounting.json", b"{}", "unexpected"),
            ("wide/hierarchy/seals/00000003.json", b"{}", "pinned certificate range"),
            ("wide/hierarchy/seals/00000001.json", b'{"private_key":"fixture"}', "credential material"),
        ):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, message):
                self.check({**records, path: payload}, require_wide=True)

    def test_credential_or_symlink_in_expected_path(self):
        for private_bytes in (b'{"Private_Key":"not-a-real-key"}', b'-----BEGIN PRIVATE KEY-----'):
            with self.subTest(data=private_bytes), self.assertRaises(ValueError):
                self.check(dict(self.files, **{"genesis.json": private_bytes}))
        link = ZipInfo("genesis.json")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        entries = self.files.copy()
        entries[link] = entries.pop(link.filename)
        with self.assertRaises(ValueError):
            self.check(entries)

    def test_productive_source_must_match_reviewed_upstream(self):
        self.profile = "productive-and-commercial-testnet.zip"
        first = next(iter(evidence.PINS))
        with self.assertRaisesRegex(ValueError, "reviewed digest"):
            self.check({"harness/" + first: b"unreviewed source"})

    def test_evolution_export_contains_only_the_nine_public_records(self):
        self.profile = "universal-evolution-testnet.zip"
        files = {name: b"{}" for name in evidence.EVOLUTION_FILES}
        self.check(files)
        for absent in ("seals/00000009.json", "prior-pins.json", "source.txt"):
            with self.subTest(absent=absent), self.assertRaises(ValueError):
                self.check({name: data for name, data in files.items() if name != absent})
        for extra in ("seals/certified-v2.sqlite3", "operator/validator-0.json", "seals/00000010.json"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.check(dict(files, **{extra: b"unreviewed bytes"}))

    def test_cross_host_cannot_include_operator_credentials(self):
        self.profile = "cross-host-4.zip"
        fixed, _, _ = evidence.public_layout(self.profile)
        files = {name: b"{}" for name in fixed}
        for phase in ("governance", "proposal-initial", "proposal-retirement", "proposal-successor",
                      "vote-initial", "vote-retirement", "vote-successor"):
            files[f"exchange/{phase}/v0.json"] = b"{}"
        self.check(files)
        with self.assertRaises(ValueError):
            self.check(dict(files, **{"runner-private/credentials.json": b"{}"}))

    def test_native_account_release_inspects_compressed_certificate_records(self):
        self.profile = "native-account-campaign.zip"
        fixed, _, _ = evidence.public_layout(self.profile)
        files = {name: b"{}" for name in fixed}
        shard = "seals/00000.jsonl.gz"
        files[shard] = compress(b"{}\n")
        files["snapshot/pages/" + "1" * 96 + "-" + "2" * 96 + ".json"] = b"{}"
        self.check(files)
        for bad in (b'{"private_key":"fixture"}\n', b"{}", b"{}\n" * 257):
            with self.subTest(size=len(bad)), self.assertRaisesRegex(ValueError, "certificate shard"):
                self.check({**files, shard: compress(bad)})

    def test_partitioned_receipt_is_scoped_to_the_replayed_public_campaign(self):
        self.profile = "native-account-campaign.zip"
        fixed, _, _ = evidence.public_layout(self.profile)
        files = {name: b"{}" for name in fixed}
        files["seals/00000.jsonl.gz"] = compress(b"{}\n")
        files["snapshot/pages/" + "1" * 96 + "-" + "2" * 96 + ".json"] = b"{}"
        with self.assertRaisesRegex(ValueError, "missing required partitioned"):
            self.check(files, require_partitioned=True)
        digest = "1" * 96 + ":" + "2" * 96
        head = {"chain_id": digest, "block_id": digest, "state_root": digest, "height": 8}
        custody = {"accounts": 8, "jobs": 2, "contracts": 0, "evm": 0}
        counts = {"accounts": 3, "jobs": 1}
        files["head.json"] = json.dumps(head)
        files["snapshot/manifest.json"] = json.dumps({"head": head, "index": {"count": 3, "account_tree": digest,
                                                                             "compute_counts": {"jobs": 1}}})
        files["cold-replay.json"] = json.dumps({"head": head, "certified_accounts": 3, "wallet_balance": "1",
                                                 "supply": {"accounts": "8", "contracts": "0",
                                                            "job_escrow": "2", "total": "10"}})
        receipt = {"schema": "sov.native-account-partitioned-recovery.v1", "head": head,
                   "profile": "valueless, single-host checkpoint projection", "bits": 1, "max_records": 128,
                   "root": "a" * 64, "sections": counts, "custody": custody, "wallet_balance": "1",
                   "slices": 2, "import_ns": 4, "worst_slice_ns": 2, "mean_slice_ns": 2,
                   "max_object_reads_per_slice": 3, "object_reads": 5, "object_bytes_read": 99,
                   "database_bytes": 123, "wallet_proof_bytes": 9, "wallet_proof_create_and_verify_ns": 2}
        files["partitioned-recovery.json"] = json.dumps(receipt)
        self.check(files, require_partitioned=True)
        for alteration in ({"extra": "unreviewed"}, {"wallet_balance": "2"}, {"head": dict(head, height=7)},
                           {"custody": dict(custody, jobs=3)}, {"sections": dict(counts, jobs=4)},
                           {"root": "?" * 64}, {"database_bytes": True}):
            with self.subTest(alteration=alteration), self.assertRaisesRegex(ValueError, "partitioned recovery"):
                self.check({**files, "partitioned-recovery.json": json.dumps({**receipt, **alteration})})

    def test_reject_unbound_evidence_or_financial_authority(self):
        runs = {name: {"id": i, "jobs": []} for i, name in enumerate(release.WORKFLOWS, start=1)}
        runs["host-ceremony"]["jobs"] = [{"name": label + " / " + unit, "attempt": 1}
                                        for label, unit in (("Four validators", "v3"), ("Seven validators", "v6"))]
        runs["wallet-macos"].update(attempt=3, jobs=[{"name": "macos-wallet", "attempt": 2}])
        runs["wallet-windows"].update(attempt=3, jobs=[{"name": "windows-wallet", "attempt": 1}])
        runs["portable-institutional-pilot"].update(attempt=3, jobs=[{"name": "qualify", "attempt": 2}])
        plan = release.layout(self.sha, release.artifact_attempts(runs))
        self.assertEqual(set(plan["wallet-macos"]), {"sovereign-wallet-macos-public-attempt-2"})
        self.assertEqual(set(plan["wallet-windows"]), {"sovereign-wallet-windows-x64-public-attempt-1"})
        self.assertEqual(set(plan["portable-institutional-pilot"]), {f"cryptogenesis-portable-{self.sha}-2"})
        self.assertIn("sponsor-bound-frontier-capture.zip", release.expected_files(self.sha, release.artifact_attempts(runs)))
        self.assertEqual(
            plan["civilization-genesis"][release.CIVILIZATION_ARTIFACT],
            ({"h29.zip": release.CIVILIZATION_PACKET, **release.CIVILIZATION_PUBLIC_RECORDS}, "source.txt"),
        )
        rows = []
        for workflow, choices in plan.items():
            for name in choices:
                rows.append({"name": name, "workflow": workflow, "run": runs[workflow]["id"], "id": len(rows) + 1,
                             "sha256": "sha256:" + "0" * 64, "bytes": 200})
        info = {"schema": release.SCHEMA, "tag": release.TAG, "source": self.sha, "source_tree": "b" * 40,
                "repository": release.REPO, "financial_activation": False, "qualified_main_runs": runs,
                "actions_artifacts": rows}
        with patch.object(release, "git", return_value="b" * 40):
            release.verify_provenance(info, self.sha, runs)
            tag = "sovereign-testnet-v0.1.0-rc.24"
            release.verify_provenance(dict(info, tag=tag), self.sha, runs, tag=tag)
            with self.assertRaisesRegex(ValueError, "provenance differs"):
                release.verify_provenance(info, self.sha, runs, tag=tag)
            for name in ("sovereign-wallet-macos-public-attempt-1", "sovereign-wallet-macos-diagnostics-attempt-2"):
                bad = copy.deepcopy(info)
                wallet = next(row for row in bad["actions_artifacts"] if row["workflow"] == "wallet-macos")
                wallet["name"] = name
                with self.subTest(name=name), self.assertRaises(ValueError):
                    release.verify_provenance(bad, self.sha, runs)
            for field, value in (("schema", "other"), ("financial_activation", True), ("financial_activation", 0),
                                 ("source", "0" * 40), ("unexpected_authority", 1)):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    release.verify_provenance(dict(info, **{field: value}), self.sha, runs)
            for field, value in (("sha256", None), ("id", rows[1]["id"]), ("run", -1), ("bytes", True)):
                bad = copy.deepcopy(info)
                bad["actions_artifacts"][0][field] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    release.verify_provenance(bad, self.sha, runs)

    def test_source_marker_must_match_before_delivery(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with ZipFile(root / "artifact.zip", "w") as archive:
                archive.writestr("commit.txt", self.sha)
                archive.writestr("package", b"example")
            with self.assertRaises(ValueError):
                release.export_artifact(root / "artifact.zip", root, {"package": "received"}, "commit.txt", "e" * 40)
            self.assertFalse((root / "received").exists())

    def test_civilization_release_preserves_funded_checkpoint_scope(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            packet = root / release.CIVILIZATION_PACKET
            pin_bytes = b'{"schema":"civilization.joined-public-pins.v1"}'
            pin = sha256(pin_bytes).hexdigest()
            with ZipFile(packet, "w") as archive:
                archive.writestr("pins.json", pin_bytes)
            expected_packet = packet.read_bytes()
            files = release.CIVILIZATION_PUBLIC_RECORDS
            (root / files["h29-pin.txt"]).write_text(pin + "\n")
            report_path = root / files["h29.json"]
            report = {
                "schema": "civilization.joined-public-readback.v1", "held_manifest_sha256": pin,
                "certified_height": 29, "successor_principal_test": 3_200, "external_commercial_receipts_usd": 0,
                "journal": {"next_stage": "successor"},
                "scientific_stages": [{"stage": stage, "decision": verdict} for stage, verdict in
                                      (("FC-C", "GO"), ("FC-D", "GO"), ("FC-I", "GO"), ("FC-X", "NO-GO"))],
                "cost_dispositions": {"whole_program_complete_cost": {"modeled_net_usd": -727.334044}},
            }
            report_path.write_text(json.dumps(report))
            (root / files["decision-controls.json"]).write_text(json.dumps({
                "schema": "sovereign.civilization.paired-rule-controls.v1",
                "data": "synthetic only, no protected case opened, no payable authority",
            }))
            with patch.object(release.subprocess, "check_output", return_value=expected_packet):
                release.verify_civilization(root, self.sha)
                for field, value in (
                    ("successor_principal_test", 0),
                    ("external_commercial_receipts_usd", 1),
                    ("scientific_stages", report["scientific_stages"] + [{"stage": "FC-S", "decision": "GO"}]),
                    ("cost_dispositions", {"whole_program_complete_cost": {"modeled_net_usd": 1}}),
                ):
                    with self.subTest(field=field), self.assertRaisesRegex(ValueError, "funded R01 checkpoint"):
                        report_path.write_text(json.dumps(dict(report, **{field: value})))
                        release.verify_civilization(root, self.sha)
                packet.write_bytes(expected_packet + b"changed")
                with self.assertRaisesRegex(ValueError, "differs from the selected public source"):
                    release.verify_civilization(root, self.sha)

    def test_operator_documentation_reproduces_across_timezones(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "source"
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (repo / "docs").mkdir()
            for name in ("README.md", "README.fr.md", "SECURITY.md", "docs/operator.md"):
                (repo / name).write_text(name)
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "-c", "commit.gpgsign=false", "commit", "-qm", "operator guides"], check=True)
            archives = []
            for index, zone in enumerate(("America/Toronto", "Asia/Tokyo")):
                output = root / str(index)
                output.mkdir()
                with patch.dict(os.environ, GIT_DIR=str(repo / ".git"), GIT_WORK_TREE=str(repo), TZ=zone):
                    release.documentation("HEAD", output)
                archives.append((output / "operator-documentation.zip").read_bytes())
            self.assertEqual(archives[0], archives[1])
