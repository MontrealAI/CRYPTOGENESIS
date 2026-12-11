"""Bind successor release evidence to a qualified Git tree and Actions attempts."""

from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import urlencode

from cryptogenesis.research_storage import read_bounded
from qualification import testnet_prerelease as D

DOCKET_PR = 185
FROZEN_SOURCE = "c4b9bc20eb512938558f92bdaea3064f256c12fe"
BRANCH = "integration/genesis-transcendence-184"
PREFIX = f"https://github.com/{D.REPO}/actions/runs/"
DIGEST = re.compile(r"[0-9a-f]{64}")
GIT_SHA = re.compile(r"[0-9a-f]{40}")
WHEEL_NAME = re.compile(r"cryptogenesis_omega-[0-9]+\.[0-9]+\.[0-9]+-py3-none-any\.whl")
MAX_RECEIPT = 4 * 1024 * 1024
SPEC = "frozen-specification-review"
CAPACITY = "native-capacity-prequalification"
SIGNER = "test-signer-availability"
INTEL = "wallet-macos-intel"
PROSPECTIVE = "prospective_specification"
CANONICAL_SPEC = "canonical_specification"
CAPACITY_KEY = "native_capacity"
SIGNER_KEY = "signer_availability"
INTEL_KEY = "intel_wallet"
REQUIRED = (PROSPECTIVE, CANONICAL_SPEC, CAPACITY_KEY, SIGNER_KEY, INTEL_KEY)


def require_latest_run(identifier, workflow, source, branch, event):
    query = urlencode({"head_sha": source, "branch": branch, "event": event, "per_page": 100})
    pages = D.api(f"actions/workflows/{workflow}.yml/runs?{query}", pages=True)
    candidates = [
        row for page in pages for row in page["workflow_runs"]
        if (row["path"], row["head_sha"], row["head_branch"], row["event"])
        == (f".github/workflows/{workflow}.yml", source, branch, event)
        and all(row[field]["full_name"] == D.REPO for field in ("repository", "head_repository"))
    ]
    D.checked(candidates and max(D.positive_id(row["id"]) for row in candidates) == identifier,
              f"missing or superseded successor run: {workflow}")


def successful_run(identifier, workflow, source, branch, event, jobs):
    """Read successful jobs from the exact run, selecting its current attempt."""
    identifier = D.positive_id(identifier)
    run = D.api(f"actions/runs/{identifier}")
    D.checked((run["id"], run["path"], run["head_sha"], run["head_branch"], run["event"],
               run["html_url"], run["status"], run["conclusion"])
              == (identifier, f".github/workflows/{workflow}.yml", source, branch, event,
                  PREFIX + str(identifier), "completed", "success")
              and all(run[field]["full_name"] == D.REPO for field in ("repository", "head_repository")),
              f"wrong source, branch, repository or unsuccessful successor run: {workflow}")
    require_latest_run(identifier, workflow, source, branch, event)
    attempt = D.positive_id(run["run_attempt"])
    pages = D.api(f"actions/runs/{identifier}/jobs?filter=latest&per_page=100", pages=True)
    available = [job for page in pages for job in page["jobs"]]
    selected = [job for job in available if job["name"] in jobs]
    D.checked(sorted(job["name"] for job in selected) == sorted(jobs)
              and len({job["id"] for job in selected}) == len(selected)
              and all((job["head_sha"], job["run_id"], job["run_attempt"], job["status"], job["conclusion"],
                       job["html_url"])
                      == (source, identifier, attempt, "completed", "success",
                          f"{PREFIX}{identifier}/job/{D.positive_id(job['id'])}") for job in selected),
              f"missing, stale or unsuccessful successor jobs: {workflow}")
    return {"id": identifier, "attempt": attempt, "url": run["html_url"],
            "jobs": sorted([{"id": job["id"], "name": job["name"], "url": job["html_url"],
                             "attempt": attempt, "conclusion": "success"} for job in selected],
                           key=lambda job: job["name"])}


def _run_receipt(directory, source, run, workflow, artifacts):
    export = directory / str(run["id"])
    export.mkdir()
    plan = {f"{name}-attempt-{run['attempt']}": (selection, None) for name, selection in artifacts.items()}
    records = D.collect_artifacts(source, {workflow: run}, export, {workflow: plan})
    documents = {}
    for selection in artifacts.values():
        for name in selection.values():
            raw = read_bounded(export / name, MAX_RECEIPT)
            documents[name] = (json.loads(raw) if name.endswith(".json") else raw.decode("ascii"),
                               sha256(raw).hexdigest())
    return documents, records


