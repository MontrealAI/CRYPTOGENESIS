"""Proposed repository-attested software-only profile; never a financial admission.

This read-only verifier is not wired into the stable publisher or the Genesis
engine. A separate qualified workflow and sovereign admission integration must
exist before the immutable stable tag can be reserved under this profile.
"""
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from cryptogenesis import codec
from cryptogenesis.research_storage import read_bounded
from qualification import production_release as legacy

D = legacy.delivery
SCHEMA = "sovereign.repository-software-distribution.v1"
RECEIPT = "sovereign.repository-software-readback.v1"
MANIFEST = "repository-software-manifest.json"
RUNS = "qualified-main-runs.json"
SUMS = "SHA256SUMS"
PROOF = "SHA256SUMS.sigstore.json"
CONTROLS = frozenset({MANIFEST, RUNS, SUMS, PROOF})
# Proposed dedicated workflow identity. Do not substitute the TEST publisher.
WORKFLOW = D.REPO + "/.github/workflows/production-repository-release.yml"


def expected_products(source):
    legacy._identity(source, "0" * 40)
    prefix = source[:12]
    core = "CRYPTOGENESIS-SOVEREIGN-" + prefix
    wallet = "SOVEREIGN-WALLET-" + prefix
    return {
        core + ".tar.gz": "source", core + ".runtime-lock.json": "provenance",
        core + ".bom.json": "provenance", "sovereign-validator": "validator",
        D.WHEEL: "verifier", wallet + ".tar.gz": "wallet",
        wallet + "-macos.zip": "wallet", wallet + "-windows-x64.zip": "wallet",
        wallet + "-browser.html": "wallet", wallet + "-browser-relay.html": "wallet",
    }


def _qualification(raw):
    runs = codec.loads(raw)
    D.checked(type(runs) is dict and runs.keys() == D.JOBS.keys(),
              "repository distribution requires the complete canonical job roster")
    legacy._check_qualification_records(runs)
    D.checked(len({row["id"] for row in runs.values()}) == len(runs),
              "duplicate canonical run identity")
    jobs = [job["id"] for row in runs.values() for job in row["jobs"]]
    D.checked(len(set(jobs)) == len(jobs), "duplicate canonical job identity")
    return runs


def build_manifest(directory, source, tree):
    """Create an unsigned candidate manifest, not an acceptance record."""
    identity = legacy._identity(source, tree)
    products = expected_products(source)
    D.checked(directory.is_dir() and not directory.is_symlink(), "invalid software directory")
    runs_raw = read_bounded(directory / RUNS, codec.MAX_BYTES)
    _qualification(runs_raw)
    legacy._check_inventory(directory, products.keys(), {RUNS})
    files = {name: legacy._asset_record(directory / name, product) for name, product in products.items()}
    legacy._check_inventory(directory, files.keys(), {RUNS})
    legacy._check_controls_unchanged(directory, {RUNS: runs_raw})
    return {**identity, "schema": SCHEMA, "financial_activation": False,
            "qualification_sha256": sha256(runs_raw).hexdigest(), "files": files}


