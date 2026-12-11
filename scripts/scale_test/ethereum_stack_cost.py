"""Reconcile a pinned, already replayed Lighthouse/Reth TEST packet by client role.

Usage: python scripts/scale_test/ethereum_stack_cost.py ALIGNED.zip --sha256 HEX
This attributes sampled resources. It does not run consensus or estimate the
marginal cost of adding a signer, which requires another matched run.
"""

from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
from math import isclose, isfinite
from zipfile import ZipFile


PINS = {
    "lighthouse": "30e1f47460a737f39ff857f3850188f1fa50f0d7dfc6ee15ac1acbb366bb9392",
    "reth": "b4fe603d8395d5bd9f9f59285770b3a0aee86d9f8f20450eb000ccc1bfd2c794",
}


def split(samples, first, last, stacks, signers):
    """Keep simultaneous PSS components at the same peak, never add separate maxima."""
    if min(stacks, signers) < 1 or first >= last:
        raise ValueError("invalid steady boundaries or topology")
    stack = [f"{prefix}-{n}" for n in range(stacks) for prefix in ("bn", "el")]
    clients = [f"vc-{n}" for n in range(signers)]
    names = stack + clients
    frames = []
    for sample in samples:
        heads = sample["beacon"]
        slots = [int(node["head_slot"]) for node in heads]
        if not any(first <= slot <= last for slot in slots):
            continue
        if (len(heads) != stacks or {node["node"] for node in heads} != set(range(stacks))
                or any(node["syncing"] for node in heads) or set(slots) != {first + len(frames)}):
            raise ValueError("missing, unsynchronized or divergent steady slot")
        current = sample["process_resources"]
        if set(current) != set(names) or len({row["pid"] for row in current.values()}) != len(names):
            raise ValueError("incomplete or duplicate client roster")
        for name in names:
            row = current[name]
            for key in ("pss_kib", "cpu_s", "write_bytes"):
                if type(row[key]) not in (float, int) or not isfinite(row[key]) or row[key] < 0:
                    raise ValueError("invalid process measurement")
            if frames:
                previous = frames[-1][name]
                if (previous["pid"] != row["pid"] or row["cpu_s"] < previous["cpu_s"]
                        or row["write_bytes"] < previous["write_bytes"]):
                    raise ValueError("steady client restarted or counter regressed")
        frames.append(current)
    if len(frames) != last - first + 1:
        raise ValueError("steady interval was not fully observed")
    peak = max(range(len(frames)), key=lambda i: sum(r["pss_kib"] for r in frames[i].values()))

    def group(members):
        def delta(key):
            return sum(frames[-1][m][key] - frames[0][m][key] for m in members)

        return {"processes": len(members), "pss_kib_at_combined_peak": sum(frames[peak][m]["pss_kib"] for m in members),
                "cpu_seconds": round(delta("cpu_s"), 6), "sampled_write_bytes_delta": delta("write_bytes")}

    return {"start_slot": first, "end_slot": last, "combined_peak_slot": first + peak,
            "beacon_and_execution": group(stack), "validator_clients": group(clients), "all_clients": group(names)}


def audit(path, expected):
    with open(path, "rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("unexpected control archive")
        with ZipFile(stream) as packet:
            if len(packet.namelist()) != len(set(packet.namelist())):
                raise ValueError("ambiguous control archive")
            binaries = {name: digest for digest, name in
                        (line.split() for line in packet.read("binary-sha256.txt").decode().splitlines())}
            if any(binaries.get(name) != digest for name, digest in PINS.items()):
                raise ValueError("different Lighthouse or Reth pin")
            plan = packet.read("fault-plan.json")
            parameters = json.loads(plan)
            report = json.loads(packet.read("evaluation.json"))
            if sha256(plan).hexdigest() != report["plan_sha256"]:
                raise ValueError("different fault plan")
            window = report["resources"]["steady"]
            stacks, signers = parameters["beacon_execution_pairs"], parameters["signers"]
            if (len(window["start_slots"]) != stacks or len(set(window["start_slots"])) != 1
                    or len(window["end_slots"]) != stacks or len(set(window["end_slots"])) != 1
                    or window["signer_identities_active"] != signers
                    or report["duties"]["included_attester_duties"] != signers):
                raise ValueError("steady topology or duty count mismatch")
            with packet.open("public-slot-observations.jsonl") as samples:
                costs = split(map(json.loads, samples), window["start_slots"][0], window["end_slots"][0],
                              stacks, signers)
            if (costs["all_clients"]["pss_kib_at_combined_peak"] != window["peak_pss_kib"]
                    or not isclose(costs["all_clients"]["cpu_seconds"], window["child_cpu_s"], abs_tol=1e-6)):
                raise ValueError("sampled costs differ from steady summary")
    return {"scope": "steady TEST client attribution only, no marginal or comparative inference",
            "archive_sha256": expected, "reported_binary_pins": PINS, "steady": costs,
            "steady_host_loopback_rx_bytes": window["loopback_rx_bytes"]}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("packet")
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.packet, args.sha256), sort_keys=True, indent=2))
