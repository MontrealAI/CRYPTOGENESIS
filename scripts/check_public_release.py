"""Authenticate the live software catalog while preserving the frozen Pages edition."""

import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

import public_gateway as gateway

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cryptogenesis import codec
from qualification import repository_distribution
from qualification.repository_release_identity import RepositoryReleaseIdentity


RELEASE_LIST = "/releases?per_page=30"
LATEST_RELEASE = "/releases/latest"
SUCCESSOR_PIN = "SOVEREIGN_PUBLIC_SUCCESSOR_PIN"
STABLE_TAG = re.compile(r"sovereign-v[0-9]+\.[0-9]+\.[0-9]+")


def stable_releases(catalog):
    releases = {}
    for row in catalog:
        tag = row["tag_name"]
        if row["draft"] or row["prerelease"] or not STABLE_TAG.fullmatch(tag):
            continue
        gateway.require(tag not in releases, "public catalog contains duplicate stable tags")
        releases[tag] = tuple(row[field] for field in ("id", "target_commitish", "published_at", "immutable"))
    return releases


def require_latest(read_api, tag, expected):
    gateway.require(stable_releases([read_api(LATEST_RELEASE)]) == {tag: expected},
                    "the public latest release differs from the verified stable catalog")


def verify_successor(pin_input, tag, observed, read_api):
    gateway.require(pin_input, "the current public successor requires an independent software pin")
    pin = codec.loads(pin_input, max_bytes=4096)
    gateway.require(type(pin) is dict and set(pin) == {"tag", "source", "tree", "manifest_sha256", "release_id"},
                    "the independent successor pin needs an exact tag, source, tree, manifest and release ID")
    identity = RepositoryReleaseIdentity(pin["tag"])
    source, tree = pin["source"], pin["tree"]
    identity.document(source, tree)
    release_id, manifest = pin["release_id"], pin["manifest_sha256"]
    gateway.require(not identity.legacy and identity.tag == tag
                    and type(release_id) is int and release_id > 0
                    and type(manifest) is str and re.fullmatch(r"[a-f0-9]{64}", manifest)
                    and (release_id, source, True) == (observed[0], observed[1], observed[3]),
                    "the live immutable successor differs from the independent pin")
    commit = read_api("/git/commits/" + source)
    gateway.require((commit["sha"], commit["tree"]["sha"]) == (source, tree),
                    "the live successor commit or tree differs from the independent pin")
    with TemporaryDirectory() as directory:
        receipt = repository_distribution.fetch_published(
            source, tree, manifest, release_id, Path(directory) / "release", identity=identity,
        )
    expected = {**identity.document(source, tree), "id": release_id, "manifest_sha256": manifest,
                "published_at": observed[2], "attestation_verified": True, "immutable_release_verified": True,
                "scope": "software-distribution-only", "financial_admission": False, "financial_activation": False}
    gateway.require(all(receipt.get(key) == value for key, value in expected.items()),
                    "the signed successor readback differs from the independently pinned live release")
    return receipt


def check_live(state, test_release, pin_input):
    read_api = gateway.api_json
    catalog = read_api(RELEASE_LIST)
    stable = stable_releases(catalog)
    frozen_tag = state["founding_software"]["tag"]
    gateway.require(frozen_tag in stable, "the frozen founding release is absent from the public catalog")
    successor_tags = stable.keys() - {frozen_tag}
    gateway.require(len(successor_tags) <= 1, "the public catalog has multiple stable successors")
    if not successor_tags:
        require_latest(read_api, frozen_tag, stable[frozen_tag])
        gateway.check_live(state, test_release)
        return None

    tag = successor_tags.pop()
    gateway.require(stable[tag][2] > stable[frozen_tag][2], "the pinned successor must be the latest stable release")
    require_latest(read_api, tag, stable[tag])
    receipt = verify_successor(pin_input, tag, stable[tag], read_api)

    # Check the frozen edition against its own catalog scope after authenticating the one additional release.
    catalog = read_api(RELEASE_LIST)
    gateway.require(stable_releases(catalog) == stable, "the stable public catalog changed during verification")
    legacy_catalog = [row for row in catalog if row["tag_name"] != tag or row["draft"] or row["prerelease"]]

    def frozen_catalog_api(path):
        return legacy_catalog if path == RELEASE_LIST else read_api(path)

    gateway.api_json = frozen_catalog_api
    try:
        gateway.check_live(state, test_release)
    finally:
        gateway.api_json = read_api
    gateway.require(stable_releases(read_api(RELEASE_LIST)) == stable,
                    "the stable public catalog changed during verification")
    require_latest(read_api, tag, stable[tag])
    return receipt


def main():
    state, test_release, _ = gateway.load(ROOT, lambda root, path: (root / path).read_bytes())
    receipt = check_live(state, test_release, os.getenv(SUCCESSOR_PIN))
    if receipt is not None:
        print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
