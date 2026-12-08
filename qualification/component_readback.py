"""Compare and challenge already certified component archives, with no signing keys."""

from argparse import ArgumentParser
from base64 import b64decode, b64encode
from copy import deepcopy
import json
from pathlib import Path
from shutil import copytree
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical

from . import proof_components as components
from .component_campaign import LEGACY
from .consensus_scale_ramp import checkpoint
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger
from .validation_transcendence import require


def refuse(function):
    try:
        function()
    except (ValueError, OSError) as exc:
        return str(exc)
    raise ledger.LedgerError("invalid native evidence passed a readback control")


def controls(directory, parent, scope, seal):
    with TemporaryDirectory() as scratch:
        copy = Path(scratch) / "input"
        copytree(directory, copy)
        document = wallet.read_json(copy / "manifest.json")
        selected = document["parts"][0]["id"]
        page = copy / "parts" / (selected + ".bin")
        original = page.read_bytes()
        page.unlink()
        missing = refuse(lambda: components.load(copy, "seal", scope))
        page.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        corrupt = refuse(lambda: components.load(copy, "seal", scope))
        page.write_bytes(original)
        restored = components.load(copy, "seal", scope)["seal"]
        require(restored == seal, "resumed component read recovered different proof bytes")

    foreign = refuse(lambda: components.load(directory, "seal", {**scope, "chain_id": "foreign-test"}))

    def verify_reassembled(changed):
        packed = components.prepare(changed, "seal", scope)
        rebuilt = components.reconstruct(canonical(packed.manifest), lambda k, _: packed.pages[k], "seal", scope)
        return verify_certified(parent, rebuilt)

    incomplete = deepcopy(seal)
    incomplete["native_block"]["certificate"].pop(next(iter(incomplete["native_block"]["certificate"])))
    incomplete_quorum = refuse(lambda: verify_reassembled(incomplete))

    invalid = deepcopy(seal)
    signatures = next(iter(invalid["native_block"]["certificate"].values()))
    family = ledger.PQ_ONLY_ALGORITHMS[0]
    raw = b64decode(signatures[family])
    signatures[family] = b64encode(bytes([raw[0] ^ 1]) + raw[1:]).decode("ascii")
    invalid_signature = refuse(lambda: verify_reassembled(invalid))
    return {"missing_component": missing, "corrupt_component": corrupt, "wrong_chain": foreign,
            "resumed_read_identical": True, "incomplete_native_quorum": incomplete_quorum,
            "invalid_signature_with_valid_component_hashes": invalid_signature}


def measure(load, parent):
    start_wall, start_cpu = perf_counter_ns(), process_time_ns()
    value = load()
    decoded = perf_counter_ns()
    result = verify_certified(parent, value)
    return result, {"wall_ns": perf_counter_ns() - start_wall, "cpu_ns": process_time_ns() - start_cpu,
                    "retrieve_and_decode_ns": decoded - start_wall}


def run(directory, retained, repetitions=3):
    genesis = wallet.read_json(directory / "genesis.json")
    parent = StandardNativeLedger(genesis)
    require(parent.chain_id == retained["chain_id"], "benchmark requires an independently selected chain")
    rows = []
    checks = None
    for height in range(1, retained["height"] + 1):
        path = directory / "seals" / f"{height:08}"
        scope = components.anchor(parent)

        def load():
            return components.load(path, "seal", scope)["seal"]

        seal = load()
        legacy = LEGACY.encode(seal).encode("ascii")
        first_copy = (path / "manifest.json").stat().st_size + sum(p.stat().st_size for p in (path / "parts").glob("*.bin"))
        paired = {"component": [], "unbounded_json_reference": []}
        for repetition in range(repetitions):
            arms = [("component", load), ("unbounded_json_reference", lambda: json.loads(legacy))]
            if (height + repetition) % 2:
                arms.reverse()
            checks_after = []
            for mode, reader in arms:
                advanced, sample = measure(reader, parent)
                checks_after.append(checkpoint(advanced))
                paired[mode].append(sample)
            require(checks_after[0] == checks_after[1], "reference and components produced different certified states")
        rows.append({"height": height, "component_bytes": first_copy, "reference_json_bytes": len(legacy),
                     "component_reads": len(wallet.read_json(path / "manifest.json")["parts"]) + 1,
                     "samples": paired})
        if checks is None:
            checks = controls(path, parent, scope, seal)
        parent = advanced
    require(checkpoint(parent) == retained, "readback differs from retained checkpoint")
    return {"source": "identical certified proofs with native verification in both arms",
            "measurement_scope": "local archive reads against an in-memory unbounded JSON parse control",
            "repetitions_per_height": repetitions, "rows": rows, "controls": checks,
            "median_by_arm_ns": {mode: {metric: median(item[metric] for row in rows for item in row["samples"][mode])
                                         for metric in ("wall_ns", "cpu_ns", "retrieve_and_decode_ns")}
                                 for mode in ("component", "unbounded_json_reference")}}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--repetitions", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--trusted-checkpoint", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.directory, wallet.read_json(args.trusted_checkpoint), args.repetitions)
    # Wall-clock statistics can contain half-nanosecond medians. This is an
    # offline report, so it does not use the integer-only protocol encoding.
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
