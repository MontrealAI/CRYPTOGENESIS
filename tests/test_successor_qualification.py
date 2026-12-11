"""Verify source, attempt and artifact binding for successor-only qualification."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import codec
from qualification import successor_qualification as gate
from qualification.repository_release_identity import RepositoryReleaseIdentity


BASE = "c4b9bc20eb512938558f92bdaea3064f256c12fe"
HEAD = "a" * 40
SOURCE = "b" * 40
TREE = "c" * 40
MERGE = "d" * 40
REPO = "MontrealAI/CRYPTOGENESIS"
BRANCH = "integration/genesis-transcendence-184"
SITE = "2a7e17441fa905f6eb1e3b9ff6e438e6a8c75ecd5e9ff529a7bac3e2ea7aef02"

# Keep the test inventory separate from the implementation. Attempt 2 exercises
# qualified reruns whose earlier artifacts must not satisfy this attempt.
PRODUCERS = {
    "capacity": ("native-capacity-prequalification", ["qualify-local"],
                 ["native-capacity-prequalification-attempt-2"]),
    "signer": ("test-signer-availability", ["observe", "replay"],
               ["test-signer-availability-attempt-2", "test-signer-availability-keyless-attempt-2"]),
    "frozen": ("frozen-specification-review", ["exact-prospective-merge"], ["frozen-specification-review-attempt-2"]),
}


def example(kind):
    name, labels, products = PRODUCERS[kind]
    number = {"capacity": 111, "signer": 222, "frozen": 333}[kind]
    source = HEAD if kind == "frozen" else SOURCE
    url = f"https://github.com/{REPO}/actions/runs/{number}"
    run = {
        "id": number, "path": f".github/workflows/{name}.yml", "run_attempt": 2, "html_url": url,
        "head_sha": source, "head_branch": BRANCH if kind == "frozen" else "main",
        "event": "pull_request" if kind == "frozen" else "workflow_dispatch",
        "repository": {"full_name": REPO}, "head_repository": {"full_name": REPO},
        "status": "completed", "conclusion": "success",
    }
    jobs = [{"name": label, "id": i, "run_id": number, "run_attempt": 2, "head_sha": source,
             "status": "completed", "conclusion": "success", "html_url": f"{url}/job/{i}"}
            for i, label in enumerate(labels, start=number * 10)]
    artifacts = [{"name": item, "id": i, "expired": False, "size_in_bytes": 1234,
                  "digest": "sha256:" + sha256(item.encode()).hexdigest(),
                  "workflow_run": {"id": number, "head_sha": source}}
                 for i, item in enumerate(products, start=number * 100)]
    return run, jobs, artifacts, source


def comparison():
    return {
        "schema": "sovereign.frozen-specification-review.v1",
        "canonical_pre_integration": {"commit": BASE},
        "prospective_merge": {"commit": MERGE, "tree": TREE, "parents": [BASE, HEAD]},
        "base": BASE, "head": HEAD, "zero_drift": True, "tracked_specification_zero_drift": True,
        "canonical_drift": [], "post_freeze_zero_drift": False,
        "post_freeze_drift": [{"path": "README.md", "change": "modified"}],
        "rendered_site": {"zero_drift": True, "baseline_files": 100, "candidate_files": 100,
                          "baseline_sha256": SITE, "candidate_sha256": SITE, "changes": []},
        "independent_baseline_accepted": False, "independent_review_accepted": False,
        "merge_authorized": False, "publication_authorized": False, "financial_activation": False,
    }


class SuccessorRunTests(TestCase):
    def test_complete_inventory_in_any_api_order(self):
        for kind in PRODUCERS:
            with self.subTest(kind=kind):
                run, jobs, artifacts, source = example(kind)
                gate.check_run(kind, run, jobs[::-1], artifacts[::-1], source)

    def test_first_frozen_attempt_retains_the_original_producer_name(self):
        run, jobs, artifacts, source = example("frozen")
        run["run_attempt"] = jobs[0]["run_attempt"] = 1
        artifacts[0]["name"] = "frozen-specification-review"
        gate.check_run("frozen", run, jobs, artifacts, source)

    def test_consistent_evidence_for_another_source_does_not_qualify(self):
        for kind in PRODUCERS:
            run, jobs, artifacts, _ = example(kind)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                gate.check_run(kind, run, jobs, artifacts, TREE)

    def test_wrong_workflow_identity_or_pending_status(self):
        changes = [
            {"id": 0}, {"run_attempt": 0}, {"html_url": "https://github.com/other/CRYPTOGENESIS/actions/runs/1"},
            {"path": ".github/workflows/qualification.yml"},
            {"head_sha": TREE}, {"head_branch": "staging"}, {"event": "push"},
            {"head_repository": {"full_name": "other/CRYPTOGENESIS"}},
            {"repository": {"full_name": "other/CRYPTOGENESIS"}},
            {"conclusion": "failure"}, {"status": "in_progress"},
        ]
        for kind in PRODUCERS:
            run, jobs, artifacts, source = example(kind)
            for update in changes:
                with self.subTest(kind=kind, update=update), self.assertRaises(ValueError):
                    gate.check_run(kind, run | update, jobs, artifacts, source)

    def test_draft_runtime_results_cannot_replace_canonical_dispatch(self):
        for kind in ("capacity", "signer"):
            run, jobs, artifacts, source = example(kind)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                gate.check_run(kind, run | {"event": "pull_request", "head_branch": BRANCH},
                               jobs, artifacts, source)
        run, jobs, artifacts, source = example("frozen")
        with self.assertRaises(ValueError):
            gate.check_run("frozen", run | {"event": "workflow_dispatch", "head_branch": "main"},
                           jobs, artifacts, source)

    def test_missing_duplicate_or_changed_job(self):
        run, jobs, artifacts, source = example("signer")
        for changed in (jobs[:1], jobs + jobs[:1], [jobs[0], jobs[0] | {"id": jobs[1]["id"]}],
                        [jobs[0], jobs[1] | {"id": jobs[0]["id"]}]):
            with self.subTest(jobs=changed), self.assertRaises(ValueError):
                gate.check_run("signer", run, changed, artifacts, source)

    def test_each_required_job_must_succeed_on_the_same_source_and_attempt(self):
        for kind in PRODUCERS:
            run, jobs, artifacts, source = example(kind)
            for i, job in enumerate(jobs):
                for update in ({"run_id": 90}, {"run_attempt": 1}, {"head_sha": TREE}, {"id": 0},
                               {"name": "renamed"}, {"status": "queued"}, {"conclusion": "skipped"},
                               {"conclusion": "failure"}, {"conclusion": "cancelled"}):
                    changed = jobs.copy()
                    changed[i] = job | update
                    with self.subTest(kind=kind, job=job["name"], update=update), self.assertRaises(ValueError):
                        gate.check_run(kind, run, changed, artifacts, source)

    def test_missing_wrong_attempt_or_ambiguous_artifact(self):
        for kind in PRODUCERS:
            run, jobs, artifacts, source = example(kind)
            for changed in (artifacts[:-1], artifacts + [artifacts[0] | {"id": 9021}]):
                with self.subTest(kind=kind, count=len(changed)), self.assertRaises(ValueError):
                    gate.check_run(kind, run, jobs, changed, source)
            old = [item | {"name": item["name"].replace("-attempt-2", "-attempt-1")} for item in artifacts]
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                gate.check_run(kind, run, jobs, old, source)

    def test_frozen_rerun_cannot_reuse_an_unscoped_comparison(self):
        run, jobs, artifacts, source = example("frozen")
        artifacts[0]["name"] = "frozen-specification-review"
        with self.assertRaises(ValueError):
            gate.check_run("frozen", run, jobs, artifacts, source)

    def test_each_artifact_requires_a_current_attached_byte_commitment(self):
        for kind in PRODUCERS:
            run, jobs, artifacts, source = example(kind)
            for i, artifact in enumerate(artifacts):
                link = artifact["workflow_run"]
                for update in ({"expired": True}, {"size_in_bytes": 0}, {"digest": "f" * 64},
                               {"size_in_bytes": 128 * 1024 * 1024 + 1}, {"id": True},
                               {"digest": "sha256:" + "Z" * 64}, {"digest": "sha256:" + "0" * 63},
                               {"id": 0}, {"workflow_run": link | {"id": 90}},
                               {"workflow_run": link | {"head_sha": TREE}}):
                    changed = artifacts.copy()
                    changed[i] = artifact | update
                    with self.subTest(kind=kind, artifact=i, update=update), self.assertRaises(ValueError):
                        gate.check_run(kind, run, jobs, changed, source)

    def test_signer_observation_and_recovery_need_distinct_artifact_ids(self):
        run, jobs, artifacts, source = example("signer")
        artifacts[1]["id"] = artifacts[0]["id"]
        with self.assertRaises(ValueError):
            gate.check_run("signer", run, jobs, artifacts, source)


class SuccessorFreezeTests(TestCase):
    def test_canonical_comparison_is_distinct_from_the_earlier_preview(self):
        gate.check_frozen(comparison(), BASE, HEAD, TREE)

    def test_frozen_identity_must_match_actual_tree_and_ordered_parents(self):
        review = comparison()
        merge = review["prospective_merge"]
        for update in ({"schema": "other"}, {"base": TREE}, {"head": SOURCE},
                       {"canonical_pre_integration": {"commit": HEAD}},
                       {"prospective_merge": merge | {"tree": HEAD}},
                       {"prospective_merge": merge | {"parents": [HEAD, BASE]}},
                       {"prospective_merge": merge | {"commit": "main"}}):
            with self.subTest(update=update), self.assertRaises(ValueError):
                gate.check_frozen(review | update, BASE, HEAD, TREE)

    def test_consistent_preview_for_another_merge_does_not_qualify(self):
        for supplied in ((SOURCE, HEAD, TREE), (BASE, SOURCE, TREE), (BASE, HEAD, SOURCE)):
            with self.subTest(supplied=supplied), self.assertRaises(ValueError):
                gate.check_frozen(comparison(), *supplied)

    def test_drift_is_not_overruled_by_summary_flags(self):
        for update in ({"tracked_specification_zero_drift": False}, {"zero_drift": False},
                       {"canonical_drift": [{"path": "docs/public-state.json"}]}):
            with self.subTest(update=update), self.assertRaises(ValueError):
                gate.check_frozen(comparison() | update, BASE, HEAD, TREE)
        for update in ({"zero_drift": False}, {"changes": [{"path": "index.html"}]},
                       {"candidate_files": 99}, {"baseline_files": 0, "candidate_files": 0},
                       {"candidate_sha256": "b" * 64}, {"candidate_sha256": "b" * 64, "baseline_sha256": "b" * 64},
                       {"baseline_files": 101, "candidate_files": 101},
                       {"candidate_sha256": "bad", "baseline_sha256": "bad"}):
            altered = comparison()
            altered["rendered_site"].update(update)
            with self.subTest(update=update), self.assertRaises(ValueError):
                gate.check_frozen(altered, BASE, HEAD, TREE)

    def test_a_site_comparison_never_grants_release_or_financial_authority(self):
        for field in ("independent_baseline_accepted", "independent_review_accepted", "merge_authorized",
                      "publication_authorized", "financial_activation"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                gate.check_frozen(comparison() | {field: True}, BASE, HEAD, TREE)


def commitment(digit):
    return ":".join([digit * 96] * 2)


def checkpoint(height):
    return {"chain_id": commitment("a"), "height": height, "state_root": commitment("b"), "tip": commitment("c")}


def capacity_files():
    cutover = {
        "source": SOURCE, "tree": TREE, "terminal_checkpoint": checkpoint(4),
        "keyless_restore": True, "foreign_genesis_rejected": True, "interrupted_enrollment_cleanup": True,
        "pinned_service_entrypoint_certified_payment": True, "restarted_native_signer_with_same_durable_store": True,
        "real_value_rewards_active": False,
        "retirement_cutover": {"departing_role_offline_at_certification": True,
                               "pre_retirement_cosignature_verified": True, "retired_startup_refused": True,
                               "survivor_restart_retained_revocation": True},
    }
    participation = {"checkpoint": checkpoint(4), "keyless": True, "escrow": 0, "seats": 4}
    rotation = {
        "source": SOURCE, "tree": TREE, "checkpoint": checkpoint(12), "hosts": 1, "administrators": 1,
        "peer_instances": 7, "keyless_replay": True, "retired_tls_leaf_fenced": True, "retired_restart_refused": True,
        "prior_keys_refused_post_rotation": True,
    }
    terminal = checkpoint(12)
    terminal["block_id"] = terminal.pop("tip")
    duties = {
        "schema": "sovereign.validator-certificate-duties.v1", "terminal_checkpoint": terminal,
        "checkpoint_witness_signatures_verified": True, "distinct_certified_roles": 7,
        "changed_selection_epochs_with_certified_duty": [1, 2], "authenticated_role_block_duties": 12,
        "certificate_duties_sha256": "3" * 64, "live_instances_verified": False,
        "physical_independence_verified": False, "independent_acceptance_verified": False, "production_authorized": False,
    }
    return {"installed-wheel.sha256": (("e" * 64) + "  cryptogenesis_omega-1.1.0-py3-none-any.whl\n").encode(),
            "source-tree.txt": f"{SOURCE} {TREE}\n".encode(),
            "operator-cutover.json": codec.canonical(cutover),
            "certificate-participation.json": codec.canonical(participation),
            "runtime-committee-report.json": codec.canonical(rotation),
            "runtime-committee-duties.json": codec.canonical(duties)}


def signer_files():
    common = {"source": SOURCE, "tree": TREE, "production_authority": False, "financial_activation": False,
              "approval_authority": False, "promotion_authority": False, "reward_authority": False,
              "review_status": "awaiting-independent-review"}
    report = codec.canonical({
        **common, "schema": "sovereign.test-signer-availability.v1", "native_asset": {"symbol": "TEST", "decimals": 0},
        "enrolled_signers": 4, "quorum": 3, "terminal": checkpoint(2),
        "halt": {"signers": 2, "certified_blocks": 0, "minimum_ms": 18500, "elapsed_ms": 18510,
                 "queued_transaction": commitment("d")},
        "resume": {"signers": 3, "certified_transaction": commitment("d")},
    }) + b"\n"
    replay = {**common, "schema": "sovereign.test-signer-availability-replay.v1",
              "report_sha256": sha256(report).hexdigest(), "keyless": True, "checkpoint": checkpoint(2)}
    return {"report.json": report, "test-signer-availability-replay.json": codec.canonical(replay)}


class SupplementalRuntimeTests(TestCase):
    def test_cross_checked_runtime_evidence(self):
        gate._capacity(capacity_files(), SOURCE, TREE)
        gate._signer(signer_files(), SOURCE, TREE)

    def test_capacity_receipts_must_agree_and_limit_their_claims(self):
        for name, key, value in (
            ("operator-cutover", "tree", HEAD),
            ("operator-cutover", "real_value_rewards_active", True),
            ("operator-cutover", "keyless_restore", False),
            ("certificate-participation", "checkpoint", checkpoint(3)),
            ("certificate-participation", "escrow", 1),
            ("certificate-participation", "escrow", False),
            ("runtime-committee-report", "source", HEAD),
            ("runtime-committee-report", "prior_keys_refused_post_rotation", False),
            ("runtime-committee-duties", "distinct_certified_roles", 6),
            ("runtime-committee-duties", "changed_selection_epochs_with_certified_duty", [1]),
            ("runtime-committee-duties", "checkpoint_witness_signatures_verified", False),
            ("runtime-committee-duties", "physical_independence_verified", True),
            ("runtime-committee-duties", "production_authorized", True),
        ):
            files = capacity_files()
            path = name + ".json"
            files[path] = codec.canonical(codec.loads(files[path]) | {key: value})
            with self.subTest(name=name, key=key), self.assertRaises(ValueError):
                gate._capacity(files, SOURCE, TREE)
        with self.assertRaises(ValueError):
            gate._capacity(capacity_files(), SOURCE, HEAD)

    def test_signer_replay_must_bind_the_exact_observation_and_source(self):
        for key, value in (("report_sha256", "1" * 64), ("source", HEAD), ("tree", MERGE), ("keyless", False),
                           ("checkpoint", checkpoint(1)), ("approval_authority", True), ("reward_authority", True)):
            files = signer_files()
            replay = "test-signer-availability-replay.json"
            files[replay] = codec.canonical(codec.loads(files[replay]) | {key: value})
            with self.subTest(key=key), self.assertRaises(ValueError):
                gate._signer(files, SOURCE, TREE)

    def test_rehashed_report_cannot_substitute_a_different_halt_or_resumption(self):
        for part, key, value in (("halt", "elapsed_ms", 18000), ("halt", "minimum_ms", 1),
                                 ("halt", "certified_blocks", 1), ("halt", "certified_blocks", False),
                                 ("resume", "signers", 2), ("resume", "certified_transaction", commitment("e")),
                                 ("native_asset", "symbol", "SOV")):
            files = signer_files()
            report = codec.loads(files["report.json"])
            report[part][key] = value
            files["report.json"] = codec.canonical(report)
            replay = "test-signer-availability-replay.json"
            files[replay] = codec.canonical(codec.loads(files[replay]) | {
                "report_sha256": sha256(files["report.json"]).hexdigest(),
            })
            with self.subTest(part=part, key=key), self.assertRaises(ValueError):
                gate._signer(files, SOURCE, TREE)

    def test_matching_shortened_replays_do_not_prove_the_expected_work(self):
        files = capacity_files()
        for name, field in (("operator-cutover.json", "terminal_checkpoint"),
                            ("certificate-participation.json", "checkpoint")):
            files[name] = codec.canonical(codec.loads(files[name]) | {field: checkpoint(3)})
        with self.assertRaises(ValueError):
            gate._capacity(files, SOURCE, TREE)

        files = signer_files()
        files["report.json"] = codec.canonical(codec.loads(files["report.json"]) | {"terminal": checkpoint(1)})
        replay = "test-signer-availability-replay.json"
        files[replay] = codec.canonical(codec.loads(files[replay]) | {
            "checkpoint": checkpoint(1), "report_sha256": sha256(files["report.json"]).hexdigest(),
        })
        with self.assertRaises(ValueError):
            gate._signer(files, SOURCE, TREE)


class CanonicalExtrasTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.ids = {gate.PROSPECTIVE: 333, gate.CANONICAL_SPEC: 444, gate.CAPACITY_KEY: 111,
                    gate.SIGNER_KEY: 222, gate.INTEL_KEY: 555}
        self.core = {"origins": {"head": HEAD, "workflows": {
            kind: {"run": {"id": example(kind)[0]["id"]}} for kind in PRODUCERS}},
            "receipts": {"frozen": {"comparison.json": codec.canonical(comparison()).hex()},
                         "capacity": {name: data.hex() for name, data in capacity_files().items()}}}
        self.enterContext(patch.object(gate.D, "api", return_value={
            "sha": MERGE, "tree": {"sha": TREE}, "parents": [{"sha": BASE}, {"sha": HEAD}]}))
        self.run = self.enterContext(patch.object(gate, "successful_run", return_value={"id": 444}))
        canonical = comparison()
        canonical["prospective_merge"]["commit"] = SOURCE
        self.archive = self.enterContext(patch.object(gate, "_run_receipt", return_value=(
            {"comparison.json": (canonical, "a" * 64)}, [{"id": 700}])))
        self.intel = self.enterContext(patch.object(gate, "intel_install", return_value={"run": {"id": 555}}))

    def qualify(self, **changes):
        options = {"identity": RepositoryReleaseIdentity("sovereign-v1.1.0"),
                   "wheel_sha256": "e" * 64, "macos_sha256": "b" * 64, "selected": self.ids}
        return gate.canonical_extras(self.directory, SOURCE, TREE, self.core, **(options | changes))

    def test_both_trees_and_the_exact_installed_wheel_are_bound(self):
        record = self.qualify()
        self.assertEqual(record["runs"], self.ids)
        self.assertEqual(record["canonical_frozen"]["comparison"]["prospective_merge"]["commit"], SOURCE)
        self.assertEqual(record["installed_wheel_sha256"], "e" * 64)
        self.run.assert_called_once_with(444, gate.SPEC, SOURCE, "main", "workflow_dispatch",
                                         ("exact-prospective-merge",))
        self.assertEqual(self.intel.call_args.args[3:4], (555,))
        with self.assertRaisesRegex(ValueError, "did not exercise the published wheel"):
            self.qualify(wheel_sha256="f" * 64)

    def test_missing_or_superseded_core_inputs_fail_before_extra_rehearsals(self):
        for wrong in ({}, self.ids | {gate.PROSPECTIVE: 1000}, dict.fromkeys(self.ids, 333)):
            with self.subTest(selected=wrong), self.assertRaisesRegex(ValueError, "IDs differ"):
                self.qualify(selected=wrong)
        self.intel.assert_not_called()
