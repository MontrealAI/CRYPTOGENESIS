"""Group a complete public_segments stream into deterministic, lossless transport objects.

The caller supplies measured per-object payload and the remaining object count.
The authenticated group index travels separately with the job receipt. Retain
every group and always run the original independent verifier after restoration.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
from zipfile import ZipFile, ZipInfo, ZIP_STORED

if __package__:
    from . import public_segments as stream
else:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import public_segments as stream

require = stream.require
digest = stream.ladder_index.digest


def _geometry(folder, payload, slots):
    require(type(payload) is int and payload > 0 and type(slots) is int and slots > 0,
            "need an actual payload and available artifact count")
    # Conservative ZIP64 metadata allowance. Verify the true file size too.
    batches = []
    for p in sorted(folder.iterdir()):
        cost = p.stat().st_size + 2*len(p.name.encode()) + 192
        require(cost+128 <= payload, "part plus ZIP metadata exceeds route, resegment losslessly")
        if not batches or used+cost > payload:
            batches.append([])
            used = 128
        batches[-1].append(p)
        used += cost
    require(len(batches) <= slots, f"need {len(batches)} artifact slots, only {slots} available")
    return batches


def group(folder, destination, index, root, payload, slots):
    manifest = stream.check_parts(folder, index, root)
    batches = _geometry(folder, payload, slots)
    groups = []
    with stream.fresh(folder, destination) as output:
        for i, batch in enumerate(batches):
            name = f"test-group-{i:06d}.zip"
            path = output / name
            with path.open("xb") as raw:
                with ZipFile(raw, mode="w", allowZip64=True) as archive:
                    for member in batch:
                        info = ZipInfo(member.name, date_time=(1980,1,1,0,0,0))
                        info.compress_type = ZIP_STORED
                        info.file_size = member.stat().st_size
                        with member.open("rb") as src, archive.open(info,"w") as dst:
                            shutil.copyfileobj(src, dst, length=stream.CHUNK)
                raw.flush()
                os.fsync(raw.fileno())
            size = path.stat().st_size
            require(size <= payload, "actual ZIP cannot fit route")
            with ZipFile(path) as z:
                require(z.testzip() is None, "group CRC failed")
            groups.append(dict(name=name, bytes=size, sha256=digest(path), parts=len(batch)))
    return dict(schema="docket-184-public-groups-v1", inventory=index, manifest=root,
                data_parts=manifest["parts"], catalog_pages=manifest["catalog_pages"],
                payload_bytes=payload, slots=slots, groups=groups)


def group_pin(plan):
    return sha256(stream.encoded(plan)).hexdigest()


def unpack(folder, destination, plan, expected):
    require(group_pin(plan) == expected and plan["schema"] == "docket-184-public-groups-v1",
            "wrong authenticated group index")
    groups = plan["groups"]
    require(0 < len(groups) <= plan["slots"], "incorrect artifact count")
    actual = list(folder.iterdir())
    require(len(actual) == len(groups) and all(p.is_file() and not p.is_symlink() for p in actual),
            "unexpected artifact set")
    # Download clients may add an extension. Bind raw content, not paths from the provider.
    by_hash = {digest(p): p for p in actual}
    with stream.fresh(folder, destination) as out:
        for i, row in enumerate(groups):
            require(row["name"] == f"test-group-{i:06d}.zip" and row["sha256"] in by_hash,
                    "missing or changed group")
            path = by_hash.pop(row["sha256"])
            require(path.stat().st_size == row["bytes"] <= plan["payload_bytes"], "changed group size")
            with ZipFile(path) as z:
                require(len(z.infolist()) == row["parts"], "changed group entries")
                for entry in z.infolist():
                    name = entry.filename
                    require(name == Path(name).name and name not in ("", ".", "..") and "\\" not in name
                            and entry.compress_type == ZIP_STORED and not entry.is_dir(),
                            "unexpected transport member")
                    with z.open(entry) as src, stream.output(out / name) as dst:
                        shutil.copyfileobj(src, dst, length=stream.CHUNK)
        require(not by_hash, "unexpected group")
        stream.check_parts(out, plan["inventory"], plan["manifest"])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    pack = sub.add_parser("pack")
    read = sub.add_parser("unpack")
    for command in (pack, read):
        command.add_argument("source", type=Path)
        command.add_argument("destination", type=Path)
    pack.add_argument("--inventory", required=True)
    pack.add_argument("--manifest", required=True)
    pack.add_argument("--payload-bytes", type=int, required=True)
    pack.add_argument("--slots", type=int, required=True)
    read.add_argument("--plan", type=Path, required=True)
    read.add_argument("--pin", required=True)
    args = parser.parse_args()
    if args.action == "pack":
        data = group(args.source, args.destination, args.inventory, args.manifest, args.payload_bytes, args.slots)
        sys.stdout.buffer.write(stream.encoded(data))
    else:
        unpack(args.source, args.destination, json.loads(args.plan.read_bytes()), args.pin)
