"""Assemble and verify repository-attested software without financial admission."""
from argparse import ArgumentParser
from datetime import datetime
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
from tarfile import open as open_tar
from tempfile import TemporaryDirectory
from tomllib import loads as toml_loads
from zipfile import ZipFile

from cryptogenesis import codec, financial_gate
from cryptogenesis.research_storage import read_bounded
from qualification import production_release as legacy, successor_qualification as successor
from qualification.repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity, V333_TAG

D = legacy.delivery
SCHEMA = financial_gate.REPOSITORY_SOFTWARE_MANIFEST
RECEIPT = "sovereign.repository-software-readback.v1"
MANIFEST = "repository-software-manifest.json"
RUNS = "qualified-main-runs.json"
SUMS = "SHA256SUMS"
PROOF = "SHA256SUMS.sigstore.json"
EVIDENCE = "repository-producer-evidence.json"
CONTROLS = frozenset({MANIFEST, RUNS, SUMS, PROOF})
WORKFLOW = D.REPO + "/.github/workflows/production-repository-release.yml"
BROWSER_WORKFLOW = ".github/workflows/wallet-browser.yml"
BROWSER_ARTIFACT = "browser-wallet-qualification"
ARM_IDENTITY = "installed-macos-arm64.json"


def expected_products(source, *, identity=LEGACY_IDENTITY):
    identity.document(source, "0" * 40)
    prefix = source[:12]
    core = "CRYPTOGENESIS-SOVEREIGN-" + prefix
    wallet = "SOVEREIGN-WALLET-" + prefix
    return {
        core + ".tar.gz": "source", core + ".runtime-lock.json": "provenance",
        core + ".bom.json": "provenance", "sovereign-validator-linux-amd64": "validator",
        identity.wheel: "validator", wallet + ".tar.gz": "wallet",
        f"SOVEREIGN-GENESIS-VERIFIER-{prefix}.zip": "verifier", EVIDENCE: "provenance",
        wallet + "-macos.zip": "wallet", wallet + "-windows-x64.zip": "wallet",
        wallet + "-browser.html": "wallet", wallet + "-browser-relay.html": "wallet",
    }


def _qualification(raw, *, identity=LEGACY_IDENTITY):
    runs = codec.loads(raw)
    D.checked(type(runs) is dict and runs.keys() == D.JOBS.keys(),
              "repository distribution requires the complete canonical job roster")
    legacy._check_qualification_records(runs, successor=not identity.legacy)
    D.checked(len({row["id"] for row in runs.values()}) == len(runs),
              "duplicate canonical run identity")
    jobs = [job["id"] for row in runs.values() for job in row["jobs"]]
    D.checked(len(set(jobs)) == len(jobs), "duplicate canonical job identity")
    return runs


def _successor_inputs(directory, source, identity):
    macos_zip = f"SOVEREIGN-WALLET-{source[:12]}-macos.zip"
    return {"identity": identity, "wheel_sha256": D.checksum(directory / identity.wheel),
            "macos_sha256": D.checksum(directory / macos_zip)}


def check_successor_evidence(directory, source, tree):
    """Verify the retained offline qualification using the signed producer inventory."""
    record = codec.loads(read_bounded(directory / EVIDENCE, codec.MAX_BYTES))
    D.checked(type(record) is dict and record.get("schema") == "sovereign.repository-producers.v1"
              and record.get("source") == source and record.get("tree") == tree
              and record.get("repository") == D.REPO and "supplemental_qualification" in record,
              "successor producer identity or supplemental qualification missing")
    if record.get("tag") == V333_TAG:
        lane = (successor.MERGED_189 if (source, tree) == (successor.MERGE_189, successor.TREE_189)
                else successor.V333_LANE)
        successor.verify(record["supplemental_qualification"], source, tree, lane=lane)
    else:
        successor.verify(record["supplemental_qualification"], source, tree)
    return record


