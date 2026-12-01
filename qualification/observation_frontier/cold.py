"""Exercise evidence-producer source sufficiency without a working-tree mount."""

from argparse import ArgumentParser
import json
from pathlib import Path
import platform
from shutil import copyfile
from tempfile import TemporaryDirectory, TemporaryFile
from time import perf_counter_ns

from cryptogenesis.sovereign_pq import LabError, Sandbox, export_network_filter

from . import sources

CORE_MODULES = (
    "evidence_packet", "hosted_archive", "nanoda_aggregate", "nanoda_receipt_audit",
    "cross_round_proof", "cross_round_signer", "frontier_kernel_replay", "frontier_math_scope",
    "nanoda_matrix", "round_transcript",
)
OBS_MODULES = ("index", "sources", "challenge")
HISTORY_PATHS = tuple(str(path.relative_to(sources.ROOT)) for path in sorted(sources.HISTORICAL.glob("*")) if path.is_file())
PROOF_PATHS = ("evidence/EVOLUTION-hosted-originals.zip", "evidence/evolution-hosted-inventory.json",
               "evidence/nanoda-requalification.json", "evidence/evolution-cross-round-kernels.json")
DATA = {"history": HISTORY_PATHS, "proof": PROOF_PATHS}
SCRIPT = '''
import json, os, pathlib, resource, sys
from qualification.observation_frontier import challenge, index, sources
assert not pathlib.Path("/workspace").exists()
assert not pathlib.Path("/home/agent").exists()
assert sorted(p.name for p in pathlib.Path(".").iterdir()) in [
    ["cryptogenesis", "qualification", "tests"], ["cryptogenesis", "evidence", "qualification"]]
assert not list(pathlib.Path("/tmp").iterdir())
kind = sys.argv[1]
if kind == "history":
    os.environ["CRYPTOGENESIS_LIBSODIUM"] = "/review-libsodium.so"
rows, source = sources.SOURCES[kind]()
root = index.Index(rows, sources.SCOPE[kind]).pin
assert root["root"] == challenge.root_for_exact(rows)
usage = resource.getrusage(resource.RUSAGE_SELF)
child = resource.getrusage(resource.RUSAGE_CHILDREN)
print(json.dumps({"root": root, "source": source, "own_cpu_ns": round((usage.ru_utime + usage.ru_stime) * 1e9),
                  "child_cpu_ns": round((child.ru_utime + child.ru_stime) * 1e9),
                  "max_rss_kib": max(usage.ru_maxrss, child.ru_maxrss)}))
'''


def materialize(root, kind, omit=None):
    files = [*sorted(sources.ROOT.glob("cryptogenesis/*.py")),
             *(sources.ROOT / "qualification" / (name + ".py") for name in CORE_MODULES),
             *(sources.ROOT / "qualification/observation_frontier" / (name + ".py") for name in OBS_MODULES),
             *(sources.ROOT / name for name in DATA[kind] if name != omit)]
    identities = {}
    for origin in files:
        name = origin.relative_to(sources.ROOT)
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(origin, target)
        identities[name.as_posix()] = sources.fingerprint(target.read_bytes())
    return identities


def fresh(kind, omit=None):
    started = perf_counter_ns()
    with TemporaryDirectory(prefix="cold-observation-") as folder, TemporaryFile() as policy:
        root = Path(folder)
        inputs = materialize(root, kind, omit)
        bindings = ()
        if kind == "history":
            sodium = Path("/usr/lib") / (platform.machine() + "-linux-gnu") / "libsodium.so.23"
            sodium = sodium.resolve(strict=True)
            inputs["native/libsodium"] = sources.fingerprint(sodium.read_bytes())
            inputs["native/openssl"] = sources.fingerprint(Path("/usr/bin/openssl").read_bytes())
            bindings = ((sodium, "/review-libsodium.so"),)
        export_network_filter(policy.fileno())
        sandbox = Sandbox(root, policy, read_only_workspace=True, toolchain_bindings=bindings)
        sandbox.probe()
        try:
            raw = sandbox.run(".", ["python3", "-B", "-c", SCRIPT, kind], timeout=40)
        except LabError as error:
            if omit is None or "FileNotFoundError:" not in str(error) or Path(omit).name not in str(error):
                raise
            return {"omitted": omit, "verdict": "absent-declared-source", "wall_ns": perf_counter_ns() - started}
    if omit is not None:
        raise ValueError("cold worker accepted a missing declared input")
    return {**json.loads(raw), "declared_inputs": inputs, "wall_ns": perf_counter_ns() - started}


def run(expected):
    actual = {kind: fresh(kind) for kind in DATA}
    for kind, result in actual.items():
        if result["root"] != expected[kind]:
            raise ValueError("cold source reconstruction differs from the independently enrolled observation")
    negative = {"history": ("tests/fixtures/historical/manifest.json", next(
                  name for name in HISTORY_PATHS if name.endswith(".jsonl.gz"))),
                "proof": PROOF_PATHS}
    checks = [fresh(kind, name) for kind, names in negative.items() for name in names]
    return {"schema": "cryptogenesis.observation-frontier.cold-replay.v1", "reconstruction": actual,
            "negative": checks, "production_authority": False, "whole_lean_kernel_rebuilt": False}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--history-root", required=True, type=Path)
    parser.add_argument("--proof-root", required=True, type=Path)
    args = parser.parse_args()
    anchors = {kind: json.loads(path.read_bytes()) for kind, path in
               (("history", args.history_root), ("proof", args.proof_root))}
    print(json.dumps(run(anchors), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
