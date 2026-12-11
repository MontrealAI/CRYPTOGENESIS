"""Verify and exercise public repository-distributed software on a clean consumer."""

from argparse import ArgumentParser
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
from tempfile import TemporaryDirectory

from cryptogenesis import codec
from cryptogenesis.research_storage import read_bounded
from qualification import production_release as legacy, repository_distribution as distribution
from qualification.published_rc_wallet import desktop_journey, install, install_chromium
from qualification.published_rc_download import authenticated_inventory, digest
from qualification.repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity


D = distribution.D
MANIFEST = distribution.MANIFEST
RUNS = distribution.RUNS
SUMS = distribution.SUMS
PROOF = distribution.PROOF
CONTROLS = distribution.CONTROLS
SCHEMA = distribution.SCHEMA
WORKFLOW = distribution.WORKFLOW


TARGETS = {
    ("Linux", "x86_64"): "linux-amd64",
    ("Darwin", "arm64"): "macos-arm64",
    ("Darwin", "x86_64"): "macos-x64",
    ("Windows", "amd64"): "windows-x64",
}


def _write(path, value):
    content = codec.canonical(value) + b"\n"
    with path.open("xb") as output:
        output.write(content)
    return sha256(content).hexdigest()


def _read_control(path):
    if hasattr(os, "O_NONBLOCK"):
        return read_bounded(path, codec.MAX_BYTES)
    D.checked(not path.is_symlink() and path.is_file(), "consumer control must be a regular file")
    with path.open("rb") as stream:
        raw = stream.read(codec.MAX_BYTES + 1)
    D.checked(0 < len(raw) <= codec.MAX_BYTES, "invalid consumer control size")
    return raw


def _inventory(assets, source, *, identity):
    products = distribution.expected_products(source, identity=identity)
    legacy._check_inventory(assets, products.keys(), distribution.CONTROLS)
    return {path.name: {"bytes": path.stat().st_size, "sha256": distribution.D.checksum(path)}
            for path in assets.iterdir()}


def expected_identity(source, tree, pin, release_id, *, identity=LEGACY_IDENTITY):
    D.checked(all(isinstance(x, str) and re.fullmatch(r"[0-9a-f]{40}", x) for x in (source, tree))
              and isinstance(pin, str) and re.fullmatch(r"[0-9a-f]{64}", pin), "invalid independently retained pins")
    D.positive_id(release_id)
    return identity.document(source, tree)


def verify_portable(directory, source, tree, pin, release_id, rows, *, products, identity=LEGACY_IDENTITY):
    """Cross-platform check of fresh files against the same signed manifest as the Linux verifier."""
    expected = expected_identity(source, tree, pin, release_id, identity=identity)
    manifest_identity = identity.manifest_identity(source, tree)
    D.checked(directory.is_dir() and not directory.is_symlink(), "fresh consumer directory required")
    names = set(products) | CONTROLS
    D.checked(set(rows) == names and {p.name for p in directory.iterdir()} == names,
              "public consumer inventory differs")
    for name in sorted(names):
        path = directory / name
        D.checked(path.is_file() and not path.is_symlink() and path.stat().st_size == rows[name]["size"]
                  and "sha256:" + digest(path) == rows[name]["digest"], "public consumer asset differs: " + name)
    raw = {name: _read_control(directory / name) for name in CONTROLS}
    D.checked(sha256(raw[MANIFEST]).hexdigest() == pin, "independent manifest pin differs")
    manifest = legacy.codec.loads(raw[MANIFEST])
    D.checked(type(manifest) is dict and set(manifest) == manifest_identity.keys() | {
        "schema", "financial_activation", "qualification_sha256", "files"}
        and manifest["schema"] == SCHEMA and manifest["financial_activation"] is False
        and all(manifest[k] == v for k, v in manifest_identity.items()), "wrong software-only manifest identity")
    files = manifest["files"]
    D.checked(type(files) is dict and set(files) == set(products) and all(
        type(files[n]) is dict and set(files[n]) == {"product", "bytes", "sha256"}
        and files[n]["product"] == products[n] and files[n]["bytes"] == rows[n]["size"]
        and "sha256:" + files[n]["sha256"] == rows[n]["digest"] for n in products), "wrong consumer manifest products")
    D.checked(manifest["qualification_sha256"] == sha256(raw[RUNS]).hexdigest(), "qualification digest differs")
    runs = legacy.codec.loads(raw[RUNS])
    D.checked(type(runs) is dict and runs.keys() == D.JOBS.keys(), "incomplete canonical job roster")
    legacy._check_qualification_records(runs, successor=not identity.legacy)
    D.checked(len({row["id"] for row in runs.values()}) == len(runs), "duplicate canonical run")
    jobs = [job["id"] for row in runs.values() for job in row["jobs"]]
    D.checked(len(set(jobs)) == len(jobs), "duplicate canonical job")
    authenticated_inventory(raw[SUMS].decode("ascii"), rows)
    expected_sums = "".join(f"{rows[n]['digest'][7:]}  {n}\n" for n in sorted(names - {SUMS, PROOF})).encode("ascii")
    D.checked(raw[SUMS] == expected_sums, "checksum manifest differs")
    distribution.verify_attestation(directory, source, directory / PROOF, identity=identity)
    D.checked(all((directory / name).is_file() and not (directory / name).is_symlink()
                  and (directory / name).stat().st_size == rows[name]["size"]
                  and "sha256:" + digest(directory / name) == rows[name]["digest"] for name in names)
              and {p.name for p in directory.iterdir()} == names, "consumer bytes changed during attestation")
    if not identity.legacy:
        identity.verify_wheel(directory / identity.wheel)
    return {**expected, "id": release_id, "manifest_sha256": pin, "assets": {n: rows[n]["digest"] for n in sorted(names)},
            "attestation_verified": True, "financial_activation": False, "financial_admission": False}


