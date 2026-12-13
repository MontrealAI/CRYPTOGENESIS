"""Lossless transport for an already sealed, public single-host TEST tree.

The inventory is the first file in the stream. Its own trusted pin is mandatory.
Each data part is verified against a paged catalog before use. These checks never
replace native replay. No unsigned or interrupted result gains qualification.
"""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

if __package__:
    from . import ladder_index
else:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ladder_index

SCHEMA = "docket-184-public-segments-v1"
INDEX = "inventory.json"
ROOT = "transport.json"
CHUNK = 1 << 20  # streaming buffer only
PIN = re.compile("[a-f0-9]{64}")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def entries(raw, digest):
    require(sha256(raw).hexdigest() == digest, "wrong external inventory pin")
    index = json.loads(raw)
    require(type(index) is dict and index and json.dumps(index, sort_keys=True).encode() == raw,
            "expected canonical public ladder inventory")
    for name, item in index.items():
        bits = name.split("/")
        require(name != INDEX and all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*", p)
                                      and p.lower() not in ("operators", "private", "journal", "journals",
                                                            "signer", "signers", "keys")
                                      for p in bits)
                and not name.lower().endswith((".pem", ".key", ".p12", ".pfx", ".seed"))
                and not re.search(r"\.(?:db|sqlite3?)(?:-wal|-shm|-journal)?$", name, re.I),
                "unexpected public file name")
        require(type(item) is list and len(item) == 2 and type(item[0]) is int and item[0] >= 0
                and type(item[1]) is str and PIN.fullmatch(item[1]), "invalid inventory row")
    return index


