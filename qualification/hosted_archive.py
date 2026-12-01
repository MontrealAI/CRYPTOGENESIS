"""Create or verify an offline copy of a pinned public Actions artifact inventory."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import zipfile

DEFAULT = Path(__file__).resolve().parents[1] / "evidence" / "emergence-hosted-inventory.json"
REPOSITORY = "MontrealAI/CRYPTOGENESIS"
CHUNK = 1 << 20


def inventory(path):
    raw = path.read_bytes()
    spec = json.loads(raw)
    if spec["schema"] != "cryptogenesis.hosted-archive.v1" or spec["repository"] != REPOSITORY:
        raise ValueError("unexpected archive manifest")
    records = {}
    for run in spec["runs"]:
        for row in run["artifacts"]:
            ident = row["id"]
            if type(ident) is not int or ident <= 0 or ident in records:
                raise ValueError("invalid or duplicate artifact identity")
            records[ident] = row
    if not records:
        raise ValueError("empty inventory")
    return raw, records


def copy_checked(stream, destination, row):
    digest = hashlib.sha256()
    count = 0
    while chunk := stream.read(CHUNK):
        count += len(chunk)
        if count > row["bytes"]:
            raise ValueError(f"oversize artifact {row['id']}")
        digest.update(chunk)
        if destination is not None:
            destination.write(chunk)
    if count != row["bytes"] or digest.hexdigest() != row["sha256"]:
        raise ValueError(f"artifact length or digest mismatch for {row['id']}")


def entry(name):
    info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    return info


def package(spec, objects, output):
    """Preserve any prior verified output if any input or write fails."""
    raw, records = inventory(spec)
    with TemporaryDirectory(dir=output.parent) as stage:
        candidate = Path(stage) / "archive.zip"
        with zipfile.ZipFile(candidate, "w") as archive:
            archive.writestr(entry("inventory.json"), raw)
            for ident, row in sorted(records.items()):
                name = f"{ident}.zip"
                with (objects / name).open("rb") as source, archive.open(entry("objects/" + name), "w") as handle:
                    copy_checked(source, handle, row)
        receipt = verify(spec, candidate)
        candidate.replace(output)
    return receipt


def verify(spec, path):
    raw, records = inventory(spec)
    expected = {"inventory.json"} | {f"objects/{ident}.zip" for ident in records}
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(expected) or set(names) != expected:
            raise ValueError("unexpected, duplicate or missing archive member")
        meta = archive.getinfo("inventory.json")
        if meta.file_size != len(raw) or archive.read(meta) != raw:
            raise ValueError("archive inventory differs from external manifest")
        for ident, row in records.items():
            member = archive.getinfo(f"objects/{ident}.zip")
            if member.file_size != row["bytes"]:
                raise ValueError(f"invalid size for {ident}")
            with archive.open(member) as stream:
                copy_checked(stream, None, row)
    with path.open("rb") as stream:
        archive_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"artifacts": len(records), "artifact_bytes": sum(row["bytes"] for row in records.values()),
            "archive_sha256": archive_hash, "inventory_sha256": hashlib.sha256(raw).hexdigest()}


def download(spec, target):
    """Resume by rechecking existing original ZIPs. No extraction or artifact execution."""
    _, records = inventory(spec)
    target.mkdir(parents=True, exist_ok=True)
    for ident, row in records.items():
        path = target / f"{ident}.zip"
        if path.exists():
            with path.open("rb") as stream:
                copy_checked(stream, None, row)
            continue
        with TemporaryDirectory(dir=target) as stage:
            tmp = Path(stage) / "download"
            with tmp.open("wb") as stream:
                subprocess.run(["gh", "api", f"repos/{REPOSITORY}/actions/artifacts/{ident}/zip"],
                               stdout=stream, check=True)
            with tmp.open("rb") as stream:
                copy_checked(stream, None, row)
            tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default=DEFAULT, type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch", help="copy original ZIPs while GitHub retains them")
    fetch.add_argument("objects", type=Path)
    pack = sub.add_parser("pack", help="assemble a reproducible archive from original ZIPs")
    pack.add_argument("objects", type=Path)
    pack.add_argument("output", type=Path)
    check = sub.add_parser("verify", help="verify without extracting or executing files")
    check.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "fetch":
            download(args.manifest, args.objects)
        elif args.command == "pack":
            print(json.dumps(package(args.manifest, args.objects, args.output), sort_keys=True))
        else:
            print(json.dumps(verify(args.manifest, args.archive), sort_keys=True))
    except (KeyError, OSError, ValueError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"archive rejected: {exc}\n")


if __name__ == "__main__":
    main()