def _fetch_windows(source, tree, pin, identifier, assets, *, identity=LEGACY_IDENTITY):
    """Authenticate the immutable distribution with portable fresh-file reads."""
    entry = legacy._official_release(source, legacy._public_api, identity=identity)
    D.checked(entry is not None and entry["id"] == identifier and entry.get("published_at"), "stable release not public")
    published = datetime.fromisoformat(entry["published_at"].replace("Z", "+00:00"))
    D.checked(published.tzinfo is not None, "missing authenticated publication timezone")
    rows = legacy._public_inventory(identifier)
    products = distribution.expected_products(source, identity=identity)
    D.checked(set(rows) == set(products) | CONTROLS, "wrong stable release inventory")
    with TemporaryDirectory(dir=assets.parent) as temporary:
        incoming = Path(temporary) / "assets"
        incoming.mkdir()
        for name, row in sorted(rows.items()):
            legacy._download_public_asset(incoming / name, row, identity=identity)
        receipt = verify_portable(incoming, source, tree, pin, identifier, rows, products=products, identity=identity)
        latest = legacy._official_release(source, legacy._public_api, identity=identity)
        D.checked(latest is not None and distribution._release_identity(latest) == distribution._release_identity(entry)
                  and distribution._inventory_identity(legacy._public_inventory(identifier))
                  == distribution._inventory_identity(rows), "stable release changed during consumer verification")
        incoming.rename(assets)
    return {**receipt, "schema": distribution.RECEIPT, "scope": "software-distribution-only",
            "asset_count": len(rows), "immutable_release_verified": True, "published_at": entry["published_at"]}


def fetch(work, source, tree, manifest_sha256, release_id, target, *, identity=LEGACY_IDENTITY):
    """Retain the verified release and a digest-bound receipt for the install step."""
    system, machine = platform.system(), platform.machine()
    if TARGETS.get((system, machine.lower())) != target:
        raise ValueError("runner architecture differs from the selected consumer target")
    work.mkdir(parents=True)
    assets = work / "assets"
    expected = expected_identity(source, tree, manifest_sha256, release_id, identity=identity)
    download_release = _fetch_windows if system == "Windows" else distribution.fetch_published
    release = download_release(source, tree, manifest_sha256, release_id, assets, identity=identity)
    D.checked(all(release.get(key) == value for key, value in expected.items())
              and release.get("id") == release_id and release.get("manifest_sha256") == manifest_sha256,
              "download receipt differs from the independently selected software release")
    files = _inventory(assets, source, identity=identity)
    raw_manifest = _read_control(assets / MANIFEST)
    D.checked(sha256(raw_manifest).hexdigest() == manifest_sha256,
              "repository manifest changed after verification")
    approved = codec.loads(raw_manifest)["files"]
    D.checked(all(files[name] == {"bytes": row["bytes"], "sha256": row["sha256"]}
                  for name, row in approved.items()), "public payload changed after verification")
    return _write(work / "public-fetch.json", {
        "release": release,
        "platform": system, "architecture": machine, "target": target,
        "files": files,
    })


def _verified_inputs(work, readback_sha256, *, identity=LEGACY_IDENTITY):
    raw = _read_control(work / "public-fetch.json")
    if sha256(raw).hexdigest() != readback_sha256:
        raise ValueError("public download receipt differs from the verification step")
    record = codec.loads(raw)
    release = record["release"]
    if (release["schema"] != distribution.RECEIPT or release["tag"] != identity.tag
            or release["repository"] != distribution.D.REPO or release["scope"] != "software-distribution-only"
            or release["attestation_verified"] is not True or release["immutable_release_verified"] is not True
            or release["financial_admission"] is not False or release["financial_activation"] is not False):
        raise ValueError("the consumer needs the authenticated immutable software-only release")
    if (record["platform"], record["architecture"]) != (platform.system(), platform.machine()):
        raise ValueError("public download verification belongs to another platform")
    assets = work / "assets"
    files = _inventory(assets, release["source"], identity=identity)
    if (files != record["files"] or len(files) != release["asset_count"]
            or files[distribution.MANIFEST]["sha256"] != release["manifest_sha256"]):
        raise ValueError("public software bytes changed after verification")
    return record


