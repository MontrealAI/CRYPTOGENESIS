"""Verify source, attempt and artifact binding for successor-only qualification."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import codec
from qualification import successor_qualification as gate
from qualification.repository_release_identity import RepositoryReleaseIdentity


FROZEN_SOURCE = "c4b9bc20eb512938558f92bdaea3064f256c12fe"
BASE = "26253db1e6ec0281b60bffbdd6e66d3dcb3f92f2"
HEAD = "a" * 40
SOURCE = "b" * 40
TREE = "c" * 40
MERGE = "d" * 40
REPO = "MontrealAI/CRYPTOGENESIS"
BRANCH = "repair/docket-184-stellar-roster"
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
        "canonical_pre_integration": {"commit": FROZEN_SOURCE},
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
        changed = comparison() | {"canonical_pre_integration": {"commit": BASE}}
        with self.assertRaises(ValueError):
            gate.check_frozen(changed, BASE, HEAD, TREE)

    def test_historical_comparison_requires_the_original_head_and_tree(self):
        old = comparison() | {"base": FROZEN_SOURCE, "head": gate.ANCHOR_HEAD, "prospective_merge": {
            "commit": MERGE, "tree": gate.ANCHOR_TREE, "parents": [FROZEN_SOURCE, gate.ANCHOR_HEAD]}}
        gate.check_frozen(old, FROZEN_SOURCE, gate.ANCHOR_HEAD, gate.ANCHOR_TREE)
        old["prospective_merge"]["tree"] = TREE
        with self.assertRaises(ValueError):
            gate.check_frozen(old, FROZEN_SOURCE, gate.ANCHOR_HEAD, TREE)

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
    return {"chain_id": commitment("a"), "height": height,
            "state_root": codec.digest("fixture-state", height), "tip": codec.digest("fixture-tip", height)}


def seats(numbers):
    return ["seat-" + number for number in numbers]


def rotation_blocks():
    # Each list records the actual signers in that phase. Some prevoters
    # did not sign the application certificate, but still performed a duty.
    committees = [seats("0123"), seats("01256"), seats("0356")]
    phases = [
        ("register eligibility", "012", "012", "012"),
        ("register eligibility", "013", "012", "012"),
        ("register eligibility", "012", "012", "012"),
        ("commit entropy", "012", "012", "012"),
        ("rotate committee", "012", "012", "012"),
        ("resume quorum and settle the queued transfer", "0156", "0125", "0125"),
        ("commit entropy", "0125", "0125", "0125"),
        ("rotate committee with a queued payment", "0256", "0125", "0125"),
        ("settle the same payment after cutover", "035", "035", "035"),
        ("retire inactive role", "035", "035", "035"),
        ("rotate an active validator's dual-family keys", "035", "035", "035"),
        ("settle using the new two-family validator policy", "056", "056", "056"),
    ]
    blocks = []
    epoch = 0
    for height, (operation, prevote, precommit, application) in enumerate(phases, 1):
        outgoing = committees[epoch]
        if height in (5, 8):
            epoch += 1
        blocks.append({
            "height": height, "operation": operation, "checkpoint": checkpoint(height), "election_epoch": epoch,
            "eligible": min(4 + height, 7) if height < 10 else 6,
            "outgoing": outgoing, "resulting": committees[epoch],
            "prevote_signers": seats(prevote), "precommit_signers": seats(precommit),
            "application_signers": seats(application), "proof_wire_bytes": 300000, "submission_to_retention_ms": 10,
        })
    return blocks


def duty_checkpoint(height):
    pin = checkpoint(height)
    pin["block_id"] = pin.pop("tip")
    return pin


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
    blocks = rotation_blocks()
    rotation = {
        "source": SOURCE, "tree": TREE, "checkpoint": checkpoint(12), "hosts": 1, "administrators": 1,
        "peer_instances": 7, "keyless_replay": True, "retired_tls_leaf_fenced": True, "retired_restart_refused": True,
        "prior_keys_refused_post_rotation": True, "blocks": blocks,
        "permanently_exited": "seat-1", "rotated_active_role": "seat-0",
    }
    signers = [set(row["prevote_signers"] + row["precommit_signers"] + row["application_signers"]) for row in blocks]
    handoffs = [
        {"height": 5, "parent": checkpoint(4)["tip"], "block_id": checkpoint(5)["tip"],
         "from_epoch": 0, "to_epoch": 1, "changed_membership": True,
         "joined_roles": seats("56"), "departing_roles": seats("3"),
         "outgoing_certifiers": seats("012"), "incoming_handoff_approvers": seats("0125")},
        {"height": 8, "parent": checkpoint(7)["tip"], "block_id": checkpoint(8)["tip"],
         "from_epoch": 1, "to_epoch": 2, "changed_membership": True,
         "joined_roles": seats("3"), "departing_roles": seats("12"),
         "outgoing_certifiers": seats("0125"), "incoming_handoff_approvers": seats("035")},
    ]
    duties = {
        "schema": "sovereign.validator-certificate-duties.v1", "terminal_checkpoint": duty_checkpoint(12),
        "first_checkpoint": duty_checkpoint(3), "certified_committee_handoffs": handoffs,
        "checkpoint_witness_signatures_verified": True, "distinct_certified_roles": len(set.union(*signers)),
        "changed_selection_epochs_with_certified_duty": [1, 2],
        "authenticated_role_block_duties": sum(map(len, signers)),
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

    def test_enrollment_does_not_require_all_seven_peers_to_have_certified(self):
        files = capacity_files()
        runtime = codec.loads(files["runtime-committee-report.json"])
        duties = codec.loads(files["runtime-committee-duties.json"])
        self.assertEqual(runtime["peer_instances"], 7)
        self.assertEqual(duties["distinct_certified_roles"], 6)
        self.assertEqual(duties["authenticated_role_block_duties"], 42)
        gate._capacity(files, SOURCE, TREE)

    def test_block_sequence_and_individual_phase_quorums_must_match_the_outgoing_committee(self):
        path = "runtime-committee-report.json"
        files = capacity_files()
        for case, change in (
            ("misordered blocks", lambda rows: rows.reverse()),
            ("duplicate signer", lambda rows: rows[0]["application_signers"].append("seat-2")),
            ("signer from a later committee", lambda rows: rows[1].update(prevote_signers=seats("015"))),
            ("missing prevote quorum", lambda rows: rows[0]["prevote_signers"].pop()),
            ("missing precommit quorum", lambda rows: rows[5]["precommit_signers"].pop()),
            ("missing application quorum", lambda rows: rows[8]["application_signers"].pop()),
        ):
            runtime = codec.loads(files[path])
            change(runtime["blocks"])
            with self.subTest(case=case), self.assertRaises(ValueError):
                gate._capacity(files | {path: codec.canonical(runtime)}, SOURCE, TREE)

    def test_handoff_must_bind_the_same_parent_committee_and_new_members(self):
        path = "runtime-committee-duties.json"
        files = capacity_files()
        for index, change in (
            (0, {"parent": checkpoint(3)["tip"]}),
            (1, {"block_id": checkpoint(9)["tip"]}),
            (0, {"to_epoch": 2}),
            (1, {"departing_roles": seats("2")}),
            (0, {"joined_roles": seats("45")}),
            (1, {"outgoing_certifiers": seats("0156")}),
            (0, {"incoming_handoff_approvers": seats("012")}),
            (1, {"incoming_handoff_approvers": seats("015")}),
        ):
            duties = codec.loads(files[path])
            duties["certified_committee_handoffs"][index].update(change)
            with self.subTest(index=index, change=change), self.assertRaises(ValueError):
                gate._capacity(files | {path: codec.canonical(duties)}, SOURCE, TREE)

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
            ("runtime-committee-duties", "distinct_certified_roles", 7),
            ("runtime-committee-duties", "authenticated_role_block_duties", 41),
            ("runtime-committee-duties", "changed_selection_epochs_with_certified_duty", [1]),
            ("runtime-committee-duties", "first_checkpoint", checkpoint(2)),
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
