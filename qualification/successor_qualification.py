"""Additional evidence for the GENESIS TRANSCENDENCE software distribution.

The PR comparison authenticates the prospective tree. The two runtime producers
must qualify the actual main commit. None of these grants operator authority.
"""

from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from cryptogenesis import codec
from qualification import testnet_prerelease as D

BASE = "c4b9bc20eb512938558f92bdaea3064f256c12fe"
BRANCH = "integration/genesis-transcendence-184"
SITE = "2a7e17441fa905f6eb1e3b9ff6e438e6a8c75ecd5e9ff529a7bac3e2ea7aef02"
SCHEMA = "sovereign.genesis-transcendence-qualification.v1"
PRODUCERS = {
    "frozen": ("frozen-specification-review", ("exact-prospective-merge",)),
    "capacity": ("native-capacity-prequalification", ("qualify-local",)),
    "signer": ("test-signer-availability", ("observe", "replay")),
}
CHECK = D.checked


def _positive(value):
    return type(value) is int and value > 0


def _hex(value, size=40):
    return type(value) is str and len(value) == size and re.fullmatch("[0-9a-f]+", value)


def _files(kind, attempt):
    suffix = f"-attempt-{attempt}"
    slug = PRODUCERS[kind][0]
    if kind == "frozen":
        return {slug if attempt == 1 else slug + suffix: ("comparison.json",)}
    if kind == "signer":
        return {slug + suffix: ("report.json",),
                slug + "-keyless" + suffix: ("test-signer-availability-replay.json",)}
    return {slug + suffix: ("source-tree.txt", "operator-cutover.json", "certificate-participation.json",
                            "runtime-committee-report.json", "runtime-committee-duties.json")}


def _success(row):
    return _positive(row["id"]) and row["status"] == "completed" and row["conclusion"] == "success"


def _inventory(rows, names):
    return (len(rows) == len(names) == len({r["id"] for r in rows})
            and {r["name"] for r in rows} == set(names))


def check_run(kind, run, jobs, artifacts, source):
    """Validate GH identities before opening an archive or trusting a receipt."""
    try:
        slug, required = PRODUCERS[kind]
        rid, attempt = run["id"], run["run_attempt"]
        branch, event = ("main", "workflow_dispatch") if kind != "frozen" else (BRANCH, "pull_request")
        CHECK(_hex(source) and _success(run) and _positive(attempt)
              and run["path"] == f".github/workflows/{slug}.yml"
              and run["repository"]["full_name"] == D.REPO == run["head_repository"]["full_name"]
              and run["head_sha"] == source and run["event"] == event and run["head_branch"] == branch
              and run["html_url"] == f"https://github.com/{D.REPO}/actions/runs/{rid}",
              f"unqualified {kind} producer")
        CHECK(_inventory(jobs, required) and all(
            _success(j) and j["head_sha"] == source and _positive(j["run_id"]) and j["run_id"] == rid
            and _positive(j["run_attempt"]) and j["run_attempt"] == attempt for j in jobs),
            f"unqualified {kind} jobs")
        CHECK(_inventory(artifacts, _files(kind, attempt)) and all(
            _positive(a["id"]) and a["expired"] is False and _positive(a["size_in_bytes"])
            and a["size_in_bytes"] <= 128 * 1024 * 1024
            and re.fullmatch("sha256:[0-9a-f]{64}", a["digest"])
            and _positive(a["workflow_run"]["id"]) and a["workflow_run"]["id"] == rid
            and a["workflow_run"]["head_sha"] == source for a in artifacts),
            f"unqualified {kind} artifacts")
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("malformed supplemental workflow evidence") from exc


def _flags(record, expected, *fields):
    return all(record[field] is expected for field in fields)


def check_frozen(review, base, head, tree):
    """Do not confuse the earlier historical preview with the canonical baseline."""
    try:
        merge, site = review["prospective_merge"], review["rendered_site"]
        CHECK(review["schema"] == "sovereign.frozen-specification-review.v1"
              and _hex(head) and _hex(tree) and _hex(merge["commit"])
              and review["canonical_pre_integration"]["commit"] == review["base"] == base == BASE
              and review["head"] == head and merge["parents"] == [base, head] and merge["tree"] == tree
              and _flags(review, True, "zero_drift", "tracked_specification_zero_drift")
              and review["canonical_drift"] == [] and site["zero_drift"] is True and site["changes"] == []
              and site["baseline_files"] == site["candidate_files"] == 100
              and site["baseline_sha256"] == site["candidate_sha256"] == SITE
              and _flags(review, False, "independent_baseline_accepted", "independent_review_accepted",
                         "merge_authorized", "publication_authorized", "financial_activation"),
              "prospective comparison differs from the frozen specification or integrated tree")
    except (KeyError, TypeError) as exc:
        raise ValueError("malformed prospective comparison") from exc


