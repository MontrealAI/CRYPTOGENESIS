"""Prepare, verify and publish the approved SOVEREIGN Ω v1.0.0 public software package."""

from argparse import ArgumentParser
from base64 import b64encode
from contextlib import contextmanager
from datetime import datetime
from hashlib import file_digest, sha256
from hmac import compare_digest
import json
import os
from pathlib import Path
import re
from shutil import copyfileobj, disk_usage
import stat
from tempfile import TemporaryDirectory
from time import time
from zipfile import ZipFile

from cryptogenesis import codec, history, wallet
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS, _identifier, _integer, _object
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet_storage import regular_fd
from qualification import testnet_prerelease as delivery


TAG = "sovereign-v1.0.0"
TITLE = "SOVEREIGN Ω v1.0.0 — GENESIS ∞"
ARTIFACT = "sovereign-v1.0.0-public-delivery"
MANIFEST = "sovereign.production-release-manifest.v1"
ACCEPTANCE = "sovereign.production-release-acceptance.v2"
POLICY = "sovereign.production-publication-policy.v1"
APPROVAL = "sovereign.production-software-publication.v1"
REQUEST = "sovereign.production-software-publication-request.v1"
DOMAIN = b"SOVEREIGN/production-software-publication/v1\x00"
APPROVAL_FILE = "publication-approval.json"
UNSIGNED_CONTROL = frozenset({"release-manifest.json", "acceptance-record.json", "publication-policy.json",
                              "qualified-main-runs.json"})
CONTROL = UNSIGNED_CONTROL | {APPROVAL_FILE}
REVIEW_EVIDENCE = frozenset({"software-integrity", "historical-continuity", "security", "custody", "wallet",
                             "sovereign-access", "consensus", "autonomous-recovery", "disaster-recovery",
                             "succession", "economics", "monetary-constitution", "legal", "genesis-control",
                             "genesis", "operator-topology", "founder-authority", "founder-personal-custody",
                             "institutional-capital"})
REQUIRED_PRODUCTS = frozenset({"source", "validator", "wallet", "verifier"})
PRODUCTS = REQUIRED_PRODUCTS | {"documentation", "provenance", "sdk"}
_SHA256 = re.compile(r"[a-f0-9]{64}")
_GIT = re.compile(r"[a-f0-9]{40}")
_ASSET = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,179}")


def policy_pin(policy):
    return codec.digest(POLICY, policy)


def signing_message(statement):
    return DOMAIN + codec.canonical(statement)


