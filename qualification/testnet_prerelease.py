"""Assemble and publish strictly qualified public, valueless testnet release assets."""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from time import sleep
from urllib.parse import quote
from zipfile import ZipFile

from qualification.public_evidence import OMEGA_ASSETS_ARCHIVE, verify_members
from qualification.published_rc_download import (
    CIVILIZATION_ARTIFACT, CIVILIZATION_PACKET, CIVILIZATION_PUBLIC_RECORDS, GENESIS_OMEGA_TAG,
    OPERATOR_KIT, TAG, WALLET_RECEIPT,
    SUCCESSOR_TAG, predecessor_capture, verify_operator_kit, verify_wallet_receipt,
)
from qualification.testnet_release_roster import CANDIDATE_READER_JOB, JOBS, SKIPPABLE_MAIN_JOBS, main_job_passes

REPO = "MontrealAI/CRYPTOGENESIS"
WORKFLOWS = tuple(JOBS)
WHEEL = "cryptogenesis_omega-0.1.0-py3-none-any.whl"
MAX_ASSET = 2 * 1024**3 - 1
API_READ_TIMEOUT_SECONDS = 45
API_READ_RETRY_DELAYS = (1, 2)


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def gh(*args, **kwargs):
    return subprocess.run(["gh", *args], check=True, **kwargs)


def _read_transport_failure(stderr):
    error = stderr.strip()
    return (error.startswith(f'Get "https://api.github.com/repos/{REPO}/')
            and len(error.splitlines()) == 1
            and error.endswith((": i/o timeout", ": read: connection timed out",
                                ": read: connection reset by peer", ": net/http: TLS handshake timeout")))


def api(path, *, pages=False, optional=False, method="GET", fields=()):
    cmd = ["api", "--method", method, "-H", "Accept: application/vnd.github+json",
           "-H", "X-GitHub-Api-Version: 2022-11-28", "repos/" + REPO + "/" + path]
    if pages:
        cmd.extend(["--paginate", "--slurp"])
    for key, value in fields:
        cmd.extend(["-F" if key in ("draft", "prerelease") else "-f", key + "=" + value])
    read = method == "GET"
    limits = {"timeout": API_READ_TIMEOUT_SECONDS} if read else {}
    delays = (*API_READ_RETRY_DELAYS, None) if read else (None,)
    for delay in delays:
        try:
            value = gh(*cmd, capture_output=True, text=True, **limits).stdout
        except subprocess.TimeoutExpired as exc:
            if delay is None:
                raise RuntimeError("GitHub API read exceeded its time budget") from exc
        except subprocess.CalledProcessError as exc:
            error = exc.stderr or ""
            if optional and "(HTTP 404)" in error:
                return None
            if delay is None or not _read_transport_failure(error):
                raise RuntimeError(error.strip()) from exc
        else:
            return json.loads(value) if value.strip() else None
        # Repeat the identical read, including any pagination. Discard any
        # partial output and leave HTTP errors and mutations to the caller.
        print(f"GitHub API transport interrupted the read. Retrying in {delay}s.", file=sys.stderr)
        sleep(delay)


def checked(condition, message):
    if not condition:
        raise ValueError(message)


