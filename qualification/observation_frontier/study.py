"""Qualify two source adapters against exact offline and detached alternatives."""

from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
import gzip
import json
from pathlib import Path
import resource
import secrets
import shutil
from tempfile import TemporaryDirectory, TemporaryFile
from time import perf_counter_ns, process_time_ns

from cryptogenesis import codec
from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import retain
from cryptogenesis.sovereign_pq import Sandbox, export_network_filter

from . import challenge, index, measurements as proposed_measurements, review, sources

HERE = Path(__file__).resolve().parent
WIRE_LIMIT = 65536
CAPABILITY = {"schema_version": 1, "conditions": {"operation": "reviewed-exact-prefix-disclosure"}}
WORKER = '''
from pathlib import Path
from cryptogenesis.codec import loads, canonical
from qualification.observation_frontier.review import verify

assert not Path("/workspace").exists()
assert sorted(item.name for item in Path(".").iterdir()) == ["cryptogenesis", "qualification", "request.json"]
value = loads(Path("request.json").read_bytes())
results = [verify(value["root"], pair["request"], pair["packet"]) for pair in value["batches"]]
print(canonical(results).decode("ascii"))
'''


def meter(action, *args, **kwargs):
    wall, cpu = perf_counter_ns(), process_time_ns()
    result = action(*args, **kwargs)
    return result, {"wall_ns": perf_counter_ns() - wall, "cpu_ns": process_time_ns() - cpu}


def fingerprint(raw):
    return sha256(raw).hexdigest()


def compressed(data):
    return len(gzip.compress(data, compresslevel=9, mtime=0))