def _successor_evidence(directory, source, tree, identity):
    evidence = check_successor_evidence(directory, source, tree)
    identity_fields = identity.manifest_identity(source, tree)
    D.checked(all(evidence.get(key) == value for key, value in identity_fields.items()),
              "missing or mismatched successor producer evidence")
    lane = successor.lane_for(identity)
    supplement = evidence.get("successor_qualification")
    D.checked(type(supplement) is dict and supplement.get("schema") == "sovereign.successor-qualification.v1"
              and (supplement["source"], supplement["tree"], supplement["pull_request"])
              == (source, tree, successor.expected_pr(source, lane))
              and type(supplement.get("runs")) is dict and supplement["runs"].keys() == set(successor.REQUIRED)
              and all(type(run) is int and run > 0 for run in supplement["runs"].values())
              and len(set(supplement["runs"].values())) == len(successor.REQUIRED),
              "missing or mismatched successor supplemental qualification")
    inputs = _successor_inputs(directory, source, identity)
    frozen, intel = supplement["canonical_frozen"], supplement["intel_wallet"]
    D.checked((frozen["run"]["id"], intel["run"]["id"]) == (supplement["runs"][successor.CANONICAL_SPEC],
              supplement["runs"][successor.INTEL_KEY]) and frozen["artifacts"] and intel["artifacts"]
              and supplement["installed_wheel_sha256"] == inputs["wheel_sha256"],
              "successor frozen, installed wallet or wheel bindings differ")
    origins = evidence["supplemental_qualification"]["origins"]
    successor.check_frozen(frozen["comparison"], origins["base"], origins["head"], tree, lane=lane)
    D.checked(frozen["comparison"]["prospective_merge"]["commit"] == source,
              "successor comparison is outside the canonical merge")
    successor.check_macos_identity(evidence["installed_macos_arm64"]["installed_identity"],
                                   source, tree, "arm64", identity, inputs["macos_sha256"])
    successor.check_macos_identity(intel["installed_identity"], source, tree, "x86_64", identity, inputs["macos_sha256"])
    return evidence


def recheck_successor(directory, source, tree, *, identity):
    """Refuse a changed or expired qualification before advancing publication."""
    if identity.legacy:
        return
    evidence = _successor_evidence(directory, source, tree, identity)
    core = evidence["supplemental_qualification"]
    if identity.tag == V333_TAG:
        successor.recheck(core, source, tree, lane=successor.V333_LANE)
    else:
        successor.recheck(core, source, tree)
    retained = evidence["successor_qualification"]
    observed = successor.canonical_extras(directory, source, tree, core, selected=retained["runs"],
                                          **_successor_inputs(directory, source, identity))
    D.checked(observed == retained, "live successor receipts changed since assembly")
    browser = evidence["browser_qualification"]
    run = D.positive_id(browser["run"])
    D.checked(_browser_plan(source, run, require_latest=True)[2] == browser, "canonical browser dispatch changed")
    pages = D.api(f"actions/runs/{run}/artifacts?per_page=100", pages=True)
    live = [a for page in pages for a in page["artifacts"] if a["name"] == BROWSER_ARTIFACT and not a["expired"]]
    retained = [a for a in evidence["artifacts"] if a["workflow"] == "wallet-browser"]
    D.checked(len(live) == len(retained) == 1 and live[0]["workflow_run"]["id"] == run
              and live[0]["workflow_run"]["head_sha"] == source
              and retained[0] == {"workflow": "wallet-browser", "name": BROWSER_ARTIFACT,
                                  "id": live[0]["id"], "run": run, "sha256": live[0]["digest"],
                                  "bytes": live[0]["size_in_bytes"]}, "canonical browser artifact changed")


def _runtime_files(archive, prefix, identity):
    """Compare application bytes across packaging hosts, excluding generated wheel metadata."""
    names = [name.removeprefix(prefix) for name in archive.namelist() if name.startswith(prefix)]
    D.checked(len(names) == len(set(names)), "duplicate desktop runtime entry")
    files = {}
    for name in names:
        if not name.startswith(identity.dist_info + "/"):
            with archive.open(prefix + name) as stream:
                files[name] = file_digest(stream, "sha256").hexdigest()
    D.checked("cryptogenesis/chartered_procedure.py" in files, "missing desktop continuity procedure")
    return files