def _frozen(document, source, tree, head, parents, *, prospective):
    reviewed = document["prospective_merge"]
    D.checked(document["schema"] == "sovereign.frozen-specification-review.v1"
              and document["canonical_pre_integration"]["commit"] == FROZEN_SOURCE
              and document["head"] == head and document["base"] == parents[0]
              and reviewed["parents"] == parents and reviewed["tree"] == tree
              and GIT_SHA.fullmatch(reviewed["commit"])
              and (prospective or reviewed["commit"] == source)
              and document["canonical_drift"] == document["post_freeze_drift"] == []
              and all(document[field] is True for field in ("zero_drift", "tracked_specification_zero_drift",
                                                            "post_freeze_zero_drift")),
              "frozen specification receipt differs from the approved merge tree or has tracked drift")
    rendered = document["rendered_site"]
    D.checked(rendered["zero_drift"] is True and rendered["changes"] == []
              and type(rendered["candidate_files"]) is int and rendered["candidate_files"] > 0
              and rendered["candidate_files"] == rendered["baseline_files"]
              and rendered["candidate_sha256"] == rendered["baseline_sha256"]
              and DIGEST.fullmatch(rendered["candidate_sha256"]),
              "frozen specification receipt has missing or differing rendered bytes")
    return {"commit": reviewed["commit"], "rendered_files": rendered["candidate_files"],
            "rendered_sha256": rendered["candidate_sha256"]}


def _canonical_pr(source, tree):
    pull = D.api(f"pulls/{DOCKET_PR}")
    head = pull["head"]["sha"]
    D.checked(pull["number"] == DOCKET_PR and pull["merged"] is True
              and pull["merge_commit_sha"] == source and GIT_SHA.fullmatch(head)
              and pull["head"]["ref"] == BRANCH and pull["base"]["ref"] == "main"
              and all(pull[field]["repo"]["full_name"] == D.REPO for field in ("head", "base")),
              "canonical successor must be the protected merge of the reviewed integration PR")
    parents = D.git("show", "-s", "--format=%P", source).split()
    D.checked(len(parents) == 2 and parents[1] == head and D.git("rev-parse", source + "^{tree}") == tree,
              "canonical commit differs from the reviewed two-parent merge tree")
    return head, parents


def _canonical_frozen(directory, source, tree, head, parents, selected):
    paired = {}
    for key in (PROSPECTIVE, CANONICAL_SPEC):
        prospective = key == PROSPECTIVE
        run_source, branch, event = (head, BRANCH, "pull_request") if prospective else (
            source, "main", "workflow_dispatch")
        run = successful_run(selected[key], SPEC, run_source, branch, event, ("exact-prospective-merge",))
        files, artifacts = _run_receipt(directory, run_source, run, SPEC, {
            SPEC: {"comparison.json": "comparison.json"},
        })
        document, digest = files["comparison.json"]
        snapshot = _frozen(document, source, tree, head, parents, prospective=prospective)
        commit = D.api(f"git/commits/{snapshot['commit']}")
        D.checked(commit["sha"] == snapshot["commit"] and commit["tree"]["sha"] == tree
                  and [value["sha"] for value in commit["parents"]] == parents,
                  "documented comparison is not the resolved Git merge tree")
        paired[key] = {"run": run, "artifacts": artifacts, "receipt_sha256": digest, **snapshot}
    previous, canonical = paired[PROSPECTIVE], paired[CANONICAL_SPEC]
    D.checked((previous["rendered_sha256"], previous["rendered_files"])
              == (canonical["rendered_sha256"], canonical["rendered_files"]),
              "prospective and canonical rendered snapshots disagree")
    return paired


def _capacity(directory, source, tree, identifier, wheel_sha256):
    run = successful_run(identifier, CAPACITY, source, "main", "workflow_dispatch", ("qualify-local",))
    files, artifacts = _run_receipt(directory, source, run, CAPACITY, {CAPACITY: {
        "source-tree.txt": "source-tree.txt", "installed-wheel.sha256": "installed-wheel.sha256",
        "runtime-committee-report.json": "runtime-committee-report.json",
        "runtime-committee-duties.json": "runtime-committee-duties.json",
    }})
    run_report = files["runtime-committee-report.json"][0]
    duties = files["runtime-committee-duties.json"][0]
    wheel = files["installed-wheel.sha256"][0].split()
    D.checked(files["source-tree.txt"][0].split() == [source, tree]
              and len(wheel) == 2 and wheel[0] == wheel_sha256
              and WHEEL_NAME.fullmatch(Path(wheel[1]).name)
              and (run_report["source"], run_report["tree"]) == (source, tree)
              and run_report["hosts"] == run_report["administrators"] == 1
              and all(run_report[field] is True for field in ("keyless_replay", "retired_tls_leaf_fenced",
                                                              "prior_keys_refused_post_rotation"))
              and duties["terminal_checkpoint"] == {
                  "chain_id": run_report["checkpoint"]["chain_id"], "state_root": run_report["checkpoint"]["state_root"],
                  "height": run_report["checkpoint"]["height"], "block_id": run_report["checkpoint"]["tip"],
              }
              and duties["checkpoint_witness_signatures_verified"] is True
              and duties["production_authorized"] is False,
              "native capacity receipts differ from the exact local installed TEST runtime")
    return {"run": run, "artifacts": artifacts, "receipt_sha256": {name: row[1] for name, row in files.items()},
            "installed_test_wheel_sha256": wheel[0], "distribution_wheel_sha256": wheel_sha256,
            "checkpoint": run_report["checkpoint"]}


