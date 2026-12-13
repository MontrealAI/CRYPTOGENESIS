"""Fresh signer-free restoration of every retained public TEST subset and index."""
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from subset_evidence import (FOLDER, SCHEMA, SharedProofReservation, canonical, codec, committee_evidence,
                             digest, location, profile, proofs, read_bounded, require, sha256)
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.consensus_scale_ramp import checkpoint
from cryptogenesis import wallet


def inventory(folder, pin, *, partial=False):
    path = folder / "manifest.json"
    require(not folder.is_symlink() and not path.is_symlink() and digest(path) == pin,
            "untrusted transport manifest")
    raw = path.read_bytes()
    m = json.loads(raw)
    require(canonical(m) == raw and m["schema"] == SCHEMA and m["complete"] is (not partial),
            "noncanonical or interrupted campaign")
    target = m["target_bytes"]
    require(type(target) is int and target > 0 and type(m["bytes"]) is int and m["bytes"] > 0 and
            len(m["segments"]) == (m["bytes"] + target - 1) // target, "bad segment geometry")
    require(set(p.name for p in folder.iterdir()) ==
            {"manifest.json", *(f"{i:06}.bin" for i in range(len(m["segments"])))}, "segment set changed")
    for i, (size, checksum) in enumerate(m["segments"]):
        filename = folder / f"{i:06}.bin"
        require(type(size) is int and size == min(target, m["bytes"] - i*target)
                and not filename.is_symlink() and filename.is_file()
                and filename.stat().st_size == size and digest(filename) == checksum, "segment mismatch")
    return m


def restore(archive, pin, pool, *, partial=False):
    folder = archive / FOLDER
    m = inventory(folder, pin, partial=partial)
    path = archive / "public-retention.json"
    require(digest(path) == m["public_retention_sha256"] and
            digest(archive / "genesis.json") == m["genesis_sha256"], "wrong retention or genesis")
    audit = json.loads(path.read_bytes())
    require(audit["campaign_body_completed"] is (not partial) and
            0 < m["bytes"] == audit["reserved_bytes"] <= audit["capacity_bytes"], "content budget")
    pool.mkdir(mode=0o700)
    (pool / "manifests").mkdir()
    (pool / "page-indexes").mkdir()
    SharedProofReservation.create(pool, audit["capacity_bytes"])
    offset, last = 0, ""
    target = m["target_bytes"]
    with closing(SharedProofReservation(pool, audit["capacity_bytes"])) as store:
        db = store.database
        db.execute("BEGIN IMMEDIATE")
        for key, size in m["objects"]:
            dest = pool / location(key, size)
            require(last < key and offset + size <= m["bytes"], "duplicate, reordered or extra entry")
            last = key
            content = bytearray()
            while len(content) < size:
                i, within = divmod(offset, target)
                take = min(target - within, size - len(content))
                with (folder / f"{i:06}.bin").open("rb") as source:
                    source.seek(within)
                    chunk = source.read(take)
                require(len(chunk) == take, "truncated proof bytes")
                content.extend(chunk)
                offset += take
            require(sha256(content).hexdigest() == dest.stem, "proof object mismatch")
            with dest.open("xb") as f:
                require(f.write(content) == size, "short object write")
            db.execute("INSERT INTO content VALUES (?, ?)", (key, size))
            if key.startswith("page-index/"):
                # Index names bind the ordered sequence of complete signature pairs.
                h = sha256()
                for pos in range(0, size, 32):
                    pair = pool / (content[pos:pos+32].hex() + ".bin")
                    h.update(read_bounded(pair, proofs.PAIR_BYTES))
                with (pool / (h.hexdigest() + ".pairs")).open("xb") as f:
                    f.write(content)
        require(offset == m["bytes"], "incomplete content inventory")
        db.execute("UPDATE budget SET reserved=? WHERE slot=1", (offset,))
        db.execute("COMMIT")
    return audit


def interrupted_rows(path, length):
    """Consume the entire prefix without retaining every height's runtime map."""
    require(length > 0, "empty prefix")
    with path.open("rb") as source:
        for height, raw in zip(range(1, length+1), source, strict=True):
            row = json.loads(raw)
            require(type(row["height"]) is int and row["height"] == height, "wrong prefix height")
            yield dict(height=height, tip=row["tip"])


def verify_pool(archive, pool, *, partial=False):
    """Also accepts an equivalent, intact native public pool supplied by the run owner."""
    audit = json.loads((archive / "public-retention.json").read_bytes())
    require(audit["campaign_body_completed"] is (not partial), "wrong completion state")
    if partial:
        require(not (archive / "report.json").exists(), "expected a partial prefix")
        rows = interrupted_rows(archive / "local-runtime-samples.jsonl", len(audit["checkpoints"]))
    else:
        report = committee_evidence.read(archive / "report.json")
        require(report["scope"] == committee_evidence.LIVE and
                report["shared_certified_proof_reservation_bytes"] == audit["capacity_bytes"],
                "wrong TEST scope or reservation")
        rows = report["blocks"]
        require(len(rows) == len(audit["checkpoints"]) > 0, "wrong prefix length")
    genesis = wallet.read_json(archive / "genesis.json")
    require(genesis["native_asset"]["symbol"] == "TEST" and "financial_authority" not in genesis,
            "wrong TEST domain")
    parent = StandardNativeLedger(genesis)
    require(parent.committee_test and audit["chain_id"] == parent.chain_id, "wrong history")
    cuts = []
    by_height = defaultdict(list)
    for key, size in profile._inventory(pool)[2].items():
        if key.startswith("manifest/"):
            path = pool / location(key, size)
            raw = read_bounded(path, size)
            by_height[codec.loads(raw[:-1])["anchor"]["height"]].append(path)

    def read_part(identity, limit):
        return proofs.read_page(pool, identity, limit)

    total = alternatives = 0
    from cryptogenesis import native_committee_handoff as election
    for h, row in enumerate(rows, 1):
        anchor = proofs.anchor(parent)
        selected = proofs.load(archive / "seals" / f"{h:08d}", "seal", anchor)["seal"]
        child = verify_certified(parent, selected)
        epoch = child._state[election.FIELD]["selection_epoch"]
        cuts.append(dict(height=h, checkpoint=checkpoint(child), election_epoch=epoch))
        require(row["height"] == h, "wrong height")
        if partial:
            require(child.tip == row["tip"], "selected seal differs from interrupted trace")
        else:
            require(checkpoint(child) == row["checkpoint"] and epoch == row["election_epoch"],
                    "selected seal differs from campaign")
        paths = by_height[h]
        require(len(paths) == audit["checkpoints"][h-1][1] > 0, "missing subset")
        for path in paths:
            raw = read_bounded(path, codec.MAX_BYTES + 1)
            require(sha256(raw).hexdigest() == path.stem, "manifest changed")
            value = proofs.reconstruct(raw[:-1], read_part, "seal", anchor)
            other = verify_certified(parent, value["seal"])
            require(checkpoint(other) == checkpoint(child), "conflicting certificate subset")
            total += 1
            alternatives += value["seal"] != selected
        parent = child
    measured = profile.measure(pool, parent.chain_id, cuts, audit["capacity_bytes"])
    require(canonical(audit) == canonical(dict(measured, campaign_body_completed=not partial)),
            "per-height retention disagrees")
    require(parent.tip == audit["tip"] and (partial or checkpoint(parent) == report["checkpoint"]),
            "wrong subset terminal checkpoint")
    return dict(schema=SCHEMA, complete=not partial, checkpoint=checkpoint(parent),
                manifests=total, differing_from_selected=alternatives, logical_bytes=measured["reserved_bytes"],
                verification="every subset, both native signature families, no signer",
                qualification_credit=False)


def replay(archive, pin, *, partial=False):
    with TemporaryDirectory(prefix="subset-readback-") as work:
        pool = Path(work) / "public"
        restore(archive, pin, pool, partial=partial)
        return dict(verify_pool(archive, pool, partial=partial), manifest_sha256=pin)


if __name__ == "__main__":
    require(sys.flags.isolated and __debug__ and len(sys.argv) in (3, 4) and
            sys.argv[3:] in ([], ["--interrupted-prefix"]),
            "use python -IB subset_replay.py NATIVE MANIFEST_SHA256 [--interrupted-prefix]")
    from exact_io import reader
    with reader():
        print(json.dumps(replay(Path(sys.argv[1]), sys.argv[2], partial=len(sys.argv) == 4), sort_keys=True))