def controls(artifact, requested, packet):
    omitted = deepcopy(packet)
    omitted["leaves"].pop(len(omitted["leaves"]) // 2)
    edited = deepcopy(packet)
    edited["leaves"][0][3] = None
    extra = deepcopy(packet)
    extra["proof"].append(None)
    moved = deepcopy(packet)
    moved["leaves"][0][0] += 1
    wrong = deepcopy(packet)
    wrong["pin"]["root"] = "0" * 64
    narrower = artifact.disclose([packet["leaves"][1][1]], "shared")
    narrower["prefixes"] = [requested[0]]
    cases = {"omitted-interior-row": omitted, "changed-value": edited, "trailing-proof-data": extra,
             "wrong-index": moved, "untrusted-root": wrong, "authentic-but-incomplete-range": narrower}
    rejected = {}
    for name, fixture in cases.items():
        try:
            review.verify(artifact.pin, requested, fixture)
        except ValueError as error:
            rejected[name] = str(error)
        else:
            raise ValueError(f"unsound detached acceptance for {name}")
    single = [artifact.keys[len(artifact.keys) // 2]]
    narrow = artifact.disclose(single)
    for name in ("unrequested-value-disclosed", "requested-value-suppressed", "boundary-commitment-changed"):
        candidate = deepcopy(narrow)
        targeted = next(row for row in candidate["leaves"] if row[2] == (name == "requested-value-suppressed"))
        if name == "boundary-commitment-changed":
            targeted[3] = "0" * 64
        else:
            targeted[2] = not targeted[2]
        try:
            review.verify(artifact.pin, single, candidate)
        except ValueError as error:
            rejected[name] = str(error)
        else:
            raise ValueError(f"unsound detached acceptance for {name}")
    return rejected


def detached(pin, pairs):
    with TemporaryDirectory(prefix="detached-observation-") as folder, TemporaryFile() as policy:
        root = Path(folder)
        (root / "cryptogenesis").mkdir()
        shutil.copyfile(Path(codec.__file__), root / "cryptogenesis/codec.py")
        target = root / "qualification/observation_frontier"
        target.mkdir(parents=True)
        for name in ("index.py", "review.py"):
            shutil.copyfile(HERE / name, target / name)
        request = {"root": pin, "batches": pairs}
        # Each isolated invocation carries the reviewed packet, its own request
        # and the enrolled root. The exact table, oracle and source are absent.
        serialized = index.encode(request)
        (root / "request.json").write_bytes(serialized)
        export_network_filter(policy.fileno())
        sandbox = Sandbox(root, policy, read_only_workspace=True)
        sandbox.probe()
        stdout = sandbox.run(".", ["python3", "-B", "-c", WORKER], timeout=30)
        return codec.loads(stdout)


def exercise(kind, seed, reuse_mode=None):
    producer = sources.SOURCES[kind]
    (data, prod), source_cost = meter(producer)
    (reference, ref), ref_cost = meter(producer, reference=True)
    artifact, construct = meter(index.Index, data, sources.SCOPE[kind])
    exact_root, root_cost = meter(challenge.root_for_exact, reference)
    if exact_root != artifact.pin["root"] or artifact.pin["count"] != len(reference):
        raise ValueError("a detached root must be independently reproduced")

    expected, pairs, rows, measurements = [], [], [], []
    static = index.encode({"pin": artifact.pin, "records": reference})
    # A compressed complete exact table is an ordinary alternative under the
    # same enrolled trust anchor. Verify it as an artifact before comparing it.
    decoded = codec.loads(gzip.decompress(gzip.compress(static, compresslevel=9, mtime=0)))
    if decoded["pin"] != artifact.pin or challenge.root_for_exact(decoded["records"]) != exact_root:
        raise ValueError("conventional full-table artifact differs from the enrolled root")
    for requested in challenge.batches(kind, reference, seed):
        exact, exact_cost = meter(challenge.exact, reference, requested)
        expected.append(exact)
        request_size = len(index.encode(requested))
        sizes = {"request_raw": request_size, "source_materialized": prod["source_bytes"] + request_size,
                 "exact_table_raw": len(static) + request_size, "exact_table_gzip": compressed(static) + request_size}
        timing = {"exact_query": exact_cost}
        for mode in ("paths", "shared"):
            packet, timing[mode + "_construction"] = meter(artifact.disclose, requested, mode)
            answer, timing[mode + "_review"] = meter(review.verify, artifact.pin, requested, packet)
            if answer != exact:
                raise ValueError("detached answer differs from conventional exact replay")
            raw = index.encode(packet)
            sizes[mode + "_raw"] = len(raw) + request_size
            sizes[mode + "_gzip"] = compressed(raw) + request_size
            if mode == (reuse_mode or "shared"):
                pairs.append({"request": requested, "packet": packet})
        rows.append({"request": requested, "answer_sha256": fingerprint(index.encode(exact)), "wire_bytes": sizes,
                     "result_rows": sum(map(len, exact.values())), "empty_queries": sum(not x for x in exact.values()),
                     "boundary_values_withheld": sum(not row[2] for row in packet["leaves"])})
        measurements.append(timing)
    # One invocation per batch keeps file and response limits aligned with a
    # detached operator. Select alternate large and small batches for isolation.
    checks = sorted({0, len(pairs) // 2, len(pairs) - 1})
    _, detached_cost = meter(_assert_detached, artifact.pin, pairs, expected, checks)
    requested = ["prefix/"] if kind == "history" else ["statement/"]
    rejected = controls(artifact, requested, artifact.disclose(requested))
    complete_request = sorted({key.rsplit("/", 1)[0] + "/" for key in reference}) if kind == "history" else requested
    observations, new_cost = meter(
        proposed_measurements.observe, kind,
        review.verify(artifact.pin, complete_request, artifact.disclose(complete_request)),
        challenge.exact(reference, complete_request),
    )
    within = {key: sum(row["wire_bytes"][key] <= WIRE_LIMIT for row in rows)
              for key in rows[0]["wire_bytes"] if key != "request_raw"}
    report = {"domain": kind, "scope": artifact.pin, "source": prod, "reference": ref, "batches": rows,
              "matched_capacity": within, "detached_checks": checks, "rejected": rejected,
              "model_proposed_observations": observations,
              "cost": {"source": source_cost, "reference": ref_cost, "construct_index": construct,
                       "exact_root": root_cost, "sandbox_verification": detached_cost,
                       "secondary_observations": new_cost, "queries": measurements}}
    return report, {"answers": expected, "shared_packets": pairs}


def _assert_detached(pin, packets, expected, slots):
    for i in slots:
        if detached(pin, [packets[i]]) != [expected[i]]:
            raise ValueError("separately isolated detached replay disagreed")


def run(frontier_source, output, seed=None):
    start = perf_counter_ns()
    seed = secrets.randbits(64) if seed is None else seed
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    frontier = connect(frontier_source)
    citation = {"path": str((HERE / "index.py").relative_to(sources.ROOT)),
                "sha256": fingerprint((HERE / "index.py").read_bytes())}
    contract_sha = fingerprint((HERE / "contract.json").read_bytes())
    history, history_raw = exercise("history", seed)
    pins = {"contract": contract_sha, "producer": citation["sha256"], "history": history["scope"]["root"]}
    receipt = retain(output / "receipts", {"domain": "history", "scope": history["scope"],
                                          "checks": history["rejected"], "outputs": history["matched_capacity"],
                                          "dependencies": pins})
    store_id = frontier.retention.store(output / "flywheel", {
        "instrument": citation,
        "applicability": {
            **CAPABILITY, "assumptions": ["Root independently recomputed from every authorized source row."],
            "uncertainty": "Membership and completeness within an exact reviewed corpus only.", "failures": [],
        },
        "generative_operator": {"language": "AuthenticatedInterval", "program": {"mode": "shared"}},
        "provenance": frontier.provenance(), "verification": {"status": "verified-in-scope", "receipt_sha256": receipt},
        "costs": history["cost"]["construct_index"], "exposure": [], "supersedes": [],
    })
    match = frontier.retention.retrieve(output / "flywheel", CAPABILITY, sources.ROOT)
    retained, = [item["record"] for item in match["records"] if item["id"] == store_id]
    proof, proof_raw = exercise("proof", seed, retained["generative_operator"]["program"]["mode"])
    specifications = [
        {"id": item["domain"], "priority": 1, "dependencies": {"root": item["scope"]["root"], **pins},
         "spec": {"domain": item["domain"]}} for item in (history, proof)
    ]
    results = {item["domain"]: item for item in (history, proof)}
    index_of_evidence = frontier.evidence_index("independently-reviewed-public-observations")
    verified = frontier.successor_select(index_of_evidence, specifications, len(specifications),
                                        lambda spec: {"accepted": len(results[spec["domain"]]["rejected"]) == 9})
    if verified["unresolved"] or any(not item["accepted"] for item in verified["outcomes"]):
        raise ValueError("candidate observations have unfinished independent checks")
    graph = frontier.graph({
        "objective": "Produce independently verifiable observations from exact public sources",
        "workshop": {"uncertainty": "Can complete observations travel without their underlying archive?",
                     "routes": ["direct source replay", "conventional paths", "shared paths"],
                     "sources": [{"title": name} for name in sources.SOURCES],
                     "case_ids": ["history", "proof"]},
        "artifacts": {"instrument": citation, "history-root": {"sha256": history["scope"]["root"]},
                      "proof-root": {"sha256": proof["scope"]["root"]}},
        "verification": {"checks": [{"passed": True}, {"passed": True}]},
        "spec": {"inherited_capability": store_id},
    }, {"status": "internally-verified"}, [])
    summary = {"schema": "cryptogenesis.observation-frontier.study.v1", "seed": str(seed),
               "new_wire_ceiling": WIRE_LIMIT, "contract_sha256": contract_sha, "history": history,
               "proof": proof, "graph": graph, "provenance": frontier.provenance(), "history_receipt": receipt,
               "retained_capability": store_id, "research_authority": "offline-advisory",
               "recursive_self_improvement_established": False,
               "whole_wall_ns": perf_counter_ns() - start,
               "child_peak_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
               "own_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    raw = {"history": history_raw, "proof": proof_raw}
    (output / "replay.json").write_text(json.dumps(raw, sort_keys=True, separators=(",", ":")) + "\n")
    (output / "qualification.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return summary


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--frontier-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    run(args.frontier_source, args.output, args.seed)
    print(args.output / "qualification.json")


if __name__ == "__main__":
    main()