def _signer(directory, source, tree, identifier):
    run = successful_run(identifier, SIGNER, source, "main", "workflow_dispatch", ("observe", "replay"))
    files, artifacts = _run_receipt(directory, source, run, SIGNER, {
        SIGNER: {"report.json": "report.json"},
        SIGNER + "-keyless": {"test-signer-availability-replay.json": "test-signer-availability-replay.json"},
    })
    observed, digest = files["report.json"]
    replayed = files["test-signer-availability-replay.json"][0]
    D.checked(observed["schema"] == "sovereign.test-signer-availability.v1"
              and replayed["schema"] == "sovereign.test-signer-availability-replay.v1"
              and (observed["source"], observed["tree"]) == (replayed["source"], replayed["tree"]) == (source, tree)
              and replayed["keyless"] is True and replayed["report_sha256"] == digest
              and replayed["checkpoint"] == observed["terminal"]
              and observed["halt"]["certified_blocks"] == 0
              and observed["halt"]["queued_transaction"] == observed["resume"]["certified_transaction"],
              "signer availability receipts differ from the exact TEST halt, resume and keyless replay")
    return {"run": run, "artifacts": artifacts, "receipt_sha256": {name: row[1] for name, row in files.items()},
            "checkpoint": replayed["checkpoint"]}


def check_macos_identity(report, source, tree, architecture, identity, package_sha256):
    D.checked(report["schema"] == "sovereign.wallet.macos-installed-identity.v1"
              and (report["source_commit"], report["tree"], report["architecture"], report["archive_sha256"])
              == (source, tree, architecture, package_sha256)
              and all(report[field] == identity.package_version
                      for field in ("package_version", "bundle_short_version", "bundle_version"))
              and report["archive"] == f"SOVEREIGN-WALLET-{source[:12]}-macos.zip"
              and report["wheel"] == identity.wheel and DIGEST.fullmatch(report["wheel_sha256"]),
              f"{architecture} macOS install is not the exact-version distribution bundle")


def intel_install(directory, source, tree, identifier, identity, package_sha256, *, review=False):
    branch, event = (BRANCH, "pull_request") if review else ("main", "push")
    run = successful_run(identifier, INTEL, source, branch, event, ("macos-wallet",))
    files, artifacts = _run_receipt(directory, source, run, INTEL, {
        "sovereign-wallet-macos-intel-public": {"installed-identity.json": "installed-identity.json"},
    })
    report, digest = files["installed-identity.json"]
    check_macos_identity(report, source, tree, "x86_64", identity, package_sha256)
    return {"run": run, "artifacts": artifacts, "receipt_sha256": digest, "installed_identity": report}

def qualify(directory, source, tree, selected, *, identity, wheel_sha256, macos_sha256):
    D.checked(type(selected) is dict and selected.keys() == set(REQUIRED)
              and all(type(run) is int and run > 0 for run in selected.values())
              and len(set(selected.values())) == len(REQUIRED),
              "provide distinct exact successor run IDs for frozen, capacity, signer and Intel evidence")
    head, parents = _canonical_pr(source, tree)
    with TemporaryDirectory(dir=directory) as temporary:
        folder = Path(temporary)
        receipts = _canonical_frozen(folder, source, tree, head, parents, selected)
        receipts[CAPACITY_KEY] = _capacity(folder, source, tree, selected[CAPACITY_KEY], wheel_sha256)
        receipts[SIGNER_KEY] = _signer(folder, source, tree, selected[SIGNER_KEY])
        receipts[INTEL_KEY] = intel_install(folder, source, tree, selected[INTEL_KEY], identity, macos_sha256)
    return {"schema": "sovereign.successor-qualification.v1", "source": source, "tree": tree,
            "pull_request": DOCKET_PR, "head": head, "runs": selected, "receipts": receipts}
