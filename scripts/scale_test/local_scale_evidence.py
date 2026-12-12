"""Local TEST measurements only. Leave the installed protocol codec and wallet intact."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from unittest.mock import patch

from cryptogenesis import codec, wallet
from cryptogenesis.wallet_storage import sync_directory
from qualification import committee_evidence, public_retention_profile as retention


def require(ok, why):
    if not ok:
        raise ValueError(why)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def sample_bytes(row, n):
    """Measure one bounded entry per registered process. No extension to packet formats."""
    require(type(row) is dict and row.keys() == {
        "observed_at_ms", "height", "tip", "operation", "submission_to_retention_ms", "runtimes"
    }, "not a local runtime observation")
    codec.canonical(dict(row, runtimes={}))
    require(type(row["height"]) is int and row["height"] > 0 and type(row["observed_at_ms"]) is int
            and type(row["submission_to_retention_ms"]) is int and row["submission_to_retention_ms"] >= 0
            and type(row["operation"]) is str and committee_evidence.DIGEST.fullmatch(row["tip"]),
            "invalid sample header")
    workers = row["runtimes"]
    # Setup, quorum loss and the terminal exit can have fewer peers. Only the
    # stage verifier can qualify the full, simultaneous, unchanged duty window.
    require(type(workers) is dict and 0 < len(workers) <= n, "bad runtime count")
    for role, status in workers.items():
        suffix = role.removeprefix("seat-")
        require(suffix.isdigit() and role == f"seat-{int(suffix)}" and int(suffix) < n,
                "unregistered process")
        require(type(status) is dict and status.keys() == {"height", "pid", "tip", "active"}
                and type(status["active"]) is bool and type(status["pid"]) is int and status["pid"] > 0
                and type(status["height"]) is int and status["height"] >= 0
                and committee_evidence.DIGEST.fullmatch(status["tip"]), "invalid runtime")
        codec._validate(status)
    return encode(row)


class RuntimeRows:
    """Reopen immutable JSONL on each pass. Never buffer N times the full chain."""
    def __init__(self, path, n):
        self.path, self.n = Path(path), n

    def __iter__(self):
        # Header uses the native codec bound. The fixed worker schema has
        # two 63-bit integers, one boolean, one digest and the role label.
        limit = codec.MAX_BYTES + self.n * (384 + len(str(self.n))) + 1
        with self.path.open("rb") as src:
            while raw := src.readline(limit + 1):
                require(len(raw) <= limit and raw.endswith(b"\n"), "truncated or oversized trace")
                row = json.loads(raw)
                require(sample_bytes(row, self.n) + b"\n" == raw, "noncanonical trace")
                yield row


def record_bytes(name, value, n, epochs, terminal):
    """Validate individual rows instead of nesting all rows inside a protocol packet."""
    limits = {
        "public-retention.json": {"checkpoints": terminal, "rotations": epochs - 1},
        "rotation-preflight.json": {"rotations": epochs, "eligible": n, "missing": n},
        "duty-coverage.json": dict.fromkeys(("scheduled", "performed", "common_synchronized",
                                            "certificate_included", "without_verified_duty"), n),
    }[name]
    header = value.copy()
    for key, bound in limits.items():
        items = header.pop(key)
        require(type(items) is list and len(items) <= bound, "stage evidence exceeds plan")
        for row in items:
            if key == "checkpoints" or key == "rotations" and name == "public-retention.json":
                require(type(row) is list and len(row) == (5 if key == "checkpoints" else 3)
                        and all(type(i) is int and i >= 0 for i in row), "invalid retention row")
            elif key == "rotations":
                require(type(row) is dict and row.keys() == {"epoch", "height", "incoming", "outgoing", "tip"},
                        "invalid election record")
            else:
                require(type(row) is str and row.startswith("seat-") and row[5:].isdigit()
                        and row == f"seat-{int(row[5:])}" and int(row[5:]) < n, "unknown seat")
            codec.canonical(row)
    codec.canonical(header)
    return encode(value) + b"\n"


def publish(path, data, replace):
    require(not path.is_symlink(), "unexpected link")
    with NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temporary = Path(out.name)
        try:
            require(out.write(data) == len(data), "short evidence write")
            out.flush()
            os.fsync(out.fileno())
            out.close()
            if replace:
                os.replace(temporary, path)
            else:
                os.link(temporary, path)
            sync_directory(path.parent)
        finally:
            temporary.unlink(missing_ok=True)


@contextmanager
def local_records(native, *, n, epochs, terminal):
    """Enter only around an isolated, installed TEST campaign with a verified plan."""
    from qualification import committee_rotation_campaign as campaign

    native = Path(native)
    require(n > 0 and epochs >= 3 and terminal > 0, "missing plan")
    original = retention.write_json

    class Measurements:
        def __getattr__(self, key):
            return getattr(codec, key)

        def canonical(self, value, **kwargs):
            if not kwargs and type(value) is dict and "runtimes" in value:
                require(value["height"] <= terminal, "sample exceeds plan")
                return sample_bytes(value, n)
            return codec.canonical(value, **kwargs)

    class Files:
        def __getattr__(self, key):
            return getattr(wallet, key)

        def write_json(self, path, value, *, replace=False, **kwargs):
            path = Path(path)
            if not kwargs and path.parent == native and path.name in ("rotation-preflight.json", "duty-coverage.json"):
                require(not replace or path.name == "duty-coverage.json", "forecast cannot be replaced")
                return publish(path, record_bytes(path.name, value, n, epochs, terminal), replace)
            return wallet.write_json(path, value, replace=replace, **kwargs)

    def write_retention(path, value):
        if Path(path) == native / "public-retention.json" and "checkpoints" in value:
            return publish(Path(path), record_bytes("public-retention.json", value, n, epochs, terminal), False)
        return original(path, value)

    # Replace only these local importer references. Other modules, signer processes,
    # network messages, private stores and on-chain objects keep their original codec.
    with (patch.object(campaign, "codec", Measurements()), patch.object(campaign, "wallet", Files()),
          patch.object(retention, "write_json", write_retention)):
        yield