def _verify_successor_desktop(directory, source, tree, identity):
    wheel = directory / identity.wheel
    identity.verify_wheel(wheel)
    prefix = f"SOVEREIGN-WALLET-{source[:12]}"
    with open_tar(directory / (prefix + ".tar.gz"), mode="r:gz") as archive:
        members = archive.getnames()
        D.checked(len(members) == len(set(members)), "duplicate Linux wallet package member")
        install = archive.getmember("SOVEREIGN-WALLET/install.json")
        embedded = archive.getmember("SOVEREIGN-WALLET/" + wheel.name)
        D.checked(install.isfile() and 0 < install.size <= codec.MAX_BYTES and embedded.isfile()
                  and embedded.size == wheel.stat().st_size, "invalid Linux wallet distribution inventory")
        with archive.extractfile(install) as document, archive.extractfile(embedded) as binary:
            manifest = json.load(document)
            D.checked((manifest["source_commit"], manifest["wheel"], manifest["wheel_sha256"])
                      == (source, wheel.name, D.checksum(wheel))
                      and file_digest(binary, "sha256").hexdigest() == manifest["wheel_sha256"],
                      "Linux wallet package differs from the exact release wheel")
    if identity.tag == V333_TAG:
        with ZipFile(wheel) as package:
            expected = _runtime_files(package, "", identity)
        with ZipFile(directory / (prefix + "-macos.zip")) as archive:
            runtime = "SOVEREIGN Wallet.app/Contents/Resources/runtime/"
            D.checked(_runtime_files(archive, runtime, identity) == expected,
                      "macOS runtime differs from the selected release wheel")
    with ZipFile(directory / (prefix + "-windows-x64.zip")) as archive:
        members = archive.namelist()
        D.checked(len(members) == len(set(members)), "duplicate Windows wallet package member")
        manifest = archive.getinfo("SOVEREIGN-WALLET/install.json")
        metadata = [entry for entry in archive.infolist() if entry.filename.endswith(".dist-info/METADATA")]
        D.checked(0 < manifest.file_size <= codec.MAX_BYTES and len(metadata) == 1
                  and metadata[0].filename == f"SOVEREIGN-WALLET/wallet/{identity.dist_info}/METADATA"
                  and 0 < metadata[0].file_size <= 1_048_576, "invalid Windows wallet embedded package identity")
        record = json.loads(archive.read(manifest))
        D.checked(record["source_commit"] == source, "Windows wallet package belongs to another source")
        identity.verify_metadata(archive.read(metadata[0]))
        if identity.tag == V333_TAG:
            D.checked(_runtime_files(archive, "SOVEREIGN-WALLET/wallet/", identity) == expected
                      and record.get("schema") == "cryptogenesis.wallet.windows-install.v1"
                      and type(record.get("files")) is dict
                      and all(record["files"].get("wallet/" + name) == checksum
                              for name, checksum in expected.items()),
                      "Windows runtime or installation manifest differs from the selected release wheel")
    receipt = directory / ARM_IDENTITY
    raw = read_bounded(receipt, codec.MAX_BYTES)
    installed = codec.loads(raw)
    successor.check_macos_identity(installed, source, tree, "arm64", identity,
                                   D.checksum(directory / (prefix + "-macos.zip")))
    receipt.unlink()
    return {"sha256": sha256(raw).hexdigest(), "installed_identity": installed}


def build_manifest(directory, source, tree, *, identity=LEGACY_IDENTITY):
    """Create an unsigned candidate manifest, not an acceptance record."""
    manifest_identity = identity.manifest_identity(source, tree)
    products = expected_products(source, identity=identity)
    D.checked(directory.is_dir() and not directory.is_symlink(), "invalid software directory")
    runs_raw = read_bounded(directory / RUNS, codec.MAX_BYTES)
    _qualification(runs_raw, identity=identity)
    legacy._check_inventory(directory, products.keys(), {RUNS})
    if not identity.legacy:
        identity.verify_wheel(directory / identity.wheel)
        _successor_evidence(directory, source, tree, identity)
    files = {name: legacy._asset_record(directory / name, product) for name, product in products.items()}
    legacy._check_inventory(directory, files.keys(), {RUNS})
    legacy._check_controls_unchanged(directory, {RUNS: runs_raw})
    return {**manifest_identity, "schema": SCHEMA, "financial_activation": False,
            "qualification_sha256": sha256(runs_raw).hexdigest(), "files": files}