def geometry(raw, index, target):
    require(type(target) is int and target > 0, "need measured part payload budget")
    size = len(raw) + sum(pair[0] for pair in index.values())
    count = (size + target - 1) // target
    per_page = target // 65
    require(per_page > 0, "cannot store even one SHA-256 row")
    return dict(schema=SCHEMA, inventory_sha256=sha256(raw).hexdigest(), inventory_bytes=len(raw),
                stream_bytes=size, files=len(index) + 1, payload_bytes=target, parts=count,
                catalog_pages=(count + per_page - 1) // per_page)


@contextmanager
def fresh(source, destination):
    require(source.is_dir() and not source.is_symlink() and not destination.is_symlink()
            and not destination.exists() and not destination.resolve().is_relative_to(source.resolve()),
            "use a real source and a new separate output")
    with TemporaryDirectory(dir=destination.parent, prefix=".test-transport-") as tmp:
        root = Path(tmp) / "stage"
        root.mkdir(mode=0o700)
        yield root
        require(not destination.exists() and not destination.is_symlink(), "output occupied")
        root.rename(destination)


@contextmanager
def output(path):
    with path.open("xb") as f:
        yield f
        f.flush()
        os.fsync(f.fileno())


def write(path, data):
    with output(path) as f:
        require(f.write(data) == len(data), "short write")


def inventory(public, pin):
    require(not public.is_symlink() and not (public / INDEX).is_symlink(), "linked inventory")
    raw = (public / INDEX).read_bytes()
    index = entries(raw, pin)
    ladder_index.index(public, pin)
    return raw, index


def chunks(public, raw, index):
    yield raw
    for name, (size, pin) in index.items():
        path = public / name
        require(not path.is_symlink() and path.is_file(), "changed public file")
        h = sha256()
        count = 0
        with path.open("rb") as f:
            while block := f.read(CHUNK):
                count += len(block)
                h.update(block)
                yield block
        require((count, h.hexdigest()) == (size, pin), "file changed during packing")


def pack(public, destination, pin, target):
    with fresh(public, destination) as root:
        raw, index = inventory(public, pin)
        plan = geometry(raw, index, target)
        blocks = chunks(public, raw, index)
        pending = memoryview(b"")
        catalog = sha256()
        each = target // 65
        for page in range(plan["catalog_pages"]):
            with output(root / f"catalog-{page:08d}.txt") as log:
                for i in range(each*page, min(each*(page+1), plan["parts"])):
                    digest = sha256()
                    todo = min(target, plan["stream_bytes"] - i*target)
                    with output(root / f"data-{i:08d}.bin") as f:
                        while todo:
                            if not pending:
                                pending = memoryview(next(blocks, b""))
                            require(pending, "incomplete public stream")
                            part = pending[:todo]
                            require(f.write(part) == len(part), "short segment write")
                            digest.update(part)
                            todo -= len(part)
                            pending = pending[len(part):]
                    line = digest.hexdigest().encode("ascii") + b"\n"
                    catalog.update(line)
                    require(log.write(line) == len(line), "short catalog write")
        require(not pending and next(blocks, None) is None, "unlisted bytes")
        manifest = encoded(dict(plan, catalog_sha256=catalog.hexdigest()))
        require(len(manifest) <= target, "transport budget too small for root manifest")
        write(root / ROOT, manifest)
        external = sha256(manifest).hexdigest()
        check_parts(root, pin, external)
    return external


def check_parts(root, pin, external):
    names = set()
    for path in root.iterdir():
        require(not path.is_symlink() and path.is_file(), "unexpected transport entry")
        names.add(path.name)
    path = root / ROOT
    require(ROOT in names and ladder_index.digest(path) == external, "wrong transport root")
    raw = path.read_bytes()
    plan = json.loads(raw)
    require(encoded(plan) == raw and plan["schema"] == SCHEMA and plan["inventory_sha256"] == pin,
            "wrong public inventory or schema")
    for key in ("payload_bytes", "inventory_bytes", "stream_bytes", "parts", "catalog_pages", "files"):
        require(type(plan[key]) is int and plan[key] > 0, "invalid manifest value")
    budget = plan["payload_bytes"]
    total = plan["stream_bytes"]
    count = plan["parts"]
    pages = plan["catalog_pages"]
    each = budget // 65
    require(len(raw) <= budget and plan["inventory_bytes"] <= total and count == (total+budget-1)//budget
            and pages == (count+each-1)//each and len(names) == count+pages+1, "incorrect segment geometry")
    catalog = sha256()
    for page in range(pages):
        path = root / f"catalog-{page:08d}.txt"
        require(path.name in names and path.stat().st_size == min(each,count-page*each)*65, "catalog page length")
        with path.open("rb") as log:
            for i in range(page*each, min((page+1)*each, count)):
                line = log.read(65)
                catalog.update(line)
                part = root / f"data-{i:08d}.bin"
                require(part.name in names and part.stat().st_size == min(budget,total-i*budget)
                        and line == ladder_index.digest(part).encode() + b"\n", "segment changed or missing")
    require(catalog.hexdigest() == plan["catalog_sha256"], "catalog mismatch")
    return plan


def restore(root, destination, pin, external):
    with fresh(root, destination) as work:
        plan = check_parts(root, pin, external)
        budget = plan["payload_bytes"]
        offset = 0

        def recover(name, size, expected):
            nonlocal offset
            path = work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            h = sha256()
            with output(path) as dest:
                while size:
                    i, pos = divmod(offset, budget)
                    with (root / f"data-{i:08d}.bin").open("rb") as f:
                        f.seek(pos)
                        todo = min(size, budget-pos)
                        while todo:
                            block = f.read(min(CHUNK, todo))
                            require(block and dest.write(block) == len(block), "short segment or output")
                            h.update(block)
                            offset += len(block)
                            size -= len(block)
                            todo -= len(block)
            require(h.hexdigest() == expected, "restored file mismatch")

        recover(INDEX, plan["inventory_bytes"], pin)
        raw = (work / INDEX).read_bytes()
        index = entries(raw, pin)
        require(geometry(raw, index, budget) | {"catalog_sha256": plan["catalog_sha256"]} == plan,
                "inventory and transport disagree")
        for name, (size, expected) in index.items():
            recover(name, size, expected)
        require(offset == plan["stream_bytes"], "incomplete readback")
        ladder_index.index(work, pin)
    return plan


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("pack", "restore"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--inventory", required=True, help="independent ladder_index SHA-256")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--payload-bytes", type=int, help="usable bytes per object after transport overhead")
    group.add_argument("--manifest", help="independent transport.json SHA-256")
    args = parser.parse_args()
    require((args.action == "pack") == (args.payload_bytes is not None), "wrong pins or target")
    if args.action == "pack":
        pin = pack(args.source, args.destination, args.inventory, args.payload_bytes)
        plan = json.loads((args.destination / ROOT).read_bytes())
    else:
        pin = args.manifest
        plan = restore(args.source, args.destination, args.inventory, pin)
    print(json.dumps(dict(**plan, manifest_sha256=pin, qualification_credit=False), sort_keys=True))
