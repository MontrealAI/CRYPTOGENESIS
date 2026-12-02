"""Assemble and publish strictly qualified public, valueless testnet release assets."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from qualification.public_evidence import verify_members

REPO = "MontrealAI/CRYPTOGENESIS"
TAG = "sovereign-testnet-v0.1.0-rc.1"
BRANCH = "release/" + TAG
TITLE = "SOVEREIGN Ω valueless testnet v0.1.0-rc.1"
WORKFLOWS = (
    "qualification", "host-ceremony", "native-arm-reserves", "wallet-macos", "wallet-windows",
    "sovereign-compute-research", "sovereign-native-compute", "sovereign-omega", "sovereign-economic-genesis",
    "omega-assets", "assurance-routing", "assurance-sodium-compatibility", "testnet-lifecycle",
)
WHEEL = "cryptogenesis_omega-0.1.0-py3-none-any.whl"
MAX_ASSET = 2 * 1024**3 - 1


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def gh(*args, **kwargs):
    return subprocess.run(["gh", *args], check=True, **kwargs)


def api(path, *, pages=False, optional=False, method="GET", fields=()):
    cmd = ["api", "--method", method, "-H", "Accept: application/vnd.github+json",
           "-H", "X-GitHub-Api-Version: 2022-11-28", "repos/" + REPO + "/" + path]
    if pages:
        cmd.extend(["--paginate", "--slurp"])
    for key, value in fields:
        cmd.extend(["-F" if key in ("draft", "prerelease") else "-f", key + "=" + value])
    try:
        value = gh(*cmd, capture_output=True, text=True).stdout
    except subprocess.CalledProcessError as exc:
        if optional and "(HTTP 404)" in exc.stderr:
            return None
        raise RuntimeError(exc.stderr.strip()) from exc
    return json.loads(value) if value.strip() else None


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


def canonical_source():
    sha = os.environ["GITHUB_SHA"]
    checked(re.fullmatch("[0-9a-f]{40}", sha) and os.environ["GITHUB_REPOSITORY"] == REPO
            and os.environ["GITHUB_REF"] == "refs/heads/" + BRANCH and git("rev-parse", "HEAD") == sha,
            "release needs the selected canonical repository, exact release branch and clean checkout identity")
    checked(not git("status", "--porcelain", "--untracked-files=normal"), "unclean release source")
    ref = api("git/ref/heads/" + BRANCH)
    checked(ref["object"]["type"] == "commit" and ref["object"]["sha"] == sha, "release branch moved")
    main = api("git/ref/heads/main")["object"]["sha"]
    if main != sha:
        relation = api(f"compare/{sha}...{main}?per_page=1")
        checked(relation["merge_base_commit"]["sha"] == sha and relation["status"] == "ahead",
                "selected release commit is outside canonical main history")
    return sha


def gate(sha):
    runs = {}
    for name in WORKFLOWS:
        file = name + ".yml"
        data = api(f"actions/workflows/{file}/runs?head_sha={sha}&branch=main&event=push&per_page=100", pages=True)
        relevant = [run for page in data for run in page["workflow_runs"]
                    if run["head_sha"] == sha and run["head_branch"] == "main" and run["event"] == "push"
                    and run["head_repository"]["full_name"] == REPO and run["path"] == ".github/workflows/" + file]
        checked(relevant, f"missing exact main-push qualification for {file}")
        run = max(relevant, key=lambda row: row["id"])
        checked(run["status"] == "completed" and run["conclusion"] == "success", f"qualification pending or failed: {file}")
        rid = run["id"]
        pages = api(f"actions/runs/{rid}/jobs?filter=latest&per_page=100", pages=True)
        jobs = [job for page in pages for job in page["jobs"]]
        checked(jobs and all(job["status"] == "completed" and job["conclusion"] == "success" for job in jobs),
                f"an exact-head qualification job was skipped, cancelled or failed: {file}")
        runs[name] = {"id": rid, "attempt": run["run_attempt"], "url": run["html_url"],
                      "jobs": sorted([{"id": j["id"], "name": j["name"], "url": j["html_url"],
                                       "attempt": j["run_attempt"]} for j in jobs],
                                     key=lambda row: row["id"])}
    return runs


def cohort_attempts(runs):
    # In a failed-job retry a successful four-validator cohort may be retained
    # while only the seven-validator cohort runs at the new attempt number.
    jobs = runs["host-ceremony"]["jobs"]
    attempts = {}
    for count, group in ((4, "Four validators"), (7, "Seven validators")):
        producers = [j for j in jobs if j["name"].startswith(group) and j["name"].endswith(f" / v{count-1}")]
        checked(len(producers) == 1, "missing or ambiguous hosted cohort producer")
        attempts[count] = producers[0]["attempt"]
    return attempts


def layout(sha, attempts):
    short = sha[:12]
    source = "CRYPTOGENESIS-SOVEREIGN-" + short
    wallet = "SOVEREIGN-WALLET-" + short
    return {
        "qualification": {
            "sovereign-qualified-software": ({"sovereign-validator": "sovereign-validator-linux-amd64",
                **{f: f for f in (WHEEL, source + ".tar.gz", source + ".bom.json", source + ".runtime-lock.json",
                                   wallet + ".tar.gz")}}, "commit.txt"),
            "cryptogenesis-validator-image": ({"validator.oci.tar.gz": "validator-linux-amd64.oci.tar.gz",
                                               "validator-image.cdx.json": "validator-image.cdx.json"}, "commit.txt"),
            **{f"sovereign-native-readiness-{n}-public": (f"native-readiness-{n}.zip", "commit.txt") for n in (4, 7)}},
        "wallet-macos": {"sovereign-wallet-macos-public": ({wallet + "-macos.zip": wallet + "-macos.zip"}, "commit.txt")},
        "wallet-windows": {"sovereign-wallet-windows-x64-public": (
            {wallet + "-windows-x64.zip": wallet + "-windows-x64.zip"}, "commit.txt")},
        "testnet-lifecycle": {
            "testnet-monetary-arithmetic": ({"monetary-arithmetic.json": "monetary-arithmetic.json"}, "source.txt"),
            "testnet-public-productive-lifecycle": ("productive-and-commercial-testnet.zip", "source.txt"),
            "testnet-public-universal-evolution": ("universal-evolution-testnet.zip", "source.txt")},
        "omega-assets": {"omega-asset-certified-reference": ("omega-assets-certified-reference.zip", "source.txt")},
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
            verify_members(archive, selection)
            shutil.copyfile(path, output / selection)


def collect(sha, runs, output):
    records = []
    plan = layout(sha, cohort_attempts(runs))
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


def documentation(sha, output):
    # Use the same Git archive timestamp and ordering as source packaging. All
    # listed paths come from this reviewed public commit, never a scratch directory.
    paths = ["README.md", "README.fr.md", "SECURITY.md", "docs"]
    tracked = set(git("ls-tree", "--name-only", sha).splitlines())
    paths.extend(name for name in ("CHANGELOG.md", "explorer") if name in tracked)
    with (output / "operator-documentation.zip").open("xb") as dest:
        # ZIP stores local civil time without a timezone. Freeze UTC so clean
        # consumers in other timezones can reproduce the published bytes.
        subprocess.run(["git", "archive", "--format=zip", "--prefix=SOVEREIGN/", sha, *paths],
                       stdout=dest, check=True, env={**os.environ, "TZ": "UTC"})


def expected_files(sha, attempts):
    names = {"operator-documentation.zip", "provenance.json", "SHA256SUMS"}
    for table in layout(sha, attempts).values():
        for selection, _ in table.values():
            names.update(selection.values() if isinstance(selection, dict) else [selection])
    return names


def verify_software(output, sha):
    source = "CRYPTOGENESIS-SOVEREIGN-" + sha[:12]
    with gzip.open(output / (source + ".tar.gz"), "rb") as archive:
        observed = hashlib.file_digest(archive, "sha256").hexdigest()
    reference = hashlib.sha256(subprocess.check_output(["git", "archive", "--format=tar",
                                      "--prefix=CRYPTOGENESIS-SOVEREIGN/", sha])).hexdigest()
    checked(observed == reference, "source tar does not exactly reproduce the public Git commit")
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


def verify_provenance(info, sha, runs):
    fields = {"schema", "tag", "source", "repository", "source_tree", "financial_activation",
              "qualified_main_runs", "actions_artifacts"}
    checked(set(info) == fields and info["schema"] == SCHEMA and info["financial_activation"] is False,
            "invalid testnet provenance or monetary activation status")
    checked(info["tag"] == TAG and info["source"] == sha and info["repository"] == REPO
            and info["source_tree"] == git("rev-parse", sha + "^{tree}") and info["qualified_main_runs"] == runs,
            "published provenance differs from current canonical qualification")
    plan = layout(sha, cohort_attempts(runs))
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


def verify_directory(output, sha, runs):
    info = json.loads((output / "provenance.json").read_text())
    verify_provenance(info, sha, runs)
    attempts = cohort_attempts(runs)
    names = expected_files(sha, attempts)
    plan = layout(sha, attempts)
    checked({p.name for p in output.iterdir()} == names and all(p.is_file() and not p.is_symlink()
            and 0 < p.stat().st_size <= MAX_ASSET for p in output.iterdir()), "release asset selection differs")
    for row in info["actions_artifacts"]:
        selection, _ = plan[row["workflow"]][row["name"]]
        if isinstance(selection, str):
            file = output / selection
            checked(file.stat().st_size == row["bytes"] and digest_value(file) == row["sha256"],
                    "evidence ZIP differs from its immutable artifact")
            with ZipFile(file) as archive:
                verify_members(archive, selection)
    verify_software(output, sha)
    expected = "".join(f"{checksum(output / name)}  {name}\n" for name in sorted(names - {"SHA256SUMS"}))
    checked((output / "SHA256SUMS").read_text() == expected, "release checksum mismatch")


def assemble(output, sha, runs):
    output.mkdir(parents=True, exist_ok=False)
    assets = collect(sha, runs, output)
    documentation(sha, output)
    write_json(output / "provenance.json", {"schema": SCHEMA, "tag": TAG,
               "source": sha, "source_tree": git("rev-parse", sha + "^{tree}"), "repository": REPO,
               "financial_activation": False, "qualified_main_runs": runs, "actions_artifacts": assets})
    (output / "SHA256SUMS").write_text("".join(f"{checksum(p)}  {p.name}\n" for p in sorted(output.iterdir())))
    verify_directory(output, sha, runs)


def release_record():
    # The REST tag lookup can omit a draft. An authenticated listing also finds
    # a previous attempt's draft and permits an idempotent continuation.
    rows = [r for page in api("releases?per_page=100", pages=True) for r in page if r["tag_name"] == TAG]
    checked(len(rows) <= 1, "multiple releases already use the reserved tag")
    return rows[0] if rows else None


def check_attestation(output, sha, bundle):
    checked(bundle and bundle.is_file() and not bundle.is_symlink(), "required detached attestation is missing")
    gh("attestation", "verify", str(output / "SHA256SUMS"), "--bundle", str(bundle), "--repo", REPO,
       "--signer-workflow", REPO + "/.github/workflows/testnet-prerelease.yml", "--source-digest", sha,
       "--source-ref", "refs/heads/" + BRANCH)


def publish(output, sha, runs, bundle):
    verify_directory(output, sha, runs)
    check_attestation(output, sha, bundle)
    files = {file.name: file for file in output.iterdir()}
    files["SHA256SUMS.sigstore.json"] = bundle
    tag_ref = "git/ref/tags/" + TAG
    tag = api(tag_ref, optional=True)
    if tag is None:
        api("git/refs", method="POST", fields=[("ref", "refs/tags/" + TAG), ("sha", sha)])
        tag = api(tag_ref)
    checked(tag["object"]["type"] == "commit" and tag["object"]["sha"] == sha, "existing tag differs from the qualified commit")
    notes = (f"Valueless testnet software built from {sha}. Verify SHA256SUMS and provenance.json before installation. "
             "The Linux amd64 validator, wallet installers, operator documentation and signed qualification archives "
             "are attached. This release confers no financial or production-network authority.\n\n"
             f"[English and French release notes](https://github.com/{REPO}/blob/{sha}/CHANGELOG.md)")
    entry = release_record()
    if entry is None:
        gh("release", "create", TAG, "--repo", REPO, "--verify-tag", "--target", sha, "--draft", "--prerelease",
           "--latest=false", "--title", TITLE, "--notes", notes)
        entry = release_record()
    checked(entry and entry["target_commitish"] == sha and entry["prerelease"] is True
            and entry["name"] == TITLE and entry["body"].strip() == notes, "an unrelated release already holds the tag")
    all_files = {name: digest_value(p) for name, p in files.items()}
    def list_assets():
        rows = [a for page in api(f"releases/{entry['id']}/assets?per_page=100", pages=True) for a in page]
        checked(len(rows) == len({a["name"] for a in rows}), "duplicate release asset")
        checked(all(a["state"] == "uploaded" for a in rows), "remote asset is still uploading")
        return {a["name"]: a["digest"] for a in rows}
    present = list_assets()
    proof_name = "SHA256SUMS.sigstore.json"
    if proof_name in present and present[proof_name] != all_files[proof_name]:
        # A retry creates another valid timestamped attestation for identical bytes.
        # Preserve the first attached proof after checking both its digest and identity.
        with tempfile.TemporaryDirectory() as directory:
            prior = Path(directory) / proof_name
            gh("release", "download", TAG, "--repo", REPO, "--pattern", proof_name, "--dir", directory)
            checked(digest_value(prior) == present[proof_name], "existing attestation differs from its reported digest")
            check_attestation(output, sha, prior)
        all_files[proof_name] = present[proof_name]
    checked(present is not None and present.items() <= all_files.items(), "previous release asset differs or upload is incomplete")
    for name in sorted(all_files.keys() - present.keys()):
        checked(entry["draft"], "a published release cannot receive replacement content")
        gh("release", "upload", TAG, str(files[name]), "--repo", REPO)
    checked(list_assets() == all_files, "remote asset digest verification failed")
    checked(canonical_source() == sha and api(tag_ref)["object"]["sha"] == sha, "source or immutable tag changed")
    if entry["draft"]:
        api(f"releases/{entry['id']}", method="PATCH", fields=[("draft", "false"), ("prerelease", "true"),
                                                             ("make_latest", "false")])
    result = api(f"releases/{entry['id']}")
    checked(result["draft"] is False and result["prerelease"] is True and result.get("immutable") is True
            and result["tag_name"] == TAG and api(tag_ref)["object"]["sha"] == sha,
            "immutable prerelease or its qualified tag could not be verified")
    print(result["html_url"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["assemble", "publish"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--bundle", type=Path, help="GitHub build attestation for the SHA256SUMS manifest")
    args = parser.parse_args()
    sha = canonical_source()
    runs = gate(sha)
    if args.operation == "assemble":
        assemble(args.output, sha, runs)
    else:
        publish(args.output, sha, runs, args.bundle)


if __name__ == "__main__":
    main()