def _browser_plan(source, run_id, *, review=False, require_latest=False, identity=LEGACY_IDENTITY):
    identifier = D.positive_id(run_id)
    run = D.api(f"actions/runs/{identifier}")
    branch, event = (successor.lane_for(identity).branch, "pull_request") if review else ("main", "workflow_dispatch")
    D.checked(run["id"] == identifier and run["path"] == BROWSER_WORKFLOW
              and (run["head_sha"], run["head_branch"], run["event"]) == (source, branch, event)
              and run["repository"]["full_name"] == D.REPO == run["head_repository"]["full_name"]
              and (run["status"], run["conclusion"]) == ("completed", "success"),
              "browser qualification must be the completed canonical-source main dispatch")
    if require_latest:
        successor.require_latest_run(identifier, "wallet-browser", source, branch, event)
    attempt = D.positive_id(run["run_attempt"])
    pages = D.api(f"actions/runs/{identifier}/attempts/{attempt}/jobs?per_page=100", pages=True)
    jobs = [job for page in pages for job in page["jobs"]]
    D.checked(len(jobs) == 1 and jobs[0]["name"] == "browser-wallet"
              and jobs[0]["head_sha"] == source and jobs[0]["run_attempt"] == attempt
              and jobs[0]["conclusion"] == "success", "browser qualification job differs")
    qualification = {"run": identifier, "attempt": attempt, "job": D.positive_id(jobs[0]["id"])}
    wallet = f"SOVEREIGN-WALLET-{source[:12]}-browser"
    products = [wallet + ".html", wallet + "-relay.html"]
    files = {f"release/{name}": name for name in (*products, SUMS)}
    files.update({name: name for name in ("portable-receipt.json", "bound-receipt.json")})
    return {BROWSER_ARTIFACT: (files, None)}, products, qualification


def _browser_evidence(directory, source, products):
    input_digests = {name: D.checksum(directory / name) for name in products}
    expected = "".join(f"{input_digests[name]}  {name}\n" for name in products).encode("ascii")
    D.checked(read_bounded(directory / SUMS, codec.MAX_BYTES) == expected, "browser producer checksums differ")
    (directory / SUMS).unlink()
    results = {}
    for mode in ("portable", "bound"):
        path = directory / f"{mode}-receipt.json"
        record = codec.loads(read_bounded(path, codec.MAX_BYTES))
        D.checked(record["source"] == source and record["engine"] == "chromium"
                  and record["bundled_network_profile"] is (mode == "bound")
                  and record["languages"] == ["en-CA", "fr-CA"]
                  and record["certified_payment"]["state"] == "certified"
                  and record["independent_browser_settlement"] is True
                  and type(record["local_signer_http_requests"]) is int
                  and record["local_signer_http_requests"] == 0,
                  "browser producer receipt differs from the exact valueless journey or product")
        measured = [record["wallet_sha256"], record["relay_sha256"]]
        D.checked(all(re.fullmatch(r"[a-f0-9]{64}", digest) for digest in measured)
                  and (mode != "portable" or measured == list(input_digests.values())),
                  "portable browser receipt differs from the measured distribution bytes")
        results[mode] = record
        path.unlink()
    return results


def write_checksums(directory, digests):
    checksums = "".join(f"{digests[name]}  {name}\n" for name in sorted(digests)).encode("ascii")
    with (directory / SUMS).open("xb") as target:
        target.write(checksums)


def assemble(directory, source, tree, browser_run_id, *, identity=LEGACY_IDENTITY, successor_runs=None):
    """Build the unsigned distribution and retain its exact browser and native origins."""
    from qualification import production_candidate as candidate
    from qualification.production_preparation import assemble_directory

    D.checked(candidate._source_tree(source) == tree, "canonical source tree differs")
    if not identity.legacy:
        project = toml_loads(D.git("show", source + ":pyproject.toml"))["project"]
        D.checked((project["name"], project["version"]) == ("cryptogenesis-omega", identity.package_version),
                  "selected release version differs from the qualified source package")

    D.checked(not directory.exists() and not directory.is_symlink(), "choose a fresh output directory")
    runs = D.gate(source, successor=not identity.legacy)
    native_products, plan = candidate._products(source, runs, identity=identity)
    browser_plan, browser_products, browser_qualification = _browser_plan(
        source, browser_run_id, require_latest=not identity.legacy
    )
    if not identity.legacy:
        for selection, _ in plan["wallet-macos"].values():
            selection["installed-identity.json"] = ARM_IDENTITY
    with assemble_directory(directory) as output:
        artifacts = D.collect_artifacts(source, runs, output, plan)
        artifacts += D.collect_artifacts(source, {"wallet-browser": {"id": browser_run_id}}, output,
                                         {"wallet-browser": browser_plan})
        candidate._verify_source(output, source)
        verifier = candidate._verifier(output, source, tree, repository_profile=True, identity=identity)
        browsers = _browser_evidence(output, source, browser_products)
        D.checked(set(native_products) | {verifier, EVIDENCE, *browser_products}
                  == expected_products(source, identity=identity).keys(),
                  "assembled products differ from the declared inventory")
        evidence = {
            **identity.manifest_identity(source, tree), "schema": "sovereign.repository-producers.v1",
            "artifacts": artifacts, "browser_qualification": browser_qualification, "browser_test_journeys": browsers,
        }
        if not identity.legacy:
            evidence["installed_macos_arm64"] = _verify_successor_desktop(output, source, tree, identity)
            if identity.tag == V333_TAG:
                core = successor.collect(source, tree, lane=successor.V333_LANE)
            else:
                core = successor.collect(source, tree)
            evidence["supplemental_qualification"] = core
            evidence["successor_qualification"] = successor.canonical_extras(
                output, source, tree, core, selected=successor_runs, **_successor_inputs(output, source, identity))
        (output / EVIDENCE).write_bytes(codec.canonical(evidence) + b"\n")
        (output / RUNS).write_bytes(codec.canonical(runs) + b"\n")
        manifest = build_manifest(output, source, tree, identity=identity)
        (output / MANIFEST).write_bytes(codec.canonical(manifest) + b"\n")
        digests = {name: entry["sha256"] for name, entry in manifest["files"].items()}
        digests.update({name: D.checksum(output / name) for name in (MANIFEST, RUNS)})
        write_checksums(output, digests)
        if not identity.legacy:
            recheck_successor(output, source, tree, identity=identity)
        D.checked(D.gate(source, successor=not identity.legacy) == runs,
                  "canonical qualification changed during assembly")
        D.checked(_browser_plan(source, browser_run_id, require_latest=not identity.legacy)[2] == browser_qualification,
                  "canonical browser qualification changed during assembly")
    return D.checksum(directory / MANIFEST)