def checksum(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def digest_value(path):
    return "sha256:" + checksum(path)


def write_json(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def canonical_source(*, tag=TAG, approved_source=""):
    checked(tag == TAG or SUCCESSOR_TAG.fullmatch(tag), "unsupported valueless release tag")
    if tag != TAG:
        checked(os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and approved_source,
                "a successor requires manual dispatch with an explicitly approved source")
    return canonical_release_source(tag, approved_source)


def canonical_release_source(tag, approved_source):
    sha = os.environ["GITHUB_SHA"]
    branch = "release/" + tag
    checked(not approved_source or approved_source == sha, "approved release source differs from dispatch source")
    checked(re.fullmatch("[0-9a-f]{40}", sha) and os.environ["GITHUB_REPOSITORY"] == REPO
            and os.environ["GITHUB_REF"] == "refs/heads/" + branch and git("rev-parse", "HEAD") == sha,
            "release needs the selected canonical repository, exact release branch and clean checkout identity")
    checked(not git("status", "--porcelain", "--untracked-files=normal"), "unclean release source")
    ref = api("git/ref/heads/" + branch)
    checked(ref["object"]["type"] == "commit" and ref["object"]["sha"] == sha, "release branch moved")
    main = api("git/ref/heads/main")["object"]["sha"]
    if main != sha:
        relation = api(f"compare/{sha}...{main}?per_page=1")
        checked(relation["merge_base_commit"]["sha"] == sha and relation["status"] == "ahead",
                "selected release commit is outside canonical main history")
    return sha


def main_jobs(workflow, *, successor):
    jobs = JOBS[workflow]
    if successor and workflow == "stellar-state-waves":
        return (*jobs, CANDIDATE_READER_JOB)
    return jobs


def gate(sha, *, successor=False):
    # Commit checks name original run IDs even when the workflow listing's
    # head_sha search index has not yet indexed a successful main push.
    prefix = f"https://github.com/{REPO}/actions/runs/"
    location = re.compile(re.escape(prefix) + r"([1-9][0-9]*)/job/([1-9][0-9]*)")
    pages = api(f"commits/{sha}/check-runs?filter=all&per_page=100", pages=True)
    run_ids = set()
    for page in pages:
        for check in page["check_runs"]:
            match = location.fullmatch(check.get("details_url") or "")
            if check.get("head_sha") == sha and (check.get("app") or {}).get("slug") == "github-actions" and match:
                run_ids.add(int(match[1]))
    accepted = {}
    for rid in sorted(run_ids):
        record = api(f"actions/runs/{rid}")
        workflow = record["path"].removeprefix(".github/workflows/").removesuffix(".yml")
        if workflow not in JOBS or record["path"] != f".github/workflows/{workflow}.yml":
            continue
        if (record["head_sha"], record["head_branch"], record["event"]) != (sha, "main", "push"):
            continue
        checked(record["id"] == rid and record["html_url"] == prefix + str(rid) and
                all((record.get(field) or {}).get("full_name") == REPO for field in ("head_repository", "repository")),
                f"qualification run belongs to a different object or repository: {workflow}")
        accepted[workflow] = record
    runs = {}
    for name in WORKFLOWS:
        checked(name in accepted, f"missing exact main-push qualification for {name}.yml")
        run = accepted[name]
        checked(run["status"] == "completed" and run["conclusion"] == "success", f"qualification pending or failed: {name}")
        rid = run["id"]
        pages = api(f"actions/runs/{rid}/jobs?filter=latest&per_page=100", pages=True)
        jobs = [job for page in pages for job in page["jobs"]]
        checked(sorted(job["name"] for job in jobs) == sorted(main_jobs(name, successor=successor)) and
                len({job["id"] for job in jobs}) == len(jobs), f"qualification job roster differs: {name}")
        checked(all(job["head_sha"] == sha and job["run_id"] == rid and
                    job["html_url"] == f"{prefix}{rid}/job/{job['id']}" and
                    job["status"] == "completed" and main_job_passes(
                        name, job["name"], job["conclusion"], successor=successor) for job in jobs),
                f"wrong source or unsuccessful required job: {name}")
        runs[name] = {"id": rid, "attempt": run["run_attempt"], "url": run["html_url"],
                      "jobs": sorted([{"id": j["id"], "name": j["name"], "url": j["html_url"],
                                       "attempt": j["run_attempt"], "conclusion": j["conclusion"]} for j in jobs],
                                     key=lambda row: row["id"])}
    return runs


def artifact_attempts(runs):
    # In a failed-job retry a successful four-validator cohort may be retained
    # while only the seven-validator cohort runs at the new attempt number.
    jobs = runs["host-ceremony"]["jobs"]
    attempts = {}
    for count, group in ((4, "Four validators"), (7, "Seven validators")):
        producers = [j for j in jobs if j["name"].startswith(group) and j["name"].endswith(f" / v{count-1}")]
        checked(len(producers) == 1, "missing or ambiguous hosted cohort producer")
        attempts[count] = producers[0]["attempt"]
    for workflow in ("wallet-macos", "wallet-windows"):
        jobs = runs[workflow]["jobs"]
        checked(len(jobs) == 1 and jobs[0]["name"] == JOBS[workflow][0] and positive_id(jobs[0]["attempt"]),
                f"missing or invalid wallet producer attempt: {workflow}")
        attempts[workflow] = jobs[0]["attempt"]
    portable = runs["portable-institutional-pilot"]["jobs"]
    checked(len(portable) == 1 and portable[0]["name"] == "qualify" and positive_id(portable[0]["attempt"]),
            "missing or invalid portable qualification producer attempt")
    attempts["portable-institutional-pilot"] = portable[0]["attempt"]
    return attempts


def layout(sha, attempts, *, tag=TAG, wheel=WHEEL):
    short = sha[:12]
    source = "CRYPTOGENESIS-SOVEREIGN-" + short
    wallet = "SOVEREIGN-WALLET-" + short
    macos = f"sovereign-wallet-macos-public-attempt-{attempts['wallet-macos']}"
    windows = f"sovereign-wallet-windows-x64-public-attempt-{attempts['wallet-windows']}"
    software = {name: name for name in (wheel, source + ".tar.gz", source + ".bom.json",
                                         source + ".runtime-lock.json", wallet + ".tar.gz")}
    software["sovereign-validator"] = "sovereign-validator-linux-amd64"
    if tag == GENESIS_OMEGA_TAG:
        software[WALLET_RECEIPT] = WALLET_RECEIPT
    return {
        "qualification": {
            "sovereign-qualified-software": (software, "commit.txt"),
            "cryptogenesis-validator-image": ({"validator.oci.tar.gz": "validator-linux-amd64.oci.tar.gz",
                                               "validator-image.cdx.json": "validator-image.cdx.json"}, "commit.txt"),
            **{f"sovereign-native-readiness-{n}-public": (f"native-readiness-{n}.zip", "commit.txt") for n in (4, 7)}},
        "wallet-macos": {macos: ({wallet + "-macos.zip": wallet + "-macos.zip"}, "commit.txt")},
        "wallet-windows": {windows: (
            {wallet + "-windows-x64.zip": wallet + "-windows-x64.zip"}, "commit.txt")},
        "civilization-genesis": {
            CIVILIZATION_ARTIFACT: ({"h29.zip": CIVILIZATION_PACKET, **CIVILIZATION_PUBLIC_RECORDS}, "source.txt"),
        },
        "testnet-lifecycle": {
            "testnet-monetary-arithmetic": ({"monetary-arithmetic.json": "monetary-arithmetic.json"}, "source.txt"),
            "testnet-public-productive-lifecycle": ("productive-and-commercial-testnet.zip", "source.txt"),
            "testnet-public-universal-evolution": ("universal-evolution-testnet.zip", "source.txt")},
        "omega-assets": {"omega-asset-certified-reference": (OMEGA_ASSETS_ARCHIVE, "source.txt")},
        "stellar-scale": {
            "sovereign-native-account-campaign": ("native-account-campaign.zip", "source.txt"),
            "sovereign-source-capacity": ({"source-coverage.json": "source-coverage.json",
                                           "source-limits.csv": "source-limits.csv"}, "source.txt")},
        "frontier-capture": {
            "sovereign-frontier-capture-history": ("frontier-capture.zip", "source.txt"),
            "sovereign-frontier-capture-workbench": ({"frontier-capture-workbench.zip": "frontier-capture-workbench.zip"},
                                                      "source.txt")},
        "sponsor-bound-frontier-capture": {
            "sponsor-bound-frontier-history": ("sponsor-bound-frontier-capture.zip", "source.txt"),
            f"populated-frontier-history-{sha}": ("populated-frontier-capture.zip", "source.txt")},
        "portable-institutional-pilot": {
            f"cryptogenesis-portable-{sha}-{attempts['portable-institutional-pilot']}": (
                {"qualification.json": "portable-institutional-qualification.json"}, "source.txt")},
        "universal-programmability": {
            "sovereign-universal-programmability-history": ("universal-programmability.zip", "source.txt"),
            f"populated-continuity-history-{sha}": ("populated-continuity.zip", "source.txt")},
        "host-ceremony": {f"sovereign-cross-host-public-{n}-attempt-{attempts[n]}": (f"cross-host-{n}.zip", None)
                          for n in (4, 7)},
    }


def export_artifact(path, output, selection, marker, sha):
    with ZipFile(path) as archive:
        members = archive.namelist()
        checked(len(set(members)) == len(members) and all(not n.startswith(("/", "\\")) and "\\" not in n
                and ".." not in Path(n).parts for n in members), "unsafe or ambiguous Actions archive path")
        if marker:
            checked(archive.read(marker).decode("ascii").strip() == sha, "qualification artifact belongs to another source")
        if isinstance(selection, dict):
            for member, target in selection.items():
                info = archive.getinfo(member)
                checked(0 < info.file_size <= MAX_ASSET, f"invalid release member {member}")
                with archive.open(info) as src, (output / target).open("xb") as dest:
                    shutil.copyfileobj(src, dest)
        else:
            verify_members(archive, selection, require_partitioned=True, require_wide=True)
            shutil.copyfile(path, output / selection)


def collect(sha, runs, output, *, tag=TAG):
    return collect_artifacts(sha, runs, output, layout(sha, artifact_attempts(runs), tag=tag))


def collect_artifacts(sha, runs, output, plan):
    records = []
    for workflow, choices in plan.items():
        rid = runs[workflow]["id"]
        pages = api(f"actions/runs/{rid}/artifacts?per_page=100", pages=True)
        artifacts = [a for page in pages for a in page["artifacts"]]
        for name, (selection, marker) in choices.items():
            matching = [a for a in artifacts if a["name"] == name and not a["expired"]]
            checked(len(matching) == 1, f"missing or ambiguous immutable artifact: {name}")
            a = matching[0]
            checked(a["workflow_run"]["id"] == rid and a["workflow_run"]["head_sha"] == sha
                    and re.fullmatch(r"sha256:[0-9a-f]{64}", a.get("digest") or "")
                    and 0 < a["size_in_bytes"] <= MAX_ASSET, f"unbound Actions artifact: {name}")
            with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
                archive = Path(temporary) / "artifact.zip"
                with archive.open("wb") as dest:
                    gh("api", f"repos/{REPO}/actions/artifacts/{a['id']}/zip", stdout=dest)
                checked(archive.stat().st_size == a["size_in_bytes"] and digest_value(archive) == a["digest"],
                        f"immutable download failed SHA-256 or size verification: {name}")
                export_artifact(archive, output, selection, marker, sha)
            records.append({"name": name, "id": a["id"], "sha256": a["digest"], "workflow": workflow,
                            "run": rid, "bytes": a["size_in_bytes"]})
    return records


def source_zip(sha, destination, paths):
    with destination.open("xb") as dest:
        # ZIP stores local civil time without a timezone. Freeze UTC so clean
        # consumers in other timezones can reproduce the published bytes.
        subprocess.run(["git", "archive", "--format=zip", "--prefix=SOVEREIGN/", sha, *paths],
                       stdout=dest, check=True, env={**os.environ, "TZ": "UTC"})


def documentation(sha, output):
    paths = ["README.md", "README.fr.md", "SECURITY.md", "docs"]
    tracked = set(git("ls-tree", "--name-only", sha).splitlines())
    paths.extend(name for name in ("CHANGELOG.md", "explorer") if name in tracked)
    source_zip(sha, output / "operator-documentation.zip", paths)


def deployment(sha, output):
    paths = ["deploy/install-ubuntu-testnet.py", "deploy/cryptogenesis-native-peer@.service",
             "deploy/sovereign-testnet-watch@.service.in", "deploy/sovereign-testnet-backup@.service.in",
             "deploy/sovereign-testnet-backup@.timer", "qualification/testnet_history_ops.py",
             "docs/UBUNTU-TESTNET-SERVICES.md", "docs/UBUNTU-TESTNET-SERVICES-FR.md", "docs/CONTINUUM-NATIVE-DEPLOYMENT.md",
             "docs/SOVEREIGN-RELEASE-OPERATIONS.md", "docs/TESTNET-PRERELEASE.md",
             "docs/TESTNET-PRERELEASE-RC9.md", "docs/TESTNET-PRERELEASE-RC8.md",
             "docs/PUBLISHED-RC8-VERIFICATION.md",
             "deploy/OPERATOR-START-HERE.md", "SECURITY.md"]
    source_zip(sha, output / "operator-deployment.zip", paths)


def expected_files(sha, attempts, *, tag=TAG):
    names = {"operator-documentation.zip", "operator-deployment.zip", OPERATOR_KIT, "provenance.json", "SHA256SUMS"}
    for table in layout(sha, attempts, tag=tag).values():
        for selection, _ in table.values():
            names.update(selection.values() if isinstance(selection, dict) else [selection])
    return names


def verify_civilization(output, sha):
    packet = output / CIVILIZATION_PACKET
    original = subprocess.check_output(["git", "show", sha + ":evidence/civilization-genesis/receivers/h29.zip"])
    checked(checksum(packet) == hashlib.sha256(original).hexdigest(),
            "Civilization receiver packet differs from the selected public source")
    pin = (output / CIVILIZATION_PUBLIC_RECORDS["h29-pin.txt"]).read_text("ascii").strip()
    with ZipFile(packet) as archive:
        checked(archive.namelist().count("pins.json") == 1 and archive.getinfo("pins.json").file_size <= 10_000
                and hashlib.sha256(archive.read("pins.json")).hexdigest() == pin,
                "Civilization receiver differs from the retained checkpoint pin")
    report = json.loads((output / CIVILIZATION_PUBLIC_RECORDS["h29.json"]).read_bytes())
    checked(report["schema"] == "civilization.joined-public-readback.v1" and report["held_manifest_sha256"] == pin
            and report["certified_height"] == 29 and report["successor_principal_test"] == 3_200
            and report["journal"]["next_stage"] == "successor" and report["external_commercial_receipts_usd"] == 0
            and {row["stage"]: row["decision"] for row in report["scientific_stages"]}
            == {"FC-C": "GO", "FC-D": "GO", "FC-I": "GO", "FC-X": "NO-GO"}
            and report["cost_dispositions"]["whole_program_complete_cost"]["modeled_net_usd"] < 0,
            "Civilization readback differs from the funded R01 checkpoint")
    controls = json.loads((output / CIVILIZATION_PUBLIC_RECORDS["decision-controls.json"]).read_bytes())
    checked(controls["schema"] == "sovereign.civilization.paired-rule-controls.v1"
            and controls["data"] == "synthetic only, no protected case opened, no payable authority",
            "unexpected scope for the Civilization decision controls")


def verify_software(output, sha):
    verify_civilization(output, sha)
    verify_operator_kit(output / OPERATOR_KIT, output / "operator-documentation.zip",
                        subprocess.check_output(["git", "show", sha + ":explorer/" + OPERATOR_KIT]))
    with tempfile.TemporaryDirectory() as directory:
        rebuilt = Path(directory)
        for make_zip, name in ((documentation, "operator-documentation.zip"), (deployment, "operator-deployment.zip")):
            make_zip(sha, rebuilt)
            checked(checksum(rebuilt / name) == checksum(output / name), f"{name} differs from the tagged source")
    source = "CRYPTOGENESIS-SOVEREIGN-" + sha[:12]
    with gzip.open(output / (source + ".tar.gz"), "rb") as archive:
        observed = hashlib.file_digest(archive, "sha256").hexdigest()
    reference = hashlib.sha256(subprocess.check_output(["git", "archive", "--format=tar",
                                      "--prefix=CRYPTOGENESIS-SOVEREIGN/", sha])).hexdigest()
    checked(observed == reference, "source tar does not exactly reproduce the public Git commit")
    coverage = json.loads((output / "source-coverage.json").read_bytes())
    tree_rows = subprocess.check_output(["git", "ls-tree", "-r", "-z", sha]).split(b"\x00")
    tracked = {}
    for entry in filter(None, tree_rows):
        header, path = entry.split(b"\t", 1)
        tracked[path.decode("utf-8")] = header.decode("ascii").split()[-1]
    checked(coverage["source"] == sha and
            {p: row["git_object"] for p, row in coverage["files"].items()} == tracked,
            "capacity coverage differs from the complete canonical tree")
    with (output / "source-limits.csv").open(newline="", encoding="utf-8") as table:
        observations = Counter()
        for row in csv.DictReader(table):
            checked(row["source"] in tracked, "capacity finding outside the canonical source")
            checked(row["classification"] in coverage["observations"], "unclassified capacity finding")
            observations[row["classification"]] += 1
    checked(observations == Counter(coverage["observations"]), "capacity finding counts differ")
    lock = json.loads((output / (source + ".runtime-lock.json")).read_text())
    bom = json.loads((output / (source + ".bom.json")).read_text())
    checked(lock["source_commit"] == sha and bom["metadata"]["component"]["bom-ref"] == sha,
            "source SBOM or runtime inventory identifies a different commit")
    image = json.loads((output / "validator-image.cdx.json").read_text())
    props = {item["name"]: item["value"] for item in image["metadata"]["properties"]}
    checked(props["cryptogenesis:source-commit"] == sha and props["cryptogenesis:archive-sha256"] ==
            checksum(output / "validator-linux-amd64.oci.tar.gz"), "OCI inventory differs from the qualified archive")
    with (output / "sovereign-validator-linux-amd64").open("rb") as executable:
        header = executable.read(20)
    checked(header[:6] == b"\x7fELF\x02\x01" and header[18:20] == (62).to_bytes(2, "little"),
            "expected an actual 64-bit x86 Linux executable")
    with ZipFile(output / WHEEL) as binary:
        meta = binary.read("cryptogenesis_omega-0.1.0.dist-info/METADATA").decode("utf-8")
        checked("Name: cryptogenesis-omega" in meta.splitlines() and "Version: 0.1.0" in meta.splitlines(),
                "wheel name or version differs")


SCHEMA = "sovereign.valueless-source-prerelease.v1"


def verify_provenance(info, sha, runs, *, tag=TAG):
    fields = {"schema", "tag", "source", "repository", "source_tree", "financial_activation",
              "qualified_main_runs", "actions_artifacts"}
    checked(set(info) == fields and info["schema"] == SCHEMA and info["financial_activation"] is False,
            "invalid testnet provenance or monetary activation status")
    checked(info["tag"] == tag and info["source"] == sha and info["repository"] == REPO
            and info["source_tree"] == git("rev-parse", sha + "^{tree}") and info["qualified_main_runs"] == runs,
            "published provenance differs from current canonical qualification")
    plan = layout(sha, artifact_attempts(runs), tag=tag)
    expected = {(workflow, artifact) for workflow, choices in plan.items() for artifact in choices}
    rows = info["actions_artifacts"]
    checked(isinstance(rows, list) and len(rows) == len(expected), "release evidence inventory is incomplete")
    identities = set()
    for row in rows:
        checked(isinstance(row, dict) and set(row) == {"name", "id", "sha256", "workflow", "run", "bytes"}
                and (row["workflow"], row["name"]) in expected and row["run"] == runs[row["workflow"]]["id"]
                and type(row["id"]) is int and row["id"] > 0 and row["id"] not in identities
                and isinstance(row["sha256"], str) and re.fullmatch(r"sha256:[0-9a-f]{64}", row["sha256"])
                and type(row["bytes"]) is int and 0 < row["bytes"] <= MAX_ASSET,
                "invalid or duplicate upstream Actions artifact")
        expected.remove((row["workflow"], row["name"]))
        identities.add(row["id"])


def verify_directory(output, sha, runs, *, tag=TAG):
    info = json.loads((output / "provenance.json").read_text())
    verify_provenance(info, sha, runs, tag=tag)
    attempts = artifact_attempts(runs)
    names = expected_files(sha, attempts, tag=tag)
    plan = layout(sha, attempts, tag=tag)
    checked({p.name for p in output.iterdir()} == names and all(p.is_file() and not p.is_symlink()
            and 0 < p.stat().st_size <= MAX_ASSET for p in output.iterdir()), "release asset selection differs")
    for row in info["actions_artifacts"]:
        selection, marker = plan[row["workflow"]][row["name"]]
        if isinstance(selection, str):
            file = output / selection
            checked(file.stat().st_size == row["bytes"] and digest_value(file) == row["sha256"],
                    "evidence ZIP differs from its immutable artifact")
            with ZipFile(file) as archive:
                if marker:
                    checked(archive.read(marker).decode("ascii").strip() == sha, "evidence ZIP belongs to another source")
                verify_members(archive, selection, require_partitioned=True, require_wide=True)
    verify_software(output, sha)
    if tag == GENESIS_OMEGA_TAG:
        verify_wallet_receipt(output / WALLET_RECEIPT, sha, checksum(output / WHEEL))
    expected = "".join(f"{checksum(output / name)}  {name}\n" for name in sorted(names - {"SHA256SUMS"}))
    checked((output / "SHA256SUMS").read_text() == expected, "release checksum mismatch")


def assemble(output, sha, runs, *, tag=TAG):
    with tempfile.TemporaryDirectory() as temporary:
        predecessor_capture(Path.cwd(), sha, Path(temporary) / "rc6")
    output.mkdir(parents=True, exist_ok=False)
    assets = collect(sha, runs, output, tag=tag)
    documentation(sha, output)
    deployment(sha, output)
    (output / OPERATOR_KIT).write_bytes(subprocess.check_output(["git", "show", sha + ":explorer/" + OPERATOR_KIT]))
    write_json(output / "provenance.json", {"schema": SCHEMA, "tag": tag,
               "source": sha, "source_tree": git("rev-parse", sha + "^{tree}"), "repository": REPO,
               "financial_activation": False, "qualified_main_runs": runs, "actions_artifacts": assets})
    (output / "SHA256SUMS").write_text("".join(f"{checksum(p)}  {p.name}\n" for p in sorted(output.iterdir())))
    verify_directory(output, sha, runs, tag=tag)


def positive_id(value):
    checked(type(value) is int and value > 0, "GitHub identifier must be a positive integer")
    return value


def release_id_to_resume(selected_id, tag, title):
    # Some authenticated list/tag views omit drafts. A saved creation ID is authoritative
    # only after a fresh per-ID read has independently verified its metadata.
    ids = set()
    direct = api(f"releases/tags/{tag}", optional=True)
    if direct is not None:
        checked(direct["tag_name"] == tag, "tag lookup returned another release")
        ids.add(positive_id(direct["id"]))
    for page in api("releases?per_page=100", pages=True):
        for row in page:
            if row["tag_name"] == tag or row["name"] == title:
                checked(row["tag_name"] == tag and row["name"] == title, "conflicting release tag or title")
                ids.add(positive_id(row["id"]))
    if selected_id is not None:
        ids.add(positive_id(selected_id))
    checked(len(ids) <= 1, "conflicting release IDs for the reserved tag")
    return next(iter(ids), None)


def remember_release(identifier, tag):
    message = f"GitHub release ID for {tag}: {positive_id(identifier)}"
    print(message, flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as stream:
            stream.write(message + "\n")


def check_release(entry, identifier, sha, notes, tag, title, *, prerelease=True):
    checked(isinstance(entry, dict) and positive_id(entry["id"]) == identifier and entry["tag_name"] == tag
            and entry["target_commitish"] == sha and entry["name"] == title and entry["prerelease"] is prerelease
            and type(entry["draft"]) is bool and isinstance(entry["body"], str)
            and entry["body"].replace("\r\n", "\n") == notes,
            "release ID, tag, source, title, notes or flags differ from this release")
    checked(entry["draft"] or entry.get("immutable") is True, "published release is mutable")
    return entry


def read_release(identifier, sha, notes, tag, title, *, prerelease=True):
    for attempt in range(3):
        entry = api(f"releases/{identifier}", optional=True)
        if entry is not None:
            return check_release(entry, identifier, sha, notes, tag, title, prerelease=prerelease)
        if attempt < 2:
            sleep(1)
    raise ValueError(f"release ID {identifier} is unavailable; resume by this ID after checking access")


def assets_by_name(identifier):
    rows = [row for page in api(f"releases/{identifier}/assets?per_page=100", pages=True) for row in page]
    return asset_inventory(rows)


def asset_inventory(rows):
    ids = {positive_id(row["id"]) for row in rows}
    inventory = {row["name"]:row for row in rows}
    checked(len(ids) == len(inventory) == len(rows) and all(row["state"] == "uploaded"
            and isinstance(row.get("digest"), str) and re.fullmatch(r"sha256:[0-9a-f]{64}", row["digest"])
            for row in rows), "duplicate, incomplete or undigested remote asset")
    return inventory


def upload_asset(identifier, name, path, expected_digest):
    # This REST endpoint accepts streamed file bytes and does not use release tag lookup.
    # The workflow supplies its ephemeral repository token. Never forward it on a redirect.
    conn = http.client.HTTPSConnection("uploads.github.com", timeout=120)
    endpoint = f"/repos/{REPO}/releases/{positive_id(identifier)}/assets?name={quote(name, safe='')}"
    try:
        with path.open("rb") as stream:
            conn.request("POST", endpoint, body=stream,
                         headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                                  "Accept": "application/vnd.github+json", "Content-Type": "application/octet-stream",
                                  "Content-Length": str(path.stat().st_size), "User-Agent": "Sovereign-testnet-release",
                                  "X-GitHub-Api-Version": "2022-11-28"})
            response = conn.getresponse()
            checked(response.status == 201, f"upload for {name} returned HTTP {response.status}; inspect the recorded release ID")
            payload = response.read(1_048_577)
            checked(len(payload) <= 1_048_576, "oversized upload receipt")
            row = json.loads(payload)
            checked(positive_id(row["id"]) and row["name"] == name and row["digest"] == expected_digest
                    and row["state"] == "uploaded" and row["size"] == path.stat().st_size,
                    "asset upload acknowledgement differs from submitted bytes")
    finally:
        conn.close()


def check_attestation(output, sha, bundle, *, tag=TAG):
    checked(bundle and bundle.is_file() and not bundle.is_symlink(), "required detached attestation is missing")
    gh("attestation", "verify", str(output / "SHA256SUMS"), "--bundle", str(bundle), "--repo", REPO,
       "--signer-workflow", REPO + "/.github/workflows/testnet-prerelease.yml", "--source-digest", sha,
       "--source-ref", "refs/heads/release/" + tag)


def require_immutable_releases():
    token = os.environ.get("IMMUTABILITY_READ_TOKEN")
    checked(token, "an authorized repository Administration read credential is required to verify immutability")
    try:
        result = gh("api", "--method", "GET", "-H", "Accept: application/vnd.github+json",
                    "-H", "X-GitHub-Api-Version: 2026-03-10", f"repos/{REPO}/immutable-releases",
                    capture_output=True, text=True, env={**os.environ, "GH_TOKEN": token})
        setting = json.loads(result.stdout)
    except (subprocess.CalledProcessError, ValueError):
        raise ValueError("could not verify immutable releases for the canonical repository") from None
    checked(isinstance(setting, dict) and setting.get("enabled") is True,
            "immutable releases must be enabled before publication")


def release_presentation(tag, sha):
    if tag == GENESIS_OMEGA_TAG:
        title = "SOVEREIGN Ω RC.13 — GENESIS OMEGA ∞"
        # Read the bilingual text from the selected commit, including on a resumed draft.
        notes = git("show", sha + ":docs/GENESIS-OMEGA-RC13.md")
        return title, notes + f"\n\nGit · `{sha}`"

    notes = (f"**SOVEREIGN Ω · Valueless testnet**\n\nSource revision `{sha}`. "
             "Authenticate SHA256SUMS and check provenance.json before installing. Download the Linux amd64 validator, "
             "wallet packages, worldwide operator kit, portable institutional qualification and certified histories below. "
             "The Civilization R01 packet covers the certified sale and funded successor through height 29. "
             "It predates the successor verdict and records a modeled whole-program deficit and zero external receipts. "
             "[Documentation](https://montrealai.github.io/CRYPTOGENESIS/docs.html)\n\n"
             f"**SOVEREIGN Ω · Réseau d’essai sans valeur financière**\n\nRévision source `{sha}`. "
             "Authentifiez SHA256SUMS et vérifiez provenance.json avant l’installation. Téléchargez ci-dessous le validateur "
             "Linux amd64, les portefeuilles, la trousse mondiale, la qualification institutionnelle et les historiques certifiés. "
             "Le dossier Civilization R01 couvre la vente certifiée et le financement du mandat suivant jusqu’à la hauteur 29. "
             "Ce point de contrôle précède le verdict scientifique et indique un déficit global modélisé et des recettes externes nulles. "
             "[Documentation française](https://montrealai.github.io/CRYPTOGENESIS/docs-fr.html)\n\n"
             f"[Release notes · Notes de version](https://github.com/{REPO}/blob/{sha}/CHANGELOG.md)")
    title = "SOVEREIGN Ω valueless testnet " + tag.removeprefix("sovereign-testnet-")
    return title, notes


def publish(output, sha, runs, bundle, selected_id=None, *, tag=TAG, approved_source=""):
    verify_directory(output, sha, runs, tag=tag)
    check_attestation(output, sha, bundle, tag=tag)
    files = {file.name: file for file in output.iterdir()}
    files["SHA256SUMS.sigstore.json"] = bundle
    title, notes = release_presentation(tag, sha)
    return publish_verified_files(
        files, sha, selected_id, tag=tag, title=title, notes=notes, prerelease=True,
        recheck_source=lambda: canonical_source(tag=tag, approved_source=approved_source),
        verify_attestation=lambda path: check_attestation(output, sha, path, tag=tag),
    )


def publish_verified_files(files, sha, selected_id, *, tag, title, notes, prerelease, recheck_source,
                           verify_attestation=None, make_latest=False):
    """Publish a caller-verified inventory without replacing a tag or an uploaded asset."""
    checked(not (prerelease and make_latest), "a prerelease cannot become the latest stable release")
    require_immutable_releases()
    names_and_digests = {name: digest_value(path) for name, path in files.items()}
    prerelease_flag = "true" if prerelease else "false"
    tag_ref = "git/ref/tags/" + tag
    identifier = release_id_to_resume(selected_id, tag, title)
    entry = None
    if identifier is not None:
        remember_release(identifier, tag)
        entry = read_release(identifier, sha, notes, tag, title, prerelease=prerelease)
    ref = api(tag_ref, optional=True)
    if ref is not None:
        checked(ref["object"]["type"] == "commit" and ref["object"]["sha"] == sha, "existing tag differs from the qualified commit")
        checked(identifier is not None, "reserved tag exists without a discoverable release; supply the recorded release ID before retrying")
    if entry is None:
        new = api("releases", method="POST", fields=[("tag_name", tag), ("target_commitish", sha), ("name", title),
                  ("body", notes), ("draft", "true"), ("prerelease", prerelease_flag), ("make_latest", "false")])
        identifier = positive_id(new["id"])
        remember_release(identifier, tag)
        check_release(new, identifier, sha, notes, tag, title, prerelease=prerelease)
        checked(new["draft"] is True, "GitHub did not create a draft")
        entry = read_release(identifier, sha, notes, tag, title, prerelease=prerelease)
        checked(entry["draft"] is True, "created release was published concurrently")
        release_id_to_resume(identifier, tag, title)  # Reject a competing tag or title even if the created draft is omitted.

    # Create the tag only after recording a recoverable draft ID. If tag creation
    # fails, the operator can resume the same release without an orphan tag.
    if ref is None:
        checked(entry["draft"], "published release is missing its reserved tag")
        api("git/refs", method="POST", fields=[("ref", "refs/tags/" + tag), ("sha", sha)])
        ref = api(tag_ref)
        checked(ref["object"]["type"] == "commit" and ref["object"]["sha"] == sha, "created tag differs from the qualified commit")

    inventory = assets_by_name(identifier)
    present = {name:row["digest"] for name,row in inventory.items()}
    proof_name = "SHA256SUMS.sigstore.json"
    if verify_attestation is not None and proof_name in present and present[proof_name] != names_and_digests[proof_name]:
        # Retries may produce distinct valid timestamped attestations for identical subjects.
        with tempfile.TemporaryDirectory() as directory:
            prior = Path(directory) / proof_name
            asset_id = inventory[proof_name]["id"]
            with prior.open("wb") as stream:
                gh("api", "-H", "Accept: application/octet-stream", f"repos/{REPO}/releases/assets/{asset_id}", stdout=stream)
            checked(digest_value(prior) == present[proof_name], "prior attestation bytes differ from the recorded asset")
            verify_attestation(prior)
        names_and_digests[proof_name] = present[proof_name]
    checked(present.items() <= names_and_digests.items(), "unexpected or differing existing release asset")
    for name in sorted(names_and_digests.keys() - present.keys()):
        checked(entry["draft"], "published release lacks expected assets")
        upload_asset(identifier, name, files[name], names_and_digests[name])
    checked({n:r["digest"] for n,r in assets_by_name(identifier).items()} == names_and_digests, "remote asset digest verification failed")
    release_id_to_resume(identifier, tag, title)
    draft = read_release(identifier, sha, notes, tag, title, prerelease=prerelease)["draft"]
    if draft:
        require_immutable_releases()
    checked(api(tag_ref)["object"] == ref["object"] and recheck_source() == sha, "source or immutable tag changed")
    if draft:
        api(f"releases/{identifier}", method="PATCH", fields=[
            ("draft", "false"), ("prerelease", prerelease_flag), ("make_latest", "true" if make_latest else "false"),
        ])
    result = read_release(identifier, sha, notes, tag, title, prerelease=prerelease)
    checked(result["draft"] is False and api(tag_ref)["object"] == ref["object"]
            and {n:r["digest"] for n,r in assets_by_name(identifier).items()} == names_and_digests,
            "published immutable release, tag or final asset inventory could not be verified")
    print(result["html_url"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["assemble", "publish"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--bundle", type=Path, help="GitHub build attestation for the SHA256SUMS manifest")
    parser.add_argument("--release-id", type=int, help="resume the authenticated draft by its recorded numeric release ID")
    parser.add_argument("--release-tag", default=TAG, help="strict valueless tag for the exact release branch")
    parser.add_argument("--approved-source", default="", help="full canonical SHA approved for this tag before dispatch")
    args = parser.parse_args()
    sha = canonical_source(tag=args.release_tag, approved_source=args.approved_source)
    runs = gate(sha)
    if args.operation == "assemble":
        assemble(args.output, sha, runs, tag=args.release_tag)
    else:
        publish(args.output, sha, runs, args.bundle, args.release_id,
                tag=args.release_tag, approved_source=args.approved_source)


if __name__ == "__main__":
    main()
