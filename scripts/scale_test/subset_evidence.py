"""Lossless public TEST proof subsets for the installed #184 shared-proof campaign.

Run as an isolated wrapper around qualification.committee_rotation_campaign,
or import capture_adapter() in an installed launcher's ExitStack.  The standard
measure() still runs first. No private store, wallet or signer journal is copied.
"""
from contextlib import closing, contextmanager
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

from cryptogenesis import codec
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet_storage import sync_directory
from qualification import committee_evidence, proof_components as proofs
from qualification import public_retention_profile as profile
from qualification.shared_proof_reservation import SharedProofReservation

SCHEMA = "public-TEST-subsets-1"
FOLDER = "proof-subsets"


def require(test, message):
    if not test:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def location(key, size):
    """Map only the three immutable content classes, never arbitrary pool paths."""
    kind, _, name = key.rpartition("/")
    require(proofs.PART_ID.fullmatch(name) and type(size) is int and size > 0, "bad content entry")
    if kind == "manifest":
        require(size <= codec.MAX_BYTES + 1, "invalid manifest width")
        folder = "manifests"
    elif kind == "page-index":
        require(64 <= size <= 32 * proofs.PAGE_PAIRS and size % 32 == 0, "invalid page index")
        folder = "page-indexes"
    else:
        require(key == name and size == proofs.PAIR_BYTES, "unknown proof content")
        folder = ""
    return Path(folder) / (name + ".bin")


def export(pool, archive, target_bytes=64 << 20):
    """Publish a manifest last. The transport chunk target never limits total evidence."""
    require(type(target_bytes) is int and target_bytes > 0, "invalid segment size")
    audit_file = archive / "public-retention.json"
    audit = json.loads(audit_file.read_bytes())
    capacity, reserved, entries = profile._inventory(pool)
    require(capacity == audit["capacity_bytes"] and reserved == audit["reserved_bytes"],
            "wrong evidence budget")
    target = archive / FOLDER
    target.mkdir(mode=0o700)
    parts = []
    with closing(SegmentWriter(target, target_bytes, parts)) as writer:
        for key, size in sorted(entries.items()):
            path = pool / location(key, size)
            require(not path.is_symlink() and not path.parent.is_symlink(), "linked proof")
            raw = read_bounded(path, size)
            require(len(raw) == size and sha256(raw).hexdigest() == path.stem, "public content mismatch")
            writer.append(raw)
    require(sum(size for size, _ in parts) == reserved, "short archive")
    result = dict(schema=SCHEMA, public_retention_sha256=digest(audit_file),
                  genesis_sha256=digest(archive / "genesis.json"),
                  complete=audit["campaign_body_completed"], segments=parts,
                  objects=sorted(entries.items()), bytes=reserved, target_bytes=target_bytes)
    with (target / "manifest.json").open("xb") as f:
        f.write(canonical(result))
        f.flush()
        os.fsync(f.fileno())
    sync_directory(target)
    sync_directory(archive)
    return digest(target / "manifest.json")


class SegmentWriter:
    def __init__(self, root, limit, parts):
        self.root, self.limit, self.parts = root, limit, parts
        self.file = None

    def append(self, raw):
        view = memoryview(raw)
        while view:
            if self.file is None:
                self.file = (self.root / f"{len(self.parts):06}.bin").open("xb")
                self.hash = sha256()
            size = min(len(view), self.limit - self.file.tell())
            require(self.file.write(view[:size]) == size, "short segment write")
            self.hash.update(view[:size])
            view = view[size:]
            if self.file.tell() == self.limit:
                self.close()

    def close(self):
        if self.file is not None:
            stream, self.file = self.file, None
            with stream:
                stream.flush()
                os.fsync(stream.fileno())
                self.parts.append([stream.tell(), self.hash.hexdigest()])


@contextmanager
def capture_adapter(target_bytes=64 << 20):
    """Wrap just the existing final audit while the public pool still exists."""
    original = profile.capture

    @contextmanager
    def capture(peers):
        try:
            with original(peers):
                yield
        except BaseException:
            try:
                audit = json.loads((peers.archive / "public-retention.json").read_bytes())
                if audit.get("campaign_body_completed") is False and "incomplete" in audit:
                    from failed_subsets import save
                    pin = save(peers.public_pool, peers.archive, target_bytes)
                    print("Adverse-only TEST subset SHA-256", pin, file=sys.stderr, flush=True)
                else:
                    export(peers.public_pool, peers.archive, target_bytes)
            except Exception as exc:
                print("Subset export incomplete:", type(exc).__name__, file=sys.stderr)
            raise
        else:
            pin = export(peers.public_pool, peers.archive, target_bytes)
            print("Public TEST subset manifest SHA-256", pin, file=sys.stderr, flush=True)

    with patch.object(profile, "capture", capture):
        yield


def launch():
    from qualification import committee_rotation_campaign
    require(sys.flags.isolated and __debug__, "isolated installed interpreter required")
    require("--offline-export-fixture" not in sys.argv and
            ("--shared-public-proof-reservation" in sys.argv or "--help" in sys.argv),
            "real installed shared-proof TEST campaign required")
    from contextlib import nullcontext
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from combined_250 import entry as producer
    from timeout_evidence import capture as adverse_capture
    context = producer(Path(sys.argv[1]),committee_rotation_campaign) if "EXACT_N" in os.environ else nullcontext()
    with context, capture_adapter(), adverse_capture(committee_rotation_campaign):
        committee_rotation_campaign.main()


if __name__ == "__main__":
    launch()
