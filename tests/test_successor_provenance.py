"""Round-trip the release evidence without operating a remote workflow."""

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from cryptogenesis import codec
from qualification import repository_distribution as distribution, successor_qualification as gate
from tests.test_successor_qualification import (
    BASE, BRANCH, HEAD, PRODUCERS, REPO, SOURCE, TREE, capacity_files, comparison, example, signer_files,
)


class SuccessorProvenanceTests(TestCase):
    def setUp(self):
        self.pull = {"merged": True, "merge_commit_sha": SOURCE,
                     "head": {"sha": HEAD, "ref": BRANCH, "repo": {"full_name": REPO}},
                     "base": {"ref": "main", "sha": BASE, "repo": {"full_name": REPO}}}
        self.commit = {"sha": SOURCE, "tree": {"sha": TREE}, "parents": [{"sha": BASE}, {"sha": HEAD}]}
        anchor = {"merged": True, "merge_commit_sha": BASE,
                  "head": {"sha": gate.ANCHOR_HEAD, "ref": gate.ANCHOR_BRANCH, "repo": {"full_name": REPO}},
                  "base": {"ref": "main", "sha": gate.FROZEN_SOURCE, "repo": {"full_name": REPO}}}
        self.pages = {"pulls/185": anchor, "pulls/187": self.pull, f"git/commits/{SOURCE}": self.commit,
                      f"git/commits/{HEAD}": {"sha": HEAD, "tree": {"sha": TREE}},
                      f"git/commits/{BASE}": {"sha": BASE, "tree": {"sha": gate.ANCHOR_TREE},
                                             "parents": [{"sha": gate.FROZEN_SOURCE}, {"sha": gate.ANCHOR_HEAD}]}}
        self.blobs, self.runs = {}, {}
        capacity, signer = capacity_files(), signer_files()
        for kind, (slug, _, _) in PRODUCERS.items():
            run, jobs, artifacts, source = example(kind)
            self.runs[kind] = run
            rid = run["id"]
            base = f"actions/runs/{rid}"
            event = run["event"]
            selector = f"actions/workflows/{slug}.yml/runs?event={event}&head_sha={source}&per_page=100"
            self.pages[selector] = [{"workflow_runs": [run]}, {"workflow_runs": [dict(run, id=rid-1)]}]
            self.pages[base] = run
            self.pages[base + "/attempts/2/jobs?per_page=100"] = [{"jobs": jobs[::-1]}]
            self.pages[base + "/artifacts?per_page=100"] = [
                {"artifacts": [dict(artifacts[0], name="retained-earlier-attempt")]},
                {"artifacts": artifacts[::-1]},
            ]
            for item in artifacts:
                if kind == "frozen":
                    files = {"comparison.json": codec.canonical(comparison())}
                elif kind == "capacity":
                    files = capacity
                elif "keyless" in item["name"]:
                    files = {"test-signer-availability-replay.json": signer["test-signer-availability-replay.json"]}
                else:
                    files = {"report.json": signer["report.json"]}
                buf = BytesIO()
                with ZipFile(buf, "w") as archive:
                    for name, data in files.items():
                        archive.writestr(name, data)
                raw = buf.getvalue()
                self.blobs[f"repos/{REPO}/actions/artifacts/{item['id']}/zip"] = raw
                item.update(size_in_bytes=len(raw), digest="sha256:" + sha256(raw).hexdigest())
        self.api = self.enterContext(patch.object(gate.D, "api", side_effect=self.api_response))
        self.transport = self.enterContext(patch.object(gate.D, "gh", side_effect=self.download))

    def api_response(self, path, *, pages=False):
        self.assertEqual(pages, isinstance(self.pages[path], list))
        return deepcopy(self.pages[path])

    def download(self, command, url, *, stdout, timeout=180):
        self.assertEqual(command, "api")
        self.assertGreater(timeout, 0)
        stdout.write(self.blobs[url])

    def test_retain_canonical_receipts_offline_and_recheck_before_publication(self):
        record = gate.collect(SOURCE, TREE)
        self.assertEqual(self.transport.call_count, 4)
        frozen = codec.loads(codec.canonical(record))
        self.api.reset_mock()
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            evidence = {"source": SOURCE, "tree": TREE, "repository": REPO,
                        "schema": "sovereign.repository-producers.v1", "supplemental_qualification": frozen}
            (directory / distribution.EVIDENCE).write_bytes(codec.canonical(evidence))
            self.assertEqual(distribution.check_successor_evidence(directory, SOURCE, TREE), evidence)
        self.api.assert_not_called()
        gate.recheck(frozen, SOURCE, TREE)
        self.assertEqual(self.transport.call_count, 4)
        self.runs["signer"]["run_attempt"] = 3
        self.pages["actions/runs/222/attempts/3/jobs?per_page=100"] = [{"jobs": []}]
        with self.assertRaises(ValueError):
            gate.recheck(frozen, SOURCE, TREE)

    def test_unmerged_stale_or_different_integration_refused(self):
        for target, fields in (
            (self.pages["pulls/185"], {"merge_commit_sha": SOURCE}),
            (self.pages["pulls/185"]["head"], {"sha": HEAD}),
            (self.pages[f"git/commits/{BASE}"], {"tree": {"sha": TREE}}),
            (self.pages[f"git/commits/{HEAD}"], {"tree": {"sha": gate.ANCHOR_TREE}}),
            (self.pull["base"], {"sha": gate.FROZEN_SOURCE}),
            (self.pull, {"merged": False}), (self.pull, {"merge_commit_sha": HEAD}),
            (self.pull["head"], {"ref": "other"}), (self.pull["base"], {"ref": "other"}),
            (self.commit, {"tree": {"sha": BASE}}), (self.commit, {"parents": [{"sha": HEAD}]}),
            (self.commit, {"parents": list(reversed(self.commit["parents"]))}),
        ):
            with patch.dict(target, fields), self.assertRaises(ValueError):
                gate.collect(SOURCE, TREE)
        self.transport.assert_not_called()

    def test_signed_followup_must_retain_both_ordered_parent_sets(self):
        record = gate.collect(SOURCE, TREE)
        for changed in ({"parents": [HEAD, BASE]}, {"pull_request": 185},
                        {"anchor": record["origins"]["anchor"] | {"parents": [HEAD, BASE]}},
                        {"anchor": record["origins"]["anchor"] | {"tree": TREE}}):
            with self.subTest(changed=changed), patch.dict(record["origins"], changed), self.assertRaises(ValueError):
                gate.verify(record, SOURCE, TREE)

    def test_latest_pending_dispatch_does_not_fall_back_to_old_success(self):
        older = self.runs["capacity"]
        latest = dict(older, id=800, html_url=f"https://github.com/{REPO}/actions/runs/800",
                      status="in_progress", conclusion=None)
        path = next(key for key in self.pages if "workflows/native-capacity" in key)
        self.pages[path][-1]["workflow_runs"].append(latest)
        self.pages["actions/runs/800"] = latest
        self.pages["actions/runs/800/attempts/2/jobs?per_page=100"] = [{"jobs": []}]
        self.pages["actions/runs/800/artifacts?per_page=100"] = [{"artifacts": []}]
        with self.assertRaises(ValueError):
            gate.collect(SOURCE, TREE)
        self.transport.assert_not_called()

    def test_each_download_is_measured_before_receipt_selection(self):
        for key, raw in self.blobs.items():
            with self.subTest(url=key), patch.dict(self.blobs, {key: raw[:-1] + bytes([raw[-1] ^ 1])}):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    gate.collect(SOURCE, TREE)

    def test_read_json_receipt_from_retained_actions_archive(self):
        run = self.runs["frozen"]
        name = "comparison.json"
        raw = codec.canonical(comparison())
        with TemporaryDirectory() as tmp:
            files, artifacts = gate._run_receipt(
                Path(tmp), HEAD, {"id": run["id"], "attempt": run["run_attempt"]},
                gate.SPEC, {gate.SPEC: {name: name}},
            )
        self.assertEqual(files, {name: (comparison(), sha256(raw).hexdigest())})
        self.assertEqual(artifacts[0]["name"], f"{gate.SPEC}-attempt-{run['run_attempt']}")

    def test_retained_receipts_and_artifact_provenance_are_rechecked(self):
        record = gate.collect(SOURCE, TREE)
        for group in PRODUCERS:
            copy = deepcopy(record)
            copy["receipts"][group].popitem()
            with self.assertRaises(ValueError):
                gate.verify(copy, SOURCE, TREE)
            copy = deepcopy(record)
            copy["origins"]["workflows"][group]["artifacts"][0]["digest"] = "sha256:" + "0" * 64
            with self.assertRaisesRegex(ValueError, "changed"):
                gate.recheck(copy, SOURCE, TREE)
        with self.assertRaises(ValueError):
            gate.verify(record, HEAD, TREE)
        with self.assertRaises(ValueError):
            gate.verify(record, SOURCE, BASE)

    def test_v333_lane_preserves_both_predecessors_and_refuses_substitution(self):
        self._exercise_lane(gate.MERGED_189)

    def test_wallet_repair_requires_merged_189_and_checks_all_earlier_anchors(self):
        self._exercise_lane(gate.V333_LANE)
        for target, change in ((self.pages["pulls/189"], {"merged": False}),
                               (self.pages["pulls/189"]["head"], {"sha": HEAD}),
                               (self.pages[f"git/commits/{gate.MERGE_189}"], {"parents": []}),
                               (self.pages[f"git/commits/{gate.HEAD_189}"], {"tree": {"sha": TREE}})):
            with patch.dict(target, change), self.assertRaises(ValueError):
                gate.collect(SOURCE, TREE, lane=gate.V333_LANE)

    def _exercise_lane(self, lane):
        self.pages[f"pulls/{lane.pull_request}"] = self.pull
        if lane == gate.V333_LANE:
            self.pages["pulls/189"] = {
                "merged": True, "merge_commit_sha": gate.MERGE_189,
                "head": {"sha": gate.HEAD_189, "ref": lane.branch, "repo": {"full_name": REPO}},
                "base": {"sha": gate.V333_BASE, "ref": "main", "repo": {"full_name": REPO}},
            }
            self.pages[f"git/commits/{gate.MERGE_189}"] = {
                "sha": gate.MERGE_189, "tree": {"sha": gate.TREE_189},
                "parents": [{"sha": gate.V333_BASE}, {"sha": gate.HEAD_189}]}
            self.pages[f"git/commits/{gate.HEAD_189}"] = {"sha": gate.HEAD_189, "tree": {"sha": gate.TREE_189}}
        self.pull["base"]["sha"] = lane.base
        self.pull["head"]["ref"] = lane.branch
        self.commit["parents"] = [{"sha": lane.base}, {"sha": HEAD}]
        self.pages["pulls/187"] = {
            "merged": True, "merge_commit_sha": gate.V333_BASE,
            "head": {"sha": gate.V333_BASE_HEAD, "ref": BRANCH, "repo": {"full_name": REPO}},
            "base": {"sha": BASE, "ref": "main", "repo": {"full_name": REPO}},
        }
        self.pages[f"git/commits/{gate.V333_BASE}"] = {
            "sha": gate.V333_BASE, "tree": {"sha": gate.V333_BASE_TREE},
            "parents": [{"sha": BASE}, {"sha": gate.V333_BASE_HEAD}],
        }
        self.pages[f"git/commits/{gate.V333_BASE_HEAD}"] = {
            "sha": gate.V333_BASE_HEAD, "tree": {"sha": gate.V333_BASE_TREE},
        }
        run = self.runs["frozen"]
        run["head_branch"] = lane.branch
        preview = comparison()
        preview["base"] = lane.base
        preview["prospective_merge"]["parents"] = [lane.base, HEAD]
        item = self.pages[f"actions/runs/{run['id']}/artifacts?per_page=100"][-1]["artifacts"][0]
        buf = BytesIO()
        with ZipFile(buf, "w") as archive:
            archive.writestr("comparison.json", codec.canonical(preview))
        raw = buf.getvalue()
        self.blobs[f"repos/{REPO}/actions/artifacts/{item['id']}/zip"] = raw
        item.update(size_in_bytes=len(raw), digest="sha256:" + sha256(raw).hexdigest())
        record = gate.collect(SOURCE, TREE, lane=lane)
        self.assertEqual(record["origins"]["pull_request"], lane.pull_request)
        self.assertEqual(record["origins"]["anchor"], gate.lane_anchor(lane))
        gate.verify(record, SOURCE, TREE, lane=lane)
        gate.recheck(record, SOURCE, TREE, lane=lane)
        with self.assertRaises(ValueError):
            gate.verify(record, SOURCE, TREE)
        for change in ({"pull_request": 187}, {"base": BASE}, {"parents": [HEAD, gate.V333_BASE]},
                       {"anchor": {**gate.lane_anchor(lane), "tree": TREE}}):
            with patch.dict(record["origins"], change), self.assertRaises(ValueError):
                gate.verify(record, SOURCE, TREE, lane=lane)
        for target, change in ((self.pages["pulls/187"], {"merged": False}),
                               (self.pull["head"], {"ref": BRANCH}),
                               (self.commit, {"parents": [{"sha": HEAD}, {"sha": gate.V333_BASE}]}),
                               (self.pages[f"git/commits/{gate.V333_BASE_HEAD}"], {"tree": {"sha": TREE}})):
            with patch.dict(target, change), self.assertRaises(ValueError):
                gate.collect(SOURCE, TREE, lane=lane)