def verify_directory(directory, source, tree, manifest_sha256):
    """Authenticate bytes only against a separately retained manifest pin."""
    identity = legacy._identity(source, tree)
    D.checked(type(manifest_sha256) is str and re.fullmatch(r"[0-9a-f]{64}", manifest_sha256),
              "provide an independently retained repository manifest digest")
    D.checked(directory.is_dir() and not directory.is_symlink(), "invalid software directory")
    products = expected_products(source)
    legacy._check_inventory(directory, products.keys(), CONTROLS)
    raw = {name: read_bounded(directory / name, codec.MAX_BYTES) for name in CONTROLS}
    D.checked(sha256(raw[MANIFEST]).hexdigest() == manifest_sha256, "repository manifest pin differs")
    manifest = codec.loads(raw[MANIFEST])
    D.checked(type(manifest) is dict and set(manifest) == identity.keys() | {
        "schema", "financial_activation", "qualification_sha256", "files"}
        and manifest["schema"] == SCHEMA and manifest["financial_activation"] is False
        and all(manifest[key] == value for key, value in identity.items()),
        "invalid repository-only software identity or scope")
    D.checked(manifest["qualification_sha256"] == sha256(raw[RUNS]).hexdigest(),
              "canonical qualification digest differs")
    _qualification(raw[RUNS])
    files = manifest["files"]
    D.checked(type(files) is dict and files.keys() == products.keys()
              and all(type(files[name]) is dict and files[name].get("product") == product
                      for name, product in products.items()), "wrong repository product inventory")
    legacy._verify_assets(directory, files, CONTROLS)
    digests = {name: row["sha256"] for name, row in files.items()}
    digests.update({name: sha256(raw[name]).hexdigest() for name in (MANIFEST, RUNS)})
    expected = "".join(f"{digests[name]}  {name}\n" for name in sorted(digests)).encode("ascii")
    D.checked(raw[SUMS] == expected, "repository checksum manifest differs")
    D.gh("attestation", "verify", str(directory / SUMS), "--bundle", str(directory / PROOF),
         "--repo", D.REPO, "--signer-workflow", WORKFLOW, "--source-digest", source,
         "--source-ref", "refs/heads/release/" + legacy.TAG, timeout=120)
    legacy._check_controls_unchanged(directory, raw)
    legacy._verify_assets(directory, files, CONTROLS)
    return {**identity, "schema": RECEIPT, "manifest_sha256": manifest_sha256,
            "asset_count": len(files) + len(CONTROLS), "scope": "software-distribution-only",
            "attestation_verified": True, "immutable_release_verified": False,
            "financial_admission": False, "financial_activation": False}


def _release_identity(entry):
    return {key: entry[key] for key in ("id", "tag_name", "target_commitish", "name",
                                        "draft", "prerelease", "immutable", "published_at")}


def _inventory_identity(inventory):
    return {name: {key: row[key] for key in ("id", "size", "digest", "state")}
            for name, row in inventory.items()}


def fetch_published(source, tree, manifest_sha256, release_id, destination):
    """Download and check a public immutable release; perform no writes to GitHub."""
    legacy._identity(source, tree)
    D.positive_id(release_id)
    destination = Path(destination)
    D.checked(not destination.exists() and not destination.is_symlink(), "choose a fresh output directory")
    entry = legacy._official_release(source, legacy._public_api)
    D.checked(entry is not None and entry["id"] == release_id, "expected immutable release is unavailable")
    timestamp = datetime.fromisoformat(entry["published_at"].replace("Z", "+00:00"))
    D.checked(timestamp.tzinfo is not None, "missing authenticated publication timezone")
    inventory = legacy._public_inventory(release_id)
    D.checked(inventory.keys() == expected_products(source).keys() | CONTROLS,
              "public repository distribution inventory differs")
    with TemporaryDirectory(dir=destination.parent) as tmp:
        directory = Path(tmp) / "delivery"
        directory.mkdir(mode=0o700)
        for name, asset in sorted(inventory.items()):
            legacy._download_public_asset(directory / name, asset)
        receipt = verify_directory(directory, source, tree, manifest_sha256)
        D.checked(all((directory / name).stat().st_size == row["size"]
                      and D.digest_value(directory / name) == row["digest"] for name, row in inventory.items()),
                  "public byte inventory changed")
        latest = legacy._official_release(source, legacy._public_api)
        D.checked(latest is not None and _release_identity(latest) == _release_identity(entry)
                  and _inventory_identity(legacy._public_inventory(release_id)) == _inventory_identity(inventory),
                  "public release changed during readback")
        directory.rename(destination)
    return {**receipt, "id": release_id, "published_at": entry["published_at"],
            "immutable_release_verified": True}
