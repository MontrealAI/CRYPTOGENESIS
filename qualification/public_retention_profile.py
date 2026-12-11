"""Measure the shared TEST pool once, after workers stop and before temporary cleanup.

This is a byte audit. It grants no authority to a seal, operator or checkpoint.
It never opens key stores, signer journals, per-operator databases or caches.
"""

from collections import Counter
from contextlib import closing, contextmanager
from sqlite3 import connect

from cryptogenesis.codec import MAX_BYTES, loads
from cryptogenesis.research_storage import read_bounded, sha256
from cryptogenesis.wallet import write_json

from . import proof_components as proofs
from .shared_proof_reservation import SharedProofReservation, pair_layout


def _inventory(pool):
    path = pool / SharedProofReservation.filename
    if pool.is_symlink() or path.is_symlink() or (pool / "manifests").is_symlink():
        raise ValueError("unexpected TEST proof pool link")
    with closing(connect(path.absolute().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
        db.execute("BEGIN")
        capacity, reserved = db.execute("SELECT bytes, reserved FROM budget WHERE slot=1").fetchone()
        contents = dict(db.execute("SELECT identity, bytes FROM content"))
    if not 0 < reserved <= capacity or sum(contents.values()) != reserved:
        raise ValueError("public TEST proof reservation does not reconcile")
    return capacity, reserved, contents


def measure(pool, chain_id, checkpoints, capacity):
    """Reconstruct both layouts from the very same observed certificate subsets."""
    actual_capacity, reserved, inventory = _inventory(pool)
    if actual_capacity != capacity or not checkpoints:
        raise ValueError("unexpected shared TEST reservation or empty campaign")
    manifests = []
    for key, size in inventory.items():
        if key.startswith("manifest/"):
            digest = key.removeprefix("manifest/")
            if not proofs.PART_ID.fullmatch(digest) or not 1 < size <= MAX_BYTES + 1:
                raise ValueError("invalid shared TEST manifest identity")
            raw = read_bounded(pool / "manifests" / (digest + ".bin"), size)
            if len(raw) != size or sha256(raw) != digest or not raw.endswith(b"\n"):
                raise ValueError("corrupt shared TEST manifest")
            anchor = loads(raw[:-1])["anchor"]
            manifest, _ = proofs.parse_manifest(raw[:-1], "seal", anchor)
            height = anchor["height"]
            if anchor["chain_id"] != chain_id or type(height) is not int or not 1 <= height <= len(checkpoints):
                raise ValueError("manifest outside collected TEST history")
            manifests.append((height, size, manifest["parts"]))

    # Attribute shared bytes to their first certified height, independent of
    # publication order, signer count and the number of hard links.
    seen_pages, retained = set(), {}
    old, new, counts = Counter(), Counter(), Counter()
    for height, size, parts in sorted(manifests, key=lambda row: row[0]):
        old[height] += size
        new[height] += size
        counts[height] += 1
        for part in parts:
            identity = part["id"]
            if identity in seen_pages:
                continue
            seen_pages.add(identity)
            limit = proofs.PAIR_BYTES * part["pairs"]
            data = proofs.read_page(pool, identity, limit)
            if len(data) != limit or sha256(data) != identity:
                raise ValueError("shared TEST page differs from its wire commitment")
            old[height] += len(data)
            pairs, indexes = pair_layout(proofs.Prepared({}, {identity: data}))
            for index in indexes.values():
                pairs["page-index/" + sha256(index)] = index
            for name, content in pairs.items():
                if name not in retained:
                    retained[name] = len(content)
                    new[height] += len(content)
    if (retained != {k: v for k, v in inventory.items() if not k.startswith("manifest/")}
            or sum(new.values()) != reserved):
        raise ValueError("shared TEST content differs from the measured layout")

    rows, rotations = [], []
    epoch = total = last_rotation = 0
    for height, receipt in enumerate(checkpoints, 1):
        if receipt["height"] != height or not counts[height]:
            raise ValueError("noncontiguous TEST proof collection")
        total += new[height]
        rows.append([height, counts[height], old[height], new[height], total])
        selected = receipt["election_epoch"]
        if selected != epoch:
            if selected != epoch + 1:
                raise ValueError("noncontiguous TEST election epochs")
            # The first boundary includes all initial registration work.
            if epoch:
                rotations.append([selected, height, total - last_rotation])
            epoch, last_rotation = selected, total

    return {
        "scope": "unique logical shared TEST content only, excluding filesystem overhead, cache and writes",
        "chain_id": chain_id, "tip": checkpoints[-1]["checkpoint"]["tip"],
        "capacity_bytes": capacity, "reserved_bytes": total, "remaining_bytes": capacity - total,
        "legacy_layout_bytes_for_same_manifests": sum(old.values()), "saved_bytes": sum(old.values()) - total,
        "checkpoint_columns": ["height", "manifest_count", "legacy_added_bytes", "added_bytes", "total_bytes"],
        "checkpoints": rows,
        "rotation_columns": ["selection_epoch", "height", "bytes_added_since_previous_rotation"],
        "rotations": rotations,
    }


@contextmanager
def capture(peers):
    """Enter before launching workers so their ExitStack callbacks run first."""
    output = peers.archive / "public-retention.json"

    def record(completed):
        result = measure(peers.public_pool, peers.chain.chain_id, peers.receipts, peers.public_proof_reservation)
        write_json(output, {**result, "campaign_body_completed": completed})

    try:
        yield
    except BaseException:
        # An interrupted reservation can have no matching published bytes.
        # Never obscure the original operator failure or export private paths.
        try:
            record(False)
        except Exception as error:
            try:
                write_json(output, {"campaign_body_completed": False, "incomplete": type(error).__name__})
            except OSError:
                pass
        raise
    else:
        record(True)
