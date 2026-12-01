"""Move public observer and offline mission state between authorized research workers."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import zipfile

from cryptogenesis import continuum, source_monitor
from cryptogenesis.public_observations import MAX_SOURCE_BYTES
from cryptogenesis.research_storage import HEX, read_bounded, sha256

COLLECTIONS = {
    "observer": {"source-observations", "advisories", "source-bodies"},
    "worker": {"cycles", "frontier-replays", "segments", "source-programs", "requalifications"},
}


def check_member(name, payload):
    parts = PurePosixPath(name).parts
    if name != "/".join(parts) or not parts or parts[0] not in COLLECTIONS:
        raise ValueError("invalid research journal path")
    if len(parts) == 2 and parts[1] == "cursor.json" and len(payload) <= 4096:
        return
    if len(parts) != 3 or parts[1] not in COLLECTIONS[parts[0]]:
        raise ValueError("unexpected research journal collection")
    digest, sep, extension = parts[2].partition(".")
    wanted = "bin" if parts[1] == "source-bodies" else "json"
    if not sep or extension != wanted or not HEX.fullmatch(digest) or sha256(payload) != digest:
        raise ValueError("research journal content differs from its identity")


def anchors(root):
    obs = source_monitor.load_cursor(root / "observer")
    worker = continuum._cursor(root / "worker")
    if obs is None:
        raise ValueError("public observer has no checkpoint")
    pending = obs["observation"]
    visited = set()
    while pending is not None:
        if pending in visited:
            raise ValueError("cycle in observer checkpoint ancestry")
        visited.add(pending)
        rec = source_monitor.checked_receipt(root / "observer", pending)
        for row in rec["sources"].values():
            if "payload_sha256" in row:
                body_hash = row["payload_sha256"]
                if not HEX.fullmatch(body_hash) or body_hash != row["sha256"]:
                    raise ValueError("different source body and observation digests")
                body_path = root / "observer" / "source-bodies" / (body_hash + ".bin")
                body = read_bounded(body_path, MAX_SOURCE_BYTES)
                if len(body) != row["bytes"] or sha256(body) != body_hash:
                    raise ValueError("missing or altered source body")
        pending = rec["prior_receipt"]
    if worker["observation"] is not None and worker["observation"] not in visited:
        raise ValueError("work cursor has a different observer ancestry")
    if worker["cycle"]:
        continuum.show_cycle(root / "worker", worker["cycle"])
    return {"observation": obs["observation"], "latest_cycle": worker["cycle"], "observations": len(visited)}


def archive_hash(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def pack(root, output):
    observer = source_monitor.private_state(root / "observer")
    worker = source_monitor.private_state(root / "worker")
    if any(output.resolve().is_relative_to(directory.resolve()) for directory in (observer, worker)):
        raise ValueError("write the snapshot outside both live state directories")
    with source_monitor.lock(observer), source_monitor.lock(worker), TemporaryDirectory(dir=output.parent) as stage:
        result = anchors(root)
        target = Path(stage) / "journal.zip"
        with zipfile.ZipFile(target, "w") as archive:
            for side in COLLECTIONS:
                for path in sorted((root / side).rglob("*")):
                    if path.is_symlink():
                        raise ValueError("unexpected symbolic link in research state")
                    if path.is_dir() or path == root / side / ".monitor.lock":
                        continue
                    name = path.relative_to(root).as_posix()
                    data = read_bounded(path, MAX_SOURCE_BYTES)
                    check_member(name, data)
                    info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                    archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
        result["archive_sha256"] = archive_hash(target)
        os.replace(target, output)
    return result


def restore(archive_path, dest, expected):
    if not HEX.fullmatch(expected) or archive_hash(archive_path) != expected:
        raise ValueError("journal differs from supplied external archive commitment")
    if dest.exists() or dest.is_symlink():
        raise ValueError("restore into a fresh path")
    with TemporaryDirectory(dir=dest.parent) as stage:
        root = Path(stage) / "state"
        root.mkdir(mode=0o700)
        for name in COLLECTIONS:
            (root / name).mkdir(mode=0o700, parents=True)
        with zipfile.ZipFile(archive_path) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or "observer/cursor.json" not in names:
                raise ValueError("missing observer cursor or duplicate journal entry")
            for row in archive.infolist():
                if row.file_size > MAX_SOURCE_BYTES:
                    raise ValueError("oversize individual research record")
                data = archive.read(row)
                check_member(row.filename, data)
                path = root / row.filename
                path.parent.mkdir(mode=0o700, exist_ok=True)
                with path.open("xb") as out:
                    os.fchmod(out.fileno(), 0o600)
                    out.write(data)
        result = anchors(root)
        os.rename(root, dest)
    return {**result, "archive_sha256": expected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("pack")
    p.add_argument("root", type=Path)
    p.add_argument("output", type=Path)
    r = sub.add_parser("restore")
    r.add_argument("archive", type=Path)
    r.add_argument("dest", type=Path)
    r.add_argument("--sha256", required=True)
    args = parser.parse_args()
    try:
        result = pack(args.root, args.output) if args.command == "pack" else restore(args.archive, args.dest, args.sha256)
    except (ValueError, OSError, KeyError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"research journal rejected: {exc}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