def _checkpoint(record):
    return (set(record) == {"chain_id", "height", "state_root", "tip"} and _positive(record["height"])
            and all(re.fullmatch(r"[0-9a-f]{96}:[0-9a-f]{96}", record[key])
                    for key in ("chain_id", "state_root", "tip")))


def _quorum(roles, roster):
    return (type(roles) is list and roles == sorted(set(roles)) and set(roles) <= roster
            and len(roles) >= 2 * len(roster) // 3 + 1)


def _committee_duties(runtime, duties):
    """Count a certified role once per block, even if it signed three phases.

    A running peer may never be selected, or may miss a phase. Compare the
    actual signer union with the separate replay of retained certificates.
    """
    blocks = runtime["blocks"]
    changes = duties["certified_committee_handoffs"]
    CHECK(runtime["peer_instances"] == 7 and len(blocks) == 12 and len(changes) == 2,
          "incomplete installed committee rehearsal")
    population = {f"seat-{n}" for n in range(7)}
    roster = {f"seat-{n}" for n in range(4)}
    observed, tips = set(), set()
    count, epoch = 0, 0
    for height, block in enumerate(blocks, 1):
        point = block["checkpoint"]
        CHECK(block["height"] == height and _checkpoint(point) and point["height"] == height
              and point["chain_id"] == runtime["checkpoint"]["chain_id"] and point["tip"] not in tips
              and block["outgoing"] == sorted(roster), "committee block order or parent roster differs")
        tips.add(point["tip"])
        phases = [block[key] for key in ("application_signers", "precommit_signers", "prevote_signers")]
        CHECK(all(_quorum(phase, roster) for phase in phases), "invalid outgoing certificate phase")
        participants = set().union(*phases)
        observed.update(participants)
        count += len(participants)
        if height in (5, 8):
            next_roster = set(block["resulting"])
            change = changes[epoch]
            CHECK(next_roster <= population and len(next_roster) == (5 if height == 5 else 4)
                  and change["changed_membership"] is True and change["height"] == height
                  and change["from_epoch"] == epoch and change["to_epoch"] == epoch + 1
                  and change["block_id"] == point["tip"] and change["parent"] == blocks[height - 2]["checkpoint"]["tip"]
                  and change["joined_roles"] == sorted(next_roster - roster)
                  and change["departing_roles"] == sorted(roster - next_roster)
                  and change["outgoing_certifiers"] == block["application_signers"]
                  and _quorum(change["incoming_handoff_approvers"], next_roster),
                  "recorded committee handoff differs from the installed rotation")
            roster, epoch = next_roster, epoch + 1
        CHECK(block["election_epoch"] == epoch and block["resulting"] == sorted(roster),
              "unexpected committee epoch or resulting roles")
    first = dict(blocks[2]["checkpoint"])
    first["block_id"] = first.pop("tip")
    CHECK(duties["first_checkpoint"] == first and blocks[-1]["checkpoint"] == runtime["checkpoint"]
          and duties["distinct_certified_roles"] == len(observed)
          and duties["authenticated_role_block_duties"] == count,
          "certificate participation differs from the installed phase signers")


def _capacity(files, source, tree):
    CHECK(files["source-tree.txt"] == f"{source} {tree}\n".encode(), "installed capacity source differs")
    cut = codec.loads(files["operator-cutover.json"])
    participation = codec.loads(files["certificate-participation.json"])
    runtime = codec.loads(files["runtime-committee-report.json"])
    duties = codec.loads(files["runtime-committee-duties.json"])
    CHECK(all(r["source"] == source and r["tree"] == tree for r in (cut, runtime))
          and _flags(cut, True, "keyless_restore", "foreign_genesis_rejected", "interrupted_enrollment_cleanup",
                     "pinned_service_entrypoint_certified_payment", "restarted_native_signer_with_same_durable_store")
          and cut["real_value_rewards_active"] is False
          and _flags(cut["retirement_cutover"], True, "departing_role_offline_at_certification",
                     "pre_retirement_cosignature_verified", "retired_startup_refused",
                     "survivor_restart_retained_revocation")
          and _checkpoint(cut["terminal_checkpoint"]) and cut["terminal_checkpoint"] == participation["checkpoint"]
          and cut["terminal_checkpoint"]["height"] == 4 and participation["keyless"] is True
          and type(participation["escrow"]) is int and participation["escrow"] == 0 and participation["seats"] == 4,
          "installed cutover or keyless participation evidence differs")
    checkpoint = dict(runtime["checkpoint"])
    CHECK(_checkpoint(checkpoint) and checkpoint["height"] == 12 and runtime["hosts"] == runtime["administrators"] == 1
          and _flags(runtime, True, "keyless_replay", "retired_tls_leaf_fenced", "retired_restart_refused",
                     "prior_keys_refused_post_rotation"), "installed rotation evidence differs")
    checkpoint["block_id"] = checkpoint.pop("tip")
    CHECK(duties["schema"] == "sovereign.validator-certificate-duties.v1"
          and duties["terminal_checkpoint"] == checkpoint and duties["checkpoint_witness_signatures_verified"] is True
          and duties["changed_selection_epochs_with_certified_duty"] == [1, 2]
          and _hex(duties["certificate_duties_sha256"], 64)
          and _flags(duties, False, "live_instances_verified", "physical_independence_verified",
                     "independent_acceptance_verified", "production_authorized"),
          "committee duties or local TEST evidence scope differs")
    _committee_duties(runtime, duties)


def _signer(files, source, tree):
    raw = files["report.json"]
    report = codec.loads(raw)
    replay = codec.loads(files["test-signer-availability-replay.json"])
    halt, resume = report["halt"], report["resume"]
    CHECK(report["schema"] == "sovereign.test-signer-availability.v1"
          and replay["schema"] == "sovereign.test-signer-availability-replay.v1"
          and all(r["source"] == source and r["tree"] == tree
                  and _flags(r, False, "production_authority", "financial_activation", "approval_authority",
                             "promotion_authority", "reward_authority") for r in (report, replay))
          and report["native_asset"] == {"symbol": "TEST", "decimals": 0}
          and report["enrolled_signers"] == 4 and halt["signers"] == 2
          and type(halt["certified_blocks"]) is int and halt["certified_blocks"] == 0
          and halt["minimum_ms"] == 18_500 and halt["elapsed_ms"] >= halt["minimum_ms"]
          and report["quorum"] == resume["signers"] == 3
          and re.fullmatch(r"[0-9a-f]{96}:[0-9a-f]{96}", halt["queued_transaction"])
          and halt["queued_transaction"] == resume["certified_transaction"]
          and replay["report_sha256"] == sha256(raw).hexdigest() and replay["keyless"] is True
          and _checkpoint(report["terminal"]) and report["terminal"]["height"] == 2
          and report["terminal"] == replay["checkpoint"],
          "TEST halt, resumed transaction or keyless replay differs")


def _rows(path, field):
    return [item for page in D.api(path, pages=True) for item in page[field]]


def _keep(row, fields):
    return {key: row[key] for key in fields.split()}


def _producer(kind, source):
    """Require the latest matching run, including a pending or failed retry."""
    slug = PRODUCERS[kind][0]
    branch, event = ("main", "workflow_dispatch") if kind != "frozen" else (BRANCH, "pull_request")
    # The workflow may be new on main. Use its filename only after integration.
    path = f"actions/workflows/{slug}.yml/runs?event={event}&head_sha={source}&per_page=100"
    candidates = [row["id"] for row in _rows(path, "workflow_runs")
                  if row["head_sha"] == source and row["head_branch"] == branch and row["event"] == event]
    CHECK(candidates and all(map(_positive, candidates)), f"missing {kind} workflow on the selected source")
    rid = max(candidates)
    raw = D.api(f"actions/runs/{rid}")
    run = _keep(raw, "id path run_attempt head_sha head_branch event status conclusion html_url")
    for field in ("repository", "head_repository"):
        run[field] = _keep(raw[field], "full_name")
    attempt = run["run_attempt"]
    CHECK(run["id"] == rid and _positive(attempt), "workflow attempt identity differs")
    jobs = [_keep(j, "id name run_id run_attempt head_sha status conclusion")
            for j in _rows(f"actions/runs/{rid}/attempts/{attempt}/jobs?per_page=100", "jobs")]
    artifacts = []
    for item in _rows(f"actions/runs/{rid}/artifacts?per_page=100", "artifacts"):
        if item["name"] in _files(kind, attempt):
            artifacts.append({**_keep(item, "id name expired size_in_bytes digest"),
                              "workflow_run": _keep(item["workflow_run"], "id head_sha")})
    check_run(kind, run, jobs, artifacts, source)
    return {"run": run, "jobs": sorted(jobs, key=lambda j: j["name"]),
            "artifacts": sorted(artifacts, key=lambda a: a["name"])}


def _origins(source, tree):
    CHECK(_hex(source) and _hex(tree), "exact successor source and tree required")
    pr = D.api("pulls/185")
    head = pr["head"]["sha"]
    CHECK(pr["merged"] is True and pr["merge_commit_sha"] == source and _hex(head)
          and pr["head"]["ref"] == BRANCH and pr["base"]["ref"] == "main"
          and pr["head"]["repo"]["full_name"] == pr["base"]["repo"]["full_name"] == D.REPO,
          "the selected source must be the canonical integration of PR 185")
    commit = D.api(f"git/commits/{source}")
    CHECK(commit["sha"] == source and commit["tree"]["sha"] == tree
          and [parent["sha"] for parent in commit["parents"]] == [BASE, head],
          "canonical integration parents or tree differ from the frozen comparison")
    return {"head": head, "base": BASE, "source": source, "tree": tree,
            "workflows": {key: _producer(key, head if key == "frozen" else source) for key in PRODUCERS}}


def _read_archive(path, item, names):
    CHECK(path.stat().st_size == item["size_in_bytes"] and D.digest_value(path) == item["digest"],
          "supplemental archive size or SHA-256 differs from GitHub")
    files = {}
    try:
        with ZipFile(path) as archive:
            for name in names:
                hits = [obj for obj in archive.infolist() if obj.filename == name]
                CHECK(len(hits) == 1 and 0 < hits[0].file_size <= codec.MAX_STRING // 2,
                      "supplemental archive receipt absent, duplicated or oversized")
                files[name] = archive.read(hits[0]).hex()
    except BadZipFile as exc:
        raise ValueError("invalid supplemental archive") from exc
    return files


def verify(record, source, tree):
    """Revalidate signed, retained receipts offline after Actions artifacts expire."""
    try:
        origins = record["origins"]
        head = origins["head"]
        CHECK(record["schema"] == SCHEMA and record["financial_activation"] is False
              and origins["base"] == BASE and origins["source"] == source and origins["tree"] == tree
              and _hex(source) and _hex(tree) and _hex(head)
              and origins["workflows"].keys() == record["receipts"].keys() == PRODUCERS.keys(),
              "supplemental qualification identity differs")
        runs, products = set(), set()
        for kind, evidence in origins["workflows"].items():
            run, artifacts = evidence["run"], evidence["artifacts"]
            check_run(kind, run, evidence["jobs"], artifacts, head if kind == "frozen" else source)
            CHECK(run["id"] not in runs and not products.intersection(a["id"] for a in artifacts),
                  "supplemental producer or archive identity reused")
            runs.add(run["id"])
            products.update(a["id"] for a in artifacts)
            expected = _files(kind, run["run_attempt"])
            raw = record["receipts"][kind]
            CHECK(raw.keys() == {f for names in expected.values() for f in names}, "receipt inventory differs")
            files = {name: bytes.fromhex(value) for name, value in raw.items()}
            if kind == "frozen":
                check_frozen(codec.loads(files["comparison.json"]), BASE, head, tree)
            elif kind == "capacity":
                _capacity(files, source, tree)
            else:
                _signer(files, source, tree)
    except (KeyError, AttributeError, TypeError) as exc:
        raise ValueError("supplemental evidence missing or malformed") from exc


def collect(source, tree):
    origins = _origins(source, tree)
    receipts = {}
    with TemporaryDirectory() as tmp:
        for kind, evidence in origins["workflows"].items():
            files = receipts[kind] = {}
            required = _files(kind, evidence["run"]["run_attempt"])
            for item in evidence["artifacts"]:
                path = Path(tmp) / str(item["id"])
                with path.open("xb") as target:
                    D.gh("api", f"repos/{D.REPO}/actions/artifacts/{item['id']}/zip", stdout=target, timeout=180)
                files.update(_read_archive(path, item, required[item["name"]]))
    record = {"schema": SCHEMA, "financial_activation": False, "origins": origins, "receipts": receipts}
    verify(record, source, tree)
    return record


def recheck(record, source, tree):
    verify(record, source, tree)
    CHECK(record["origins"] == _origins(source, tree),
          "supplemental qualification changed since the selected assembly")