def verify_attestation(directory, source, proof, *, identity=LEGACY_IDENTITY):
    D.checked(proof.is_file() and not proof.is_symlink(), "required software attestation is missing")
    D.gh("attestation", "verify", str(directory / SUMS), "--bundle", str(proof),
         "--repo", D.REPO, "--signer-workflow", WORKFLOW, "--source-digest", source,
         "--source-ref", "refs/heads/" + identity.branch, "--deny-self-hosted-runners", timeout=120)


def verify_directory(directory, source, tree, manifest_sha256, *, identity=LEGACY_IDENTITY):
    """Authenticate bytes only against a separately retained manifest pin."""
    manifest_identity = identity.manifest_identity(source, tree)
    D.checked(type(manifest_sha256) is str and re.fullmatch(r"[0-9a-f]{64}", manifest_sha256),
              "provide an independently retained repository manifest digest")
    D.checked(directory.is_dir() and not directory.is_symlink(), "invalid software directory")
    products = expected_products(source, identity=identity)
    legacy._check_inventory(directory, products.keys(), CONTROLS)
    raw = {name: read_bounded(directory / name, codec.MAX_BYTES) for name in CONTROLS}
    D.checked(sha256(raw[MANIFEST]).hexdigest() == manifest_sha256, "repository manifest pin differs")
    manifest = codec.loads(raw[MANIFEST])
    D.checked(type(manifest) is dict and set(manifest) == manifest_identity.keys() | {
        "schema", "financial_activation", "qualification_sha256", "files"}
        and manifest["schema"] == SCHEMA and manifest["financial_activation"] is False
        and all(manifest[key] == value for key, value in manifest_identity.items()),
        "invalid repository-only software identity or scope")
    D.checked(manifest["qualification_sha256"] == sha256(raw[RUNS]).hexdigest(),
              "canonical qualification digest differs")
    _qualification(raw[RUNS], identity=identity)
    files = manifest["files"]
    D.checked(type(files) is dict and files.keys() == products.keys()
              and all(type(files[name]) is dict and files[name].get("product") == product
                      for name, product in products.items()), "wrong repository product inventory")
    legacy._verify_assets(directory, files, CONTROLS)
    digests = {name: row["sha256"] for name, row in files.items()}
    digests.update({name: sha256(raw[name]).hexdigest() for name in (MANIFEST, RUNS)})
    expected = "".join(f"{digests[name]}  {name}\n" for name in sorted(digests)).encode("ascii")
    D.checked(raw[SUMS] == expected, "repository checksum manifest differs")
    verify_attestation(directory, source, directory / PROOF, identity=identity)
    legacy._check_controls_unchanged(directory, raw)
    legacy._verify_assets(directory, files, CONTROLS)
    if not identity.legacy:
        identity.verify_wheel(directory / identity.wheel)
        _successor_evidence(directory, source, tree, identity)
    return {**identity.document(source, tree), "schema": RECEIPT, "manifest_sha256": manifest_sha256,
            "asset_count": len(files) + len(CONTROLS), "scope": "software-distribution-only",
            "attestation_verified": True, "immutable_release_verified": False,
            "financial_admission": False, "financial_activation": False}