def _verify_policy(policy, pin, backend):
    _object(policy, {"schema", "threshold", "signers"}, "production publication policy")
    history._commitment(pin, "independently trusted production publication policy")
    delivery.checked(policy["schema"] == POLICY and compare_digest(policy_pin(policy), pin),
                     "production publication policy differs from the enrolled pin")
    signers = _object(policy["signers"], label="publication signers")
    delivery.checked(3 <= len(signers) <= 7, "publication requires three to seven release authorities")
    quorum = _integer(policy["threshold"], len(signers) * 2 // 3 + 1, len(signers), "publication quorum")
    keys = set()
    for name, entry in signers.items():
        _identifier(name, "production release authority")
        _object(entry, set(PQ_ONLY_ALGORITHMS), "production release signer keys")
        for algorithm, public in entry.items():
            delivery.checked(backend.validate_public_key(algorithm, public) and public not in keys,
                             "production authorities require disjoint valid keys")
            keys.add(public)
    return signers, quorum


def _window(statement):
    issued = _integer(statement["issued_at"], label="publication issuance")
    expires = _integer(statement["valid_until"], issued + 1, label="publication expiry")
    return issued, expires


def _require_current(window):
    issued, expires = window
    _integer(int(time()), issued, expires - 1, "publication approval is outside its validity window")


def _verify_approval(policy, pin, approval, expected, backend):
    signers, quorum = _verify_policy(policy, pin, backend)
    _object(approval, {"statement", "signatures"}, "publication approval")
    statement = _object(approval["statement"], expected.keys() | {"issued_at", "valid_until"}, "publication statement")
    delivery.checked(all(statement[field] == value for field, value in expected.items()),
                     "publication approval differs from the exact software and accepted evidence")
    window = _window(statement)
    signatures = _object(approval["signatures"], label="publication signatures")
    delivery.checked(signatures.keys() <= signers.keys() and len(signatures) >= quorum,
                     "publication needs its enrolled release quorum")
    message = signing_message(statement)
    for name, entry in signatures.items():
        _object(entry, set(PQ_ONLY_ALGORITHMS), "publication signature bundle")
        delivery.checked(all(backend.verify(algorithm, signers[name][algorithm], proof, message)
                             for algorithm, proof in entry.items()), "invalid native production publication signature")
    return window


def _identity(source, tree):
    delivery.checked(_GIT.fullmatch(source) and _GIT.fullmatch(tree), "exact production Git source and tree are required")
    return {"repository": delivery.REPO, "tag": TAG, "source": source, "tree": tree}


def _check_qualification_records(runs):
    prefix = f"https://github.com/{delivery.REPO}/actions/runs/"
    for name, record in runs.items():
        _object(record, {"id", "attempt", "url", "jobs"}, "canonical main run record")
        identifier = delivery.positive_id(record["id"])
        attempt = delivery.positive_id(record["attempt"])
        url = prefix + str(identifier)
        jobs = record["jobs"]
        delivery.checked(record["url"] == url and type(jobs) is list, "invalid canonical main qualification record")
        job_names, job_ids = [], set()
        for job in jobs:
            _object(job, {"id", "name", "url", "attempt", "conclusion"}, "canonical main job record")
            job_id = delivery.positive_id(job["id"])
            conclusion = job["conclusion"]
            delivery.checked(type(job["name"]) is str and job_id not in job_ids
                             and job["url"] == f"{url}/job/{job_id}" and delivery.positive_id(job["attempt"]) <= attempt
                             and (conclusion == "success" or
                                  conclusion == "skipped" and job["name"] in delivery.SKIPPABLE_MAIN_JOBS.get(name, ())),
                             "wrong or unsuccessful required canonical main job")
            job_names.append(job["name"])
            job_ids.add(job_id)
        delivery.checked(sorted(job_names) == sorted(delivery.JOBS[name]), "incomplete canonical main job roster")


def _read_controls(directory, identity, expected_runs=None, *, signed):
    delivery.checked(not directory.is_symlink(), "production delivery must be a real local directory")
    controls = CONTROL if signed else UNSIGNED_CONTROL
    control = {name: read_bounded(directory / name, codec.MAX_BYTES) for name in controls}
    manifest = _object(codec.loads(control["release-manifest.json"]),
                       identity.keys() | {"schema", "files"}, "production release manifest")
    delivery.checked(manifest["schema"] == MANIFEST and all(manifest[field] == value for field, value in identity.items()),
                     "production manifest differs from the selected source and tree")
    acceptance = _object(codec.loads(control["acceptance-record.json"]),
                         identity.keys() | {"schema", "evidence"}, "production acceptance record")
    delivery.checked(acceptance["schema"] == ACCEPTANCE,
                     "production publication requires the constitutional acceptance record")
    delivery.checked(all(acceptance[field] == value for field, value in identity.items()),
                     "production acceptance differs from the selected source and tree")
    evidence = _object(acceptance["evidence"], REVIEW_EVIDENCE, "production acceptance evidence")
    for receipt in evidence.values():
        history._commitment(receipt, "independent production review evidence commitment")
    runs = codec.loads(control["qualified-main-runs.json"])
    delivery.checked(type(runs) is dict and runs.keys() == delivery.JOBS.keys()
                     and (expected_runs is None or runs == expected_runs),
                     "production package lacks the exact canonical main qualification matrix")
    _check_qualification_records(runs)
    expected = {**identity, "schema": APPROVAL, "purpose": "software-publication",
                "manifest_sha256": sha256(control["release-manifest.json"]).hexdigest(),
                "acceptance_sha256": sha256(control["acceptance-record.json"]).hexdigest(),
                "main_qualification_sha256": sha256(control["qualified-main-runs.json"]).hexdigest()}
    files = _object(manifest["files"], label="production public software assets")
    return expected, files, control


def _check_inventory(directory, filenames, controls):
    delivery.checked(all(_ASSET.fullmatch(name) and name not in CONTROL for name in filenames)
                     and len({name.casefold() for name in filenames | CONTROL}) == len(filenames) + len(CONTROL)
                     and {path.name for path in directory.iterdir()} == filenames | controls,
                     "unexpected, missing or ambiguous production release files")


def _asset_record(path, product, *, expected_size=None):
    delivery.checked(type(product) is str and product in PRODUCTS, "unrecognized production asset product")
    with os.fdopen(regular_fd(path), "rb") as asset:
        with _measure_asset(asset, path, product, expected_size) as record:
            return record


@contextmanager
def _measure_asset(asset, path, product, expected_size):
    before = os.fstat(asset.fileno())
    delivery.checked(stat.S_ISREG(before.st_mode), "production assets must be regular files")
    size = _integer(before.st_size, 1, delivery.MAX_ASSET, "production asset size")
    delivery.checked(expected_size is None or size == expected_size,
                     f"production asset differs from its signed inventory: {path.name}")
    digest = file_digest(asset, "sha256").hexdigest()
    yield {"product": product, "bytes": size, "sha256": digest}
    after = os.fstat(asset.fileno())
    delivery.checked((after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                     == (size, before.st_mtime_ns, before.st_ctime_ns),
                     "production asset changed during verification")


@contextmanager
def open_verified_asset(manifest, path, *, product):
    """Read one asset from an authenticated production manifest on the verified descriptor."""
    delivery.checked(_ASSET.fullmatch(path.name) and path.name not in CONTROL,
                     "invalid production asset filename")
    expected = _object(manifest["files"].get(path.name), {"product", "bytes", "sha256"},
                       "authorized production asset")
    size = _integer(expected["bytes"], 1, delivery.MAX_ASSET, "production asset size")
    with os.fdopen(regular_fd(path), "rb") as asset, _measure_asset(asset, path, product, size) as record:
        delivery.checked(expected == record, f"production asset differs from its signed inventory: {path.name}")
        asset.seek(0)
        yield asset


def _require_products(products):
    delivery.checked(REQUIRED_PRODUCTS <= products, "production source, validator, wallet and verifier are required")


def _check_controls_unchanged(directory, control):
    delivery.checked(all(read_bounded(directory / name, codec.MAX_BYTES) == contents for name, contents in control.items()),
                     "production control files changed during verification")


def _verify_assets(directory, files, controls):
    _check_inventory(directory, files.keys(), controls)
    products = set()
    for name, asset in files.items():
        _object(asset, {"product", "bytes", "sha256"}, "production asset")
        size = _integer(asset["bytes"], 1, delivery.MAX_ASSET, "production asset size")
        delivery.checked(_asset_record(directory / name, asset["product"], expected_size=size) == asset,
                         f"production asset differs from its signed inventory: {name}")
        products.add(asset["product"])
    _require_products(products)
    _check_inventory(directory, files.keys(), controls)


def manifest(directory, products, source, tree):
    """Hash a flat, explicitly classified public inventory for the exact software release."""
    identity = _identity(source, tree)
    delivery.checked(not directory.is_symlink(), "production delivery must be a real local directory")
    products = _object(products, label="production asset product classification")
    controls = {path.name for path in directory.iterdir()} & (UNSIGNED_CONTROL - {"release-manifest.json"})
    _check_inventory(directory, products.keys(), controls)
    files = {name: _asset_record(directory / name, product) for name, product in products.items()}
    _require_products({asset["product"] for asset in files.values()})
    _check_inventory(directory, files.keys(), controls)
    return {**identity, "schema": MANIFEST, "files": files}


def _request(expected, issued, expires):
    statement = {**expected, "issued_at": issued, "valid_until": expires}
    return {"schema": REQUEST, "statement": statement,
            "transcript_base64": b64encode(signing_message(statement)).decode("ascii")}


def prepare(directory, source, tree, pin, issued, expires, *, backend=None):
    """Prepare a reviewable unsigned request using public inputs and an independent policy pin."""
    expected, files, control = _read_controls(directory, _identity(source, tree), signed=False)
    request = _request(expected, issued, expires)
    window = _window(request["statement"])
    _verify_policy(codec.loads(control["publication-policy.json"]), pin,
                   backend if backend is not None else OpenSSLCrypto())
    _verify_assets(directory, files, UNSIGNED_CONTROL)
    _check_controls_unchanged(directory, control)
    _require_current(window)
    return request


def assemble(directory, source, tree, pin, request_path, fragments, *, backend=None):
    """Verify detached publication signatures before assembling the signed public approval."""
    expected, files, control = _read_controls(directory, _identity(source, tree), signed=False)
    retained = read_bounded(request_path, codec.MAX_BYTES)
    request = _object(codec.loads(retained), {"schema", "statement", "transcript_base64"}, "publication request")
    statement = _object(request["statement"], label="publication request statement")
    reconstructed = _request(expected, statement["issued_at"], statement["valid_until"])
    delivery.checked(retained == codec.canonical(reconstructed) + b"\n",
                     "publication request differs from the exact prepared statement and transcript")
    delivery.checked(1 <= len(fragments) <= 7, "provide one to seven detached publication signature fragments")
    signatures = {}
    for path in fragments:
        fragment = _object(wallet.read_json(path), {"authority", "signatures"}, "detached publication signature")
        authority = _identifier(fragment["authority"], "production release authority")
        delivery.checked(authority not in signatures, "duplicate publication authority")
        signatures[authority] = fragment["signatures"]
    approval = {"statement": reconstructed["statement"], "signatures": signatures}
    window = _verify_approval(codec.loads(control["publication-policy.json"]), pin, approval, expected,
                              backend if backend is not None else OpenSSLCrypto())
    _verify_assets(directory, files, UNSIGNED_CONTROL)
    _check_controls_unchanged(directory, control)
    _require_current(window)
    return approval


def verify(directory, source, tree, pin, *, expected_runs=None, backend=None):
    """Check the independently authorized package without executing an asset or granting activation."""
    expected, files, control = _read_controls(directory, _identity(source, tree), expected_runs, signed=True)
    window = _verify_approval(codec.loads(control["publication-policy.json"]), pin,
                              codec.loads(control[APPROVAL_FILE]), expected,
                              backend if backend is not None else OpenSSLCrypto())
    _verify_assets(directory, files, CONTROL)
    _check_controls_unchanged(directory, control)
    return window


def unpack_delivery(archive, output):
    """Extract a flat public package into a fresh directory."""
    with ZipFile(archive) as package:
        entries = package.infolist()
        names = {entry.filename.casefold() for entry in entries}
        delivery.checked(len(names) == len(entries) and CONTROL <= {entry.filename for entry in entries}
                         and all(_ASSET.fullmatch(entry.filename) and 0 < entry.file_size <= delivery.MAX_ASSET
                                 for entry in entries), "invalid production staging archive inventory")
        delivery.checked(sum(entry.file_size for entry in entries) < disk_usage(output.parent).free,
                         "insufficient disk space for the production staging inventory")
        output.mkdir()
        for entry in entries:
            with package.open(entry) as source_file, (output / entry.filename).open("xb") as target:
                copyfileobj(source_file, target)


def _receive(artifact_id, digest, source, output):
    delivery.positive_id(artifact_id)
    delivery.checked(_SHA256.fullmatch(digest), "provide the retained SHA-256 of the staging artifact")
    artifact = delivery.api(f"actions/artifacts/{artifact_id}")
    run_id = delivery.positive_id(artifact["workflow_run"]["id"])
    run = delivery.api(f"actions/runs/{run_id}")
    delivery.checked(artifact["id"] == artifact_id and artifact["name"] == ARTIFACT and artifact["expired"] is False
                     and artifact["workflow_run"]["head_sha"] == source and artifact["digest"] == "sha256:" + digest
                     and run["id"] == run_id and run["head_sha"] == source and run["status"] == "completed"
                     and run["conclusion"] == "success"
                     and run.get("path") == ".github/workflows/production-stage.yml"
                     and run.get("head_branch") == "release/" + TAG and run.get("event") == "workflow_dispatch"
                     and all(run[field]["full_name"] == delivery.REPO for field in ("head_repository", "repository")),
                     "staging artifact does not match a successful exact-source canonical repository run")
    with TemporaryDirectory(dir=output.parent) as staging:
        archive = Path(staging) / "delivery.zip"
        with archive.open("xb") as file:
            delivery.gh("api", f"repos/{delivery.REPO}/actions/artifacts/{artifact_id}/zip", stdout=file)
        delivery.checked(archive.stat().st_size == artifact["size_in_bytes"]
                         and compare_digest(delivery.checksum(archive), digest), "staging download differs from its pin")
        unpack_delivery(archive, output)
    return run_id


def verify_published(directory, source, tree, pin):
    """Download and verify the immutable official release against the enrolled stage."""
    entry = delivery.api("releases/tags/" + TAG, optional=True)
    if entry is None or entry.get("draft") is True:
        return None
    identifier = delivery.positive_id(entry["id"])
    target = delivery.api("git/ref/tags/" + TAG)["object"]
    delivery.checked(entry.get("tag_name") == TAG and entry.get("target_commitish") == source
                     and entry.get("name") == TITLE and entry.get("draft") is False
                     and entry.get("prerelease") is False and entry.get("immutable") is True
                     and (target.get("type"), target.get("sha")) == ("commit", source),
                     "official immutable release differs from the independently enrolled source")
    issued, expires = verify(directory, source, tree, pin)
    timestamp = entry.get("published_at")
    delivery.checked(type(timestamp) is str, "official release has no authenticated publication timestamp")
    published = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    delivery.checked(published.tzinfo is not None and issued <= published.timestamp() < expires,
                     "official release publication is outside the enrolled approval window")
    inventory = delivery.assets_by_name(identifier)
    files = {path.name: (path.stat().st_size, delivery.digest_value(path)) for path in directory.iterdir()}
    delivery.checked(files == {name: (row["size"], row["digest"]) for name, row in inventory.items()},
                     "official release asset inventory differs from the approved stage")
    with TemporaryDirectory() as temporary:
        for name, (size, digest) in files.items():
            path = Path(temporary) / name
            asset_id = delivery.positive_id(inventory[name]["id"])
            with path.open("xb") as target:
                delivery.gh("api", "-H", "Accept: application/octet-stream",
                            f"repos/{delivery.REPO}/releases/assets/{asset_id}", stdout=target, timeout=120)
            delivery.checked((path.stat().st_size, delivery.digest_value(path)) == (size, digest),
                             "downloaded official release asset differs from the signed inventory")
            path.unlink()
    return {"id": identifier, "source": source, "tree": tree, "tag": TAG, "published_at": timestamp,
            "asset_count": len(files), "manifest_sha256": files["release-manifest.json"][1].removeprefix("sha256:")}


def publish(artifact_id, artifact_digest, approved_source, policy_pin_value, selected_id, *, ceremony_valid_until=None):
    delivery.checked(os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and _GIT.fullmatch(approved_source),
                     "production publication requires explicit dispatch with an approved source")
    source = delivery.canonical_release_source(TAG, approved_source)
    tree = delivery.git("rev-parse", source + "^{tree}")
    runs = delivery.gate(source)
    with TemporaryDirectory() as temporary:
        output = Path(temporary) / "assets"
        _receive(artifact_id, artifact_digest, source, output)
        issued, expires = verify(output, source, tree, policy_pin_value, expected_runs=runs)
        if ceremony_valid_until is not None:
            expires = min(expires, _integer(ceremony_valid_until, 1, label="founding ceremony publication deadline"))
        _require_current((issued, expires))

        def recheck_source():
            current = delivery.canonical_release_source(TAG, approved_source)
            delivery.checked(delivery.gate(source) == runs and issued <= int(time()) < expires,
                             "production approval expired or its exact qualification changed before promotion")
            return current

        notes = (f"**THE BIRTH OF A SOVEREIGN ECONOMY**\n\nReviewed source `{source}` and tree `{tree}`. "
                 "Verify the exact release manifest and publication quorum using an independently enrolled policy. "
                 "Constitutional adoption, financial activation and network commissioning have their own recorded decisions.\n\n"
                 f"**LA NAISSANCE D’UNE ÉCONOMIE SOUVERAINE**\n\nRévision examinée `{source}` et arbre `{tree}`. "
                 "Vérifiez le manifeste et le quorum de publication avec une politique obtenue de manière indépendante. "
                 "L’adoption constitutionnelle, l’activation financière et la mise en service font l’objet de décisions distinctes.")
        return delivery.publish_verified_files({path.name: path for path in output.iterdir()}, source, selected_id,
                                               tag=TAG, title=TITLE, notes=notes, prerelease=False,
                                               recheck_source=recheck_source)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    stage = ArgumentParser(add_help=False)
    stage.add_argument("directory", type=Path)
    stage.add_argument("--approved-source", required=True)
    stage.add_argument("--tree", required=True)
    curated = commands.add_parser("manifest", parents=[stage], help="hash and classify the exact public assets")
    curated.add_argument("--products", type=Path, required=True, help="JSON object mapping public filenames to products")
    commands.add_parser("capture-qualification", parents=[stage], help="retain the authenticated main-push run records")
    authorized = ArgumentParser(add_help=False)
    authorized.add_argument("--policy-pin", required=True)
    request = commands.add_parser("prepare", parents=[stage, authorized], help="write an unsigned publication request")
    request.add_argument("--issued-at", type=int, required=True)
    request.add_argument("--valid-until", type=int, required=True)
    request.add_argument("--output", type=Path, required=True, help="request destination outside the public directory")
    assembled = commands.add_parser("assemble", parents=[stage, authorized], help="verify and combine detached signatures")
    assembled.add_argument("--request", type=Path, required=True)
    assembled.add_argument("--fragment", type=Path, action="append", required=True)
    commands.add_parser("verify", parents=[stage, authorized], help="verify a complete signed publication package")
    promote = commands.add_parser("publish", help="promote staged software through the manual release workflow")
    promote.add_argument("--artifact-id", type=int, required=True)
    promote.add_argument("--artifact-sha256", required=True)
    promote.add_argument("--release-id", type=int)
    promote.add_argument("--ceremony-valid-until", type=int)
    promote.add_argument("--approved-source", required=True)
    args = parser.parse_args(argv)
    if args.command == "publish":
        publish(args.artifact_id, args.artifact_sha256, args.approved_source,
                os.environ.get("SOVEREIGN_PUBLICATION_POLICY_PIN", ""), args.release_id,
                ceremony_valid_until=args.ceremony_valid_until)
        return

    directory, source, tree = args.directory, args.approved_source, args.tree
    try:
        if args.command == "manifest":
            pieces = manifest(directory, wallet.read_json(args.products), source, tree)
            wallet.write_json(directory / "release-manifest.json", pieces)
        elif args.command == "capture-qualification":
            _identity(source, tree)
            delivery.checked(directory.is_dir() and not directory.is_symlink(), "production delivery must be a real local directory")
            delivery.checked(delivery.git("rev-parse", source + "^{tree}") == tree,
                             "selected qualification tree differs from the local Git object")
            wallet.write_json(directory / "qualified-main-runs.json", delivery.gate(source))
        elif args.command == "prepare":
            delivery.checked(not args.output.resolve().is_relative_to(directory.resolve()),
                             "retain the unsigned publication request outside public delivery")
            prepared = prepare(directory, source, tree, args.policy_pin, args.issued_at, args.valid_until)
            wallet.write_json(args.output, prepared)
        elif args.command == "assemble":
            approval = assemble(directory, source, tree, args.policy_pin, args.request, args.fragment)
            wallet.write_json(directory / APPROVAL_FILE, approval)
        else:
            issued, valid_until = verify(directory, source, tree, args.policy_pin)
            print(json.dumps({"source": source, "tree": tree, "tag": TAG, "publication_issued_at": issued,
                              "publication_valid_until": valid_until, "scope": "software-publication",
                              "package_verified": True}))
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
