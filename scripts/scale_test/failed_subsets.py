"""Adverse-only TEST export. Never construct the successful proof-subsets directory."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path

from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet_storage import sync_directory
from qualification import public_retention_profile as profile

FOLDER = "adverse-subsets"
SCHEMA = "public-TEST-interrupted-subsets-1"


def require(ok):
    if not ok:
        raise ValueError("invalid interrupted TEST evidence")


def pin(path):
    from subset_evidence import digest
    require(path.is_file() and not path.is_symlink())
    return digest(path)


def fixed(archive):
    audit = archive / "public-retention.json"
    audit_pin = pin(audit)
    report = json.loads(audit.read_bytes())
    require(report["campaign_body_completed"] is False and "incomplete" in report
            and not (archive / "proof-subsets").exists())
    return dict(schema=SCHEMA, complete=False, credit=False, audit_sha256=audit_pin,
                genesis_sha256=pin(archive / "genesis.json"))


def save(pool, archive, target_bytes):
    """After worker exit, retain every readable, matching public reservation, enumerating any gap."""
    from subset_evidence import SegmentWriter, canonical, location
    require(type(target_bytes) is int and target_bytes > 0)
    base = fixed(archive)
    capacity, reserved, inventory = profile._inventory(pool)
    target = archive / FOLDER
    target.mkdir(mode=0o700)
    segments, objects, unavailable = [], [], []
    with closing(SegmentWriter(target, target_bytes, segments)) as writer:
        for key, size in sorted(inventory.items()):
            path = pool / location(key, size)
            if path.is_symlink() or path.parent.is_symlink() or not path.is_file() or path.stat().st_size != size:
                unavailable.append([key, size])
                continue
            raw = read_bounded(path, size)
            if len(raw) != size or sha256(raw).hexdigest() != path.stem:
                unavailable.append([key, size])
                continue
            writer.append(raw)
            objects.append([key, size])
    stored = sum(x[1] for x in objects)
    require(stored == sum(x[0] for x in segments) == reserved - sum(x[1] for x in unavailable))
    payload = dict(**base, capacity=capacity, reserved=reserved, objects=objects, unavailable=unavailable,
                   target_bytes=target_bytes, segments=segments, stored=stored)
    manifest = target / "manifest.json"
    with manifest.open("xb") as fp:
        fp.write(canonical(payload))
        fp.flush()
        os.fsync(fp.fileno())
    sync_directory(target)
    sync_directory(archive)
    return pin(manifest)


def readback(archive, expected):
    """Independently stream segments against the externally pinned index. No quorum or finality credit."""
    from subset_evidence import canonical, location
    root = archive / FOLDER
    path = root / "manifest.json"
    require(not root.is_symlink() and pin(path) == expected)
    raw = path.read_bytes()
    m = json.loads(raw)
    base = fixed(archive)
    require(canonical(m) == raw and all(type(m[k]) is type(v) and m[k] == v for k, v in base.items()))
    require(set(m) == set(base) | {"capacity","reserved","objects","unavailable","target_bytes","segments","stored"})
    for k in ("capacity", "reserved", "target_bytes", "stored"):
        require(type(m[k]) is int and m[k] >= 0)
    require(0 < m["reserved"] <= m["capacity"] and m["target_bytes"] > 0)
    all_items = m["objects"] + m["unavailable"]
    for key, size in all_items:
        location(key, size)
    require(len(dict(all_items)) == len(all_items) and sum(n for _,n in all_items) == m["reserved"])
    require(sum(n for _,n in m["objects"]) == m["stored"])
    entries = list(enumerate(m["segments"]))
    require({p.name for p in root.iterdir()} == {"manifest.json", *(f"{i:06}.bin" for i,_ in entries)})
    it = iter(m["objects"])
    obj = next(it, None)
    pending = 0
    total = 0
    for i, (length, digest) in entries:
        part = root / f"{i:06}.bin"
        require(type(length) is int and length == min(m["target_bytes"], m["stored"]-total)
                and length > 0 and part.stat().st_size == length and pin(part) == digest)
        with part.open("rb") as fp:
            left = length
            while left:
                if not pending:
                    require(obj is not None)
                    key, pending = obj
                    h = sha256()
                data = fp.read(min(left, pending, 1 << 20))
                require(bool(data))
                left -= len(data)
                pending -= len(data)
                total += len(data)
                h.update(data)
                if not pending:
                    require(h.hexdigest() == key.split("/")[-1])
                    obj = next(it, None)
    require(not pending and obj is None and total == m["stored"])
    return dict(stored=total, objects=len(m["objects"]), missing=len(m["unavailable"]),
                reserved=m["reserved"], parts=len(entries), credit=False, manifest=expected)


if __name__ == "__main__":
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    print(json.dumps(readback(Path(sys.argv[1]), sys.argv[2]), sort_keys=True))
