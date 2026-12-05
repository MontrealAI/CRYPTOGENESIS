"""Inventory pinned OpenZeppelin package bytes, Solidity sources and upstream tests."""

from argparse import ArgumentParser
from base64 import b64encode
from collections import Counter
from hashlib import file_digest, sha256
import json
from pathlib import Path, PurePosixPath
import re
from subprocess import check_output
from tarfile import open as open_tar


SCHEMA = "sovereign.openzeppelin-coverage.v1"
PACKAGES = {"contracts", "contracts-upgradeable"}
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
GIT_ID = re.compile(r"[0-9a-f]{40}")
SOLIDITY_PRAGMA = re.compile(rb"(?m)^\s*pragma\s+solidity\s+([^;]+);")
SPDX = re.compile(rb"(?m)^\s*// SPDX-License-Identifier:\s*([^\r\n]+)")


def verify_archive(path, expected):
    with path.open("rb") as source:
        fingerprint = file_digest(source, "sha512").digest()
    actual = "sha512-" + b64encode(fingerprint).decode("ascii")
    if actual != expected:
        raise ValueError("package archive differs from its pinned npm integrity")


def git(checkout, *arguments):
    return check_output(["git", "-C", str(checkout), *arguments])


def upstream_roster(checkout, revision):
    if git(checkout, "rev-parse", "HEAD").decode().strip() != revision:
        raise ValueError("Git checkout differs from the exact upstream pin")
    files = {}
    for entry in git(checkout, "ls-tree", "-r", "-z", revision, "--", "contracts", "test", "tests").split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        mode, _type, blob = metadata.decode().split()
        if mode in {"100644", "100755"}:
            files[name.decode()] = blob
    return files


def package_inventory(path):
    sources, artifacts, seen = {}, {}, set()
    metadata = None
    with open_tar(path, "r:gz") as archive:
        for member in archive:
            relative = PurePosixPath(member.name)
            if (not relative.parts or relative.parts[0] != "package"
                    or ".." in relative.parts or relative.is_absolute()):
                raise ValueError("unsafe path in the upstream package archive")
            name = relative.relative_to("package").as_posix()
            if member.isdir():
                continue
            if not member.isfile() or name in seen:
                raise ValueError("package archive contains a duplicate or non-regular member")
            seen.add(name)
            if name == "package.json" or name.endswith(".sol") or name.startswith("build/contracts/") and name.endswith(".json"):
                if not 0 < member.size <= 16 * 1024 * 1024:
                    raise ValueError("package member exceeds the inventory memory bound")
                with archive.extractfile(member) as item:
                    content = item.read()
                if name == "package.json":
                    metadata = json.loads(content)
                elif name.endswith(".sol"):
                    sources[name] = content
                else:
                    artifact = json.loads(content)
                    if "abi" in artifact:
                        entries = artifact["abi"]
                        artifacts[name] = {
                            "contract": artifact["contractName"], "source": artifact["sourceName"],
                            "abi_entries": dict(sorted(Counter(entry["type"] for entry in entries).items())),
                            "abi_sha256": sha256(json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                            "execution": "NOT RUN",
                        }
    if metadata is None or not sources:
        raise ValueError("package archive lacks its metadata or Solidity sources")
    return metadata, sources, artifacts


def inventory(root, pin):
    family, version, revision = (pin[key] for key in ("family", "version", "commit"))
    if family not in PACKAGES or VERSION.fullmatch(version) is None or GIT_ID.fullmatch(revision) is None:
        raise ValueError("invalid versioned upstream pin")
    label = f"{family}-{version}"
    checkout, package = root / label, root / (label + ".tgz")
    verify_archive(package, pin["npm_integrity"])
    paths = upstream_roster(checkout, revision)
    metadata, shipped, artifacts = package_inventory(package)
    if (metadata["name"], metadata["version"]) != (f"@openzeppelin/{family}", version):
        raise ValueError("package name or version differs from the enrolled pin")
    records = {}
    mapped = set()
    for name, content in sorted(shipped.items()):
        upstream = name if name.startswith("contracts/") else "contracts/" + name
        blob = paths.get(upstream)
        if blob is None:
            relation = "EXTENDED"
        else:
            mapped.add(upstream)
            relation = "EXACT" if git(checkout, "cat-file", "blob", blob) == content else "FAILED"
        pragma, license_text = SOLIDITY_PRAGMA.search(content), SPDX.search(content)
        records[name] = {"source_relation": relation, "upstream_path": upstream, "upstream_blob": blob,
                         "sha256": sha256(content).hexdigest(), "pragma": pragma[1].decode() if pragma else None,
                         "license": license_text[1].decode() if license_text else None, "execution": "NOT RUN"}
    tagged = {name: blob for name, blob in paths.items() if name.startswith("contracts/") and name.endswith(".sol")}
    unshipped = {name: blob for name, blob in tagged.items() if name not in mapped}
    tests = {name: blob for name, blob in paths.items() if name.startswith(("test/", "tests/"))}
    return {
        "pin": pin, "git_tree": git(checkout, "rev-parse", "HEAD^{tree}").decode().strip(),
        "package_license": metadata.get("license"), "package_dependencies": metadata.get("dependencies", {}),
        "denominators": {"shipped_solidity": len(records), "tagged_solidity": len(tagged),
                         "published_abi_artifacts": len(artifacts), "tagged_test_tree_files": len(tests),
                         "run_by_inventory": 0},
        "source_relations": dict(sorted(Counter(row["source_relation"] for row in records.values()).items())),
        "shipped_solidity": records, "unshipped_tagged_solidity": unshipped,
        "published_abi_artifacts": artifacts, "tagged_test_tree": tests,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--upstream-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    pins = json.loads(args.pins.read_bytes())
    results = [inventory(args.upstream_root, pin) for pin in pins["packages"]]
    tooling = []
    for pin in pins["tooling"]:
        family = pin["name"].removeprefix("@openzeppelin/")
        if family not in {"hardhat-upgrades", "upgrades-core"} or VERSION.fullmatch(pin["version"]) is None:
            raise ValueError("invalid upstream tooling pin")
        path = args.upstream_root / f"tool-{family}-{pin['version']}.tgz"
        verify_archive(path, pin["npm_integrity"])
        tooling.append({**pin, "package_integrity": "PASS"})
    exact = all(set(row["source_relations"]) == {"EXACT"} for row in results)
    output = {"schema": SCHEMA, "source_identity": "PASS" if exact else "FAIL", "execution": "NOT RUN",
              "upstream_pins_sha256": sha256(args.pins.read_bytes()).hexdigest(),
              "packages": results, "tooling": tooling}
    with args.output.open("x") as file:
        file.write(json.dumps(output, sort_keys=True, indent=2) + "\n")
    return 0 if exact else 1


if __name__ == "__main__":
    raise SystemExit(main())
