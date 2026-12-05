"""Verify a named, immutable valueless release against a separately trusted operator record."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

REPO = "MontrealAI/CRYPTOGENESIS"
WHEEL = "cryptogenesis_omega-0.1.0-py3-none-any.whl"
DEPLOYMENT = "operator-deployment.zip"
WORLDWIDE = "worldwide-operator-kit.zip"
SUMS = "SHA256SUMS"
BUNDLE = "SHA256SUMS.sigstore.json"
OPERATOR_ASSETS = (
    WHEEL,
    DEPLOYMENT,
    "operator-documentation.zip",
    "provenance.json",
    "cross-host-4.zip",
    "cross-host-7.zip",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def curl(url, output=None):
    command = [
        "curl",
        "--fail",
        "--silent",
        "--show-error",
        "--location",
        "--retry",
        "2",
        "--max-time",
        "180",
    ]
    if output is not None:
        command.extend(["--output", str(output)])
    result = subprocess.run([*command, url], capture_output=output is None, check=True)
    return result.stdout


def verify(tag, approval, directory):
    candidate = re.fullmatch(r"sovereign-testnet-v0\.1\.0-rc\.([5-9]|[1-9][0-9]+)", tag)
    require(candidate, "unsupported operator release tag")
    require(approval.get("tag") == tag, "requested tag differs from the independently approved tag")
    source = approval.get("source_sha", "")
    manifest = approval.get("manifest_sha256", "")
    require(
        re.fullmatch("[0-9a-f]{40}", source) and re.fullmatch("[0-9a-f]{64}", manifest),
        "a full source SHA and a full manifest SHA-256 are required",
    )
    api = f"https://api.github.com/repos/{REPO}"
    release = json.loads(curl(f"{api}/releases/tags/{tag}"))
    require(
        release.get("tag_name") == tag
        and release.get("immutable") is True
        and release.get("draft") is False
        and release.get("prerelease") is True
        and release.get("published_at")
        and release.get("target_commitish") == source,
        "release is unpublished, mutable, or targets another source",
    )
    require(
        json.loads(curl(f"{api}/commits/{tag}")).get("sha") == source, "tag resolved to another source"
    )
    registry = {row["name"]: row for row in release["assets"]}
    names = OPERATOR_ASSETS if candidate[1] in {"5", "6"} else (*OPERATOR_ASSETS, WORLDWIDE)
    require(
        len(registry) == len(release["assets"]) and {*names, SUMS, BUNDLE} <= registry.keys(),
        "duplicate registry entries or missing required operator assets",
    )
    require(
        registry[SUMS]["digest"] == "sha256:" + manifest,
        "published manifest digest differs from the independently approved pin",
    )
    directory.mkdir(parents=True, exist_ok=False)
    assets = directory / "assets"
    assets.mkdir()

    def download(name):
        row = registry[name]
        url = f"https://github.com/{REPO}/releases/download/{tag}/{name}"
        require(
            row["state"] == "uploaded" and row["browser_download_url"] == url, "unexpected registry asset"
        )
        path = assets / name
        curl(url, path)
        require(
            path.stat().st_size == row["size"] and "sha256:" + sha256(path) == row["digest"],
            f"asset differs from immutable registry: {name}",
        )
        return path

    sums = download(SUMS)
    proof = download(BUNDLE)
    result = subprocess.run(
        [
            "gh",
            "attestation",
            "verify",
            str(sums),
            "--bundle",
            str(proof),
            "--repo",
            REPO,
            "--signer-workflow",
            f"{REPO}/.github/workflows/testnet-prerelease.yml",
            "--source-ref",
            f"refs/heads/release/{tag}",
            "--source-digest",
            source,
            "--deny-self-hosted-runners",
            "--format",
            "json",
        ],
        check=True,
        capture_output=True,
    )
    require(json.loads(result.stdout), "publisher attestation returned no result")
    (directory / "manifest-attestation.json").write_bytes(result.stdout)
    signed = {}
    for line in sums.read_text("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.-]+)", line)
        require(match and match[2] not in signed, "invalid or duplicated signed inventory entry")
        signed[match[2]] = match[1]
    require(
        set(signed) == set(registry) - {SUMS, BUNDLE}, "signed and immutable asset inventories differ"
    )
    require(
        all("sha256:" + digest == registry[name]["digest"] for name, digest in signed.items()),
        "signed inventory and registry digest differ",
    )
    for name in names:
        download(name)
    provenance = json.loads((assets / "provenance.json").read_bytes())
    require(
        provenance.get("schema") == "sovereign.valueless-source-prerelease.v1"
        and provenance.get("repository") == REPO
        and provenance.get("tag") == tag
        and provenance.get("source") == source
        and provenance.get("financial_activation") is False,
        "publisher provenance names a different source or financial authority",
    )
    receipt = {
        "tag": tag,
        "source_sha": source,
        "manifest_sha256": manifest,
        "immutable_release_id": release["id"],
        "published_at": release["published_at"],
        "operator_assets": {name: signed[name] for name in names},
        "status": "downloads-verified-before-installation",
    }
    (directory / "operator-release.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument(
        "--pins",
        type=Path,
        required=True,
        help="separately authenticated JSON with tag, source_sha and manifest_sha256",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="fresh output directory; preserves diagnostic files on failure",
    )
    opts = parser.parse_args()
    print(
        json.dumps(
            verify(opts.tag, json.loads(opts.pins.read_bytes()), opts.output), indent=2, sort_keys=True
        )
    )
