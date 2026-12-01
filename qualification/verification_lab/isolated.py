"""Separate constructors, source enrollment and detached reviewers."""

import json
import os
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory, TemporaryFile
from time import perf_counter_ns

from cryptogenesis.codec import canonical, loads
from cryptogenesis.sovereign_pq import LabError, Sandbox, export_network_filter
from qualification.observation_frontier import cold, sources

from . import aggregate, group

HERE = Path(__file__).resolve().parent
ROOT = sources.ROOT
DETACHED = (
    "cryptogenesis/codec.py", "cryptogenesis/crypto.py",
    "qualification/observation_frontier/index.py", "qualification/observation_frontier/review.py",
    "qualification/verification_lab/aggregate.py", "qualification/verification_lab/group.py",
)
SODIUM = Path(os.environ.get("CRYPTOGENESIS_LIBSODIUM", "/usr/lib/"
              + os.uname().machine + "-linux-gnu/libsodium.so.23"))


def _files(root, paths):
    pins = {}
    for name in paths:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(ROOT / name, target)
        pins[name] = sources.fingerprint(target.read_bytes())
    return pins


def _run(root, arguments, *, sodium=False, probe=False):
    bindings = ((SODIUM.resolve(strict=True), "/review-libsodium.so"),) if sodium else ()
    with TemporaryFile() as network:
        export_network_filter(network.fileno())
        sandbox = Sandbox(root, network, toolchain_bindings=bindings, read_only_workspace=True)
        if probe:
            sandbox.probe()
        started = perf_counter_ns()
        raw = sandbox.run(".", ["python3", "-B", *arguments], timeout=45)
    return json.loads(raw), perf_counter_ns() - started


def construct(dossier):
    with TemporaryDirectory(prefix="verification-constructor-") as folder:
        root = Path(folder)
        copyfile(HERE / "constructor.py", root / "constructor.py")
        (root / "dossier.json").write_bytes(canonical(dossier))
        result, elapsed = _run(root, ["-I", "/lab/constructor.py", "/lab/dossier.json"], probe=True)
    return {**result, "worker_wall_ns": elapsed}


DETACHED_SCRIPT = """\
import json, os
from pathlib import Path
assert not Path('/workspace').exists() and not Path('/lab/evidence').exists()
os.environ['CRYPTOGENESIS_LIBSODIUM'] = '/review-libsodium.so'
from cryptogenesis.codec import loads
from qualification.verification_lab.aggregate import verify, read_wire
data = loads(Path('context.json').read_bytes())
print(json.dumps(verify(data['anchor'], data['queries'], read_wire(Path('packet.json').read_bytes()))))
"""


def detached(anchor, queries, packet):
    raw = canonical(packet)
    with TemporaryDirectory(prefix="verification-detached-") as folder:
        root = Path(folder)
        _files(root, DETACHED)
        (root / "context.json").write_bytes(canonical({"anchor": anchor, "queries": queries}))
        (root / "packet.json").write_bytes(raw)
        results, elapsed = _run(root, ["-c", DETACHED_SCRIPT], sodium=True, probe=True)
    return results, elapsed


COLD_SCRIPT = """\
import json, os, sys
from pathlib import Path
assert not Path('/workspace').exists() and not list(Path('/tmp').iterdir())
os.environ['CRYPTOGENESIS_LIBSODIUM'] = '/review-libsodium.so'
from cryptogenesis.codec import loads
from qualification.verification_lab import aggregate, domains, group
data = loads(Path('enrollment.json').read_bytes())
values, receipt = domains.exact(sys.argv[1])
anchor = aggregate.independently_enroll(domains.scope(sys.argv[1], data['program']), values,
    [group.scalar(blind) for blind in data['blindings']])
print(json.dumps({'anchor': anchor, 'source': receipt}))
"""


def cold_enroll(domain, program, blindings, omit=None):
    with TemporaryDirectory(prefix="verification-enrollment-") as folder:
        root = Path(folder)
        pins = cold.materialize(root, domain, omit)
        pins.update(_files(root, [*DETACHED, "qualification/verification_lab/constructor.py",
                                  "qualification/verification_lab/domains.py"]))
        pins["native/libsodium"] = sources.fingerprint(SODIUM.read_bytes())
        if domain == "history":
            pins["native/openssl"] = sources.fingerprint(Path("/usr/bin/openssl").read_bytes())
        (root / "enrollment.json").write_bytes(canonical({
            "program": program, "blindings": [group.encode_scalar(value).hex() for value in blindings],
        }))
        try:
            result, elapsed = _run(root, ["-c", COLD_SCRIPT, domain], sodium=True, probe=True)
        except LabError as exc:
            if omit is None or "FileNotFoundError:" not in str(exc) or Path(omit).name not in str(exc):
                raise
            return {"omitted": omit, "status": "reconstruction-stopped"}
    if omit is not None:
        raise ValueError("cold enrollment accepted an omitted original input")
    return {**result, "declared_inputs": pins, "worker_wall_ns": elapsed}