def exercise(work, readback_sha256, chromium=None, *, browser_libcrypto=None, identity=LEGACY_IDENTITY):
    downloaded = _verified_inputs(work, readback_sha256, identity=identity)
    linux = downloaded["platform"] == "Linux"
    if linux and (browser_libcrypto is None or not browser_libcrypto.is_file()):
        raise ValueError("the Linux browser fixture requires its trusted in-memory OpenSSL library")
    release = downloaded["release"]
    source = release["source"]
    assets = work / "assets"
    fresh = work / "off-checkout"
    command, py, package, commands, launcher, launch_args = install(assets, fresh, source, wheel_name=identity.wheel)
    package_readback = {}
    if not identity.legacy:
        version = command(py, "-I", "-c", "from importlib.metadata import version; print(version('cryptogenesis-omega'))",
                          capture=True).decode("ascii").strip()
        D.checked(version == identity.package_version, "installed package differs from the selected release version")
        package_readback["package_version"] = version
    diagnostics = {}
    for label, cli in commands.items():
        doctor = json.loads(command(*cli, "doctor", capture=True))
        if doctor["ok"] is not True or not doctor["algorithms"] or not all(a["ok"] for a in doctor["algorithms"]):
            raise ValueError(f"native {label} diagnostics failed")
        diagnostics[label] = doctor
    _write(work / "installation.json", {
        "release": release, "platform": downloaded["platform"], "architecture": downloaded["architecture"],
        "target": downloaded["target"],
        **package_readback,
        "public_fetch_sha256": readback_sha256, "wallet_launcher": launcher.relative_to(fresh).as_posix(),
        "installed_module": package.resolve().relative_to(fresh.resolve()).as_posix(), "diagnostics": diagnostics,
    })

    browser = install_chromium(command, py, chromium)
    desktop = desktop_journey(command, py, launch_args + browser, fresh / "desktop")
    result = {"release": release, "scope": "valueless-consumer-operation", "platform": downloaded["platform"],
              "architecture": downloaded["architecture"], "target": downloaded["target"],
              "public_fetch_sha256": readback_sha256,
              "desktop": desktop}
    if linux:
        name = f"SOVEREIGN-WALLET-{source[:12]}-browser"
        html, relay = name + ".html", name + "-relay.html"
        output = fresh / "portable-browser.json"
        command(py, "-I", "-m", "qualification.browser_wallet_journey",
                "--wallet", assets / html, "--relay", assets / relay, "--source", source, *browser,
                "--output", output,
                fixture_env={"CRYPTOGENESIS_BUNDLED_LIBCRYPTO": str(browser_libcrypto.resolve())})
        portable = json.loads(output.read_bytes())
        if (portable["source"] != source or portable["bundled_network_profile"] is not False
                or portable["independent_browser_settlement"] is not True
                or portable["local_signer_http_requests"] != 0
                or [portable["wallet_sha256"], portable["relay_sha256"]]
                != [downloaded["files"][filename]["sha256"] for filename in (html, relay)]):
            raise ValueError("portable browser journey did not use the exact release bytes")
        result["portable_browser"] = portable
    _write(work / "valueless-operation.json", result)


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    download = commands.add_parser("fetch")
    download.add_argument("--work", type=Path, required=True)
    download.add_argument("--source", required=True)
    download.add_argument("--tree", required=True)
    download.add_argument("--manifest-sha256", required=True)
    download.add_argument("--release-id", type=int, required=True)
    download.add_argument("--target", choices=TARGETS.values(), required=True)
    download.add_argument("--release-tag", type=RepositoryReleaseIdentity, default=LEGACY_IDENTITY)
    consume = commands.add_parser("exercise")
    consume.add_argument("--work", type=Path, required=True)
    consume.add_argument("--readback-sha256", required=True)
    consume.add_argument("--release-tag", type=RepositoryReleaseIdentity, default=LEGACY_IDENTITY)
    consume.add_argument("--chromium", type=Path, help="use an already installed Chromium for a local rehearsal")
    consume.add_argument("--browser-libcrypto", type=Path, help="trusted Linux OpenSSL library for the browser TEST fixture")
    args = parser.parse_args()
    if args.operation == "fetch":
        print(fetch(args.work.resolve(), args.source, args.tree, args.manifest_sha256, args.release_id, args.target,
                    identity=args.release_tag))
    else:
        exercise(args.work.resolve(), args.readback_sha256, args.chromium, browser_libcrypto=args.browser_libcrypto,
                 identity=args.release_tag)


if __name__ == "__main__":
    main()