def _release_identity(entry):
    return {key: entry[key] for key in ("id", "tag_name", "target_commitish", "name",
                                        "draft", "prerelease", "immutable", "published_at")}


def _inventory_identity(inventory):
    return {name: {key: row[key] for key in ("id", "size", "digest", "state")}
            for name, row in inventory.items()}


def _published_inventory(source, release_id, *, identity):
    D.positive_id(release_id)
    entry = legacy._official_release(source, legacy._public_api, identity=identity)
    D.checked(entry is not None and entry["id"] == release_id, "expected immutable release is unavailable")
    timestamp = datetime.fromisoformat(entry["published_at"].replace("Z", "+00:00"))
    D.checked(timestamp.tzinfo is not None, "missing authenticated publication timezone")
    inventory = legacy._public_inventory(release_id)
    D.checked(inventory.keys() == expected_products(source, identity=identity).keys() | CONTROLS,
              "public repository distribution inventory differs")
    return entry, inventory


def _verify_published_bytes(directory, source, tree, manifest_sha256, entry, inventory, *, identity):
    receipt = verify_directory(directory, source, tree, manifest_sha256, identity=identity)
    D.checked(all((directory / name).stat().st_size == row["size"]
                  and D.digest_value(directory / name) == row["digest"] for name, row in inventory.items()),
              "public byte inventory changed")
    release_id = entry["id"]
    latest = legacy._official_release(source, legacy._public_api, identity=identity)
    D.checked(latest is not None and _release_identity(latest) == _release_identity(entry)
              and _inventory_identity(legacy._public_inventory(release_id)) == _inventory_identity(inventory),
              "public release changed during readback")
    return {**receipt, "id": release_id, "published_at": entry["published_at"],
            "immutable_release_verified": True}


def fetch_published(source, tree, manifest_sha256, release_id, destination, *, identity=LEGACY_IDENTITY):
    """Download and check a public immutable release; perform no writes to GitHub."""
    identity.document(source, tree)
    destination = Path(destination)
    D.checked(not destination.exists() and not destination.is_symlink(), "choose a fresh output directory")
    entry, inventory = _published_inventory(source, release_id, identity=identity)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        directory = Path(tmp) / "delivery"
        directory.mkdir(mode=0o700)
        for name, asset in sorted(inventory.items()):
            legacy._download_public_asset(directory / name, asset, identity=identity)
        receipt = _verify_published_bytes(directory, source, tree, manifest_sha256, entry, inventory, identity=identity)
        directory.rename(destination)
    return receipt


def reverify_published(source, tree, manifest_sha256, release_id, directory, *, identity=LEGACY_IDENTITY):
    """Check retained files against the live immutable release without downloading asset payloads."""
    identity.document(source, tree)
    entry, inventory = _published_inventory(source, release_id, identity=identity)
    return _verify_published_bytes(Path(directory), source, tree, manifest_sha256, entry, inventory, identity=identity)


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    for operation in ("verify", "fetch", "reverify"):
        command = commands.add_parser(operation)
        command.add_argument("directory", type=Path)
        command.add_argument("--source", required=True)
        command.add_argument("--tree", required=True)
        command.add_argument("--manifest-sha256", required=True)
        command.add_argument("--release-tag", type=RepositoryReleaseIdentity, default=LEGACY_IDENTITY)
        if operation in ("fetch", "reverify"):
            command.add_argument("--release-id", required=True, type=int)
    args = parser.parse_args()
    if args.operation == "fetch":
        receipt = fetch_published(args.source, args.tree, args.manifest_sha256, args.release_id, args.directory,
                                  identity=args.release_tag)
    elif args.operation == "reverify":
        receipt = reverify_published(args.source, args.tree, args.manifest_sha256, args.release_id, args.directory,
                                      identity=args.release_tag)
    else:
        receipt = verify_directory(args.directory, args.source, args.tree, args.manifest_sha256, identity=args.release_tag)
    print(codec.canonical(receipt).decode("utf-8"))


if __name__ == "__main__":
    main()
