"""Run the prespecified instrument, inventor and AGI Jobs qualification."""

from argparse import ArgumentParser
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import resource
from secrets import randbits
from time import perf_counter_ns

from cryptogenesis.codec import canonical
from cryptogenesis.frontier_adapter import connect
from qualification.observation_frontier import cold, sources

from . import aggregate, disclosure, domains, evaluation, group, isolated, jobs_experiment

TARGET = {"schema_version": 1, "conditions": {"operation": "private-row-exact-interval-sum"}}
CONTRACT = isolated.HERE / "contract.json"


def _measure(call, *args, **kwargs):
    started = perf_counter_ns()
    result = call(*args, **kwargs)
    return result, perf_counter_ns() - started


def _write(output, name, data):
    (output / name).write_bytes(canonical(data))


def challenge_batches(count, seed, contract):
    fixed = [[0, 0], [0, 1], [count - 1, count], [0, count], [1, count]]
    rng = Random(seed)
    yield [[0, count]]
    yield fixed
    for index in range(contract["fresh_challenges"]["random_batches_per_domain"]):
        width = 1 + index % contract["fresh_challenges"]["maximum_queries_per_batch"]
        queries = set()
        while len(queries) < width:
            queries.add(tuple(sorted((rng.randrange(count + 1), rng.randrange(count + 1)))))
        yield [list(pair) for pair in sorted(queries)]


def transport(instrument, values, queries):
    expected = [sum(values[start:end]) for start, end in queries]
    rows = canonical(values)
    permission_anchor = sha256(rows).hexdigest()
    frames = {}
    for mode in ("shared", "paths", "table"):
        packet, produce_ns = _measure(instrument.issue, queries, mode)
        frames[mode] = (packet, produce_ns)
    measurements = {}
    for name, tag, zipped in (("shared", "shared", False), ("shared-gzip", "shared", True),
                              ("paths", "paths", False), ("paths-gzip", "paths", True),
                              ("commitment-table-gzip", "table", True)):
        packet, produce_ns = frames[tag]
        started = perf_counter_ns()
        raw = canonical(packet)
        wire = gzip.compress(raw, mtime=0) if zipped else raw
        encoded_ns = perf_counter_ns() - started
        fits = len(wire) <= aggregate.MAX_WIRE
        review_ns = None
        if fits:
            def review():
                return aggregate.verify(instrument.anchor, queries, aggregate.read_wire(wire, compressed=zipped))

            result, review_ns = _measure(review)
            if result != expected:
                raise ValueError(f"{name} disagrees with independent source evaluation")
        measurements[name] = {"bytes": len(wire), "accepted": fits,
                              "produce_ns": produce_ns + encoded_ns, "review_ns": review_ns}
    started = perf_counter_ns()
    plain = canonical({"queries": queries, "values": values})
    wire = gzip.compress(plain, mtime=0)
    produce_ns = perf_counter_ns() - started
    fits = len(wire) <= aggregate.MAX_WIRE
    review_ns = None
    if fits:
        started = perf_counter_ns()
        decoded = aggregate.read_wire(wire, compressed=True)
        if (canonical(decoded["queries"]) != canonical(queries)
                or aggregate.digest(decoded["values"]) != permission_anchor
                or [sum(decoded["values"][first:last]) for first, last in queries] != expected):
            raise ValueError("authorized complete table disagrees with the exact reference")
        review_ns = perf_counter_ns() - started
    measurements["complete-exact-table-gzip"] = {"bytes": len(wire), "accepted": fits,
            "produce_ns": produce_ns, "review_ns": review_ns, "requires_clear_rows": True}
    return {"queries": queries, "checks": measurements}, frames["shared"][0], expected


def adverse(instrument):
    anchor = instrument.anchor
    queries = [[0, 1], [1, anchor["count"]]]
    correct = instrument.issue(queries)
    controls = {}

    def reject(name, changed, *, packet_anchor=anchor, request=queries):
        try:
            aggregate.verify(packet_anchor, request, changed)
        except ValueError as exc:
            controls[name] = str(exc)
        else:
            raise ValueError(f"accepted adverse aggregate control: {name}")

    packet = deepcopy(correct)
    packet["claims"][0][0] += 1
    reject("changed-sum", packet)
    packet = deepcopy(correct)
    pocket = group.scalar(packet["claims"][0][1])
    packet["claims"][0][1] = group.encode_scalar((pocket + 1) % group.ORDER).hex()
    reject("changed-opening", packet)
    packet["claims"][0][1] = group.encode_scalar(group.ORDER).hex()
    reject("noncanonical-scalar", packet)
    packet = deepcopy(correct)
    packet["proof"]["proof"].pop()
    reject("omitted-path-node", packet)
    packet = deepcopy(correct)
    packet["proof"]["proof"].append(packet["proof"]["proof"][0])
    reject("extra-path-node", packet)
    packet = deepcopy(correct)
    packet["rows"] = [7]
    reject("unexpected-clear-row", packet)
    reject("request-substitution", correct, request=list(reversed(queries)))
    packet = instrument.issue(queries, "table")
    packet["proof"].pop()
    reject("incomplete-commitment-table", packet)
    wrong_anchor = deepcopy(anchor)
    wrong_anchor["prefixes"]["root"] = "0" * 64
    packet = instrument.issue(queries, "table")
    packet["anchor_sha256"] = aggregate.digest(wrong_anchor)
    reject("inconsistent-prefix-recurrence", packet, packet_anchor=wrong_anchor)
    reject("unapproved-anchor", correct, packet_anchor=wrong_anchor)
    return controls


def domain_experiment(domain, program, mode, seed, contract, output):
    if mode != "shared":
        raise ValueError("retained shared-prefix method has wrong scope")
    (enrolled_values, source_report), source_ns = _measure(domains.project, domain, program)
    (reference_values, reference_report), reference_ns = _measure(domains.exact, domain)
    if enrolled_values != reference_values:
        raise ValueError("invented program disagrees on original sources")
    blinds = [group.blind() for _ in enrolled_values]
    scope = domains.scope(domain, program)
    instrument, index_ns = _measure(aggregate.Instrument, scope, enrolled_values, blinds)
    enrollment = isolated.cold_enroll(domain, program, blinds)
    if enrollment["anchor"] != instrument.anchor:
        raise ValueError("cold source replay failed independent enrollment")
    omissions = [isolated.cold_enroll(domain, program, blinds, name) for name in
                 (cold.DATA[domain][0], cold.DATA[domain][1])]
    batches = []
    for i, queries in enumerate(challenge_batches(instrument.anchor["count"], seed, contract)):
        measured, packet, expected = transport(instrument, reference_values, queries)
        if i == 0:
            sample = packet, queries, expected
        if i in (0, 1, contract["fresh_challenges"]["random_batches_per_domain"] + 1):
            result, duration = isolated.detached(instrument.anchor, queries, packet)
            if result != expected:
                raise ValueError("detached process did not agree with independent source replay")
            measured["separate_process_wall_ns"] = duration
        batches.append(measured)
    rejected = adverse(instrument)
    proof, queries, expected = sample
    package = output / domain
    package.mkdir(mode=0o700)
    _write(package, "anchor.json", instrument.anchor)
    _write(package, "request.json", queries)
    _write(package, "packet.json", proof)
    allowed = {method: sum(batch["checks"][method]["accepted"] for batch in batches)
               for method in batches[0]["checks"]}
    return {"program": program, "anchor": instrument.anchor,
            "source": source_report, "exact_source": reference_report,
            "source_wall_ns": source_ns, "exact_source_wall_ns": reference_ns, "index_wall_ns": index_ns,
            "enrollment": enrollment, "omissions": omissions, "batches": batches, "accepted": allowed,
            "adverse": rejected, "sample": {"queries": queries, "exact_results": expected}}, (instrument.anchor, *sample)


def opposite_worlds():
    """Fresh controlled tasks with identical disclosed summaries and distinct exact answers."""
    pairs = {
        "undisclosed-middle-balance": ([[20, 15, 18, 20], [20, 23, 19, 20]], [[0, 3]],
            lambda balances: ({"first": balances[0], "last": balances[-1], "records": len(balances)},
              [abs(next_value - value) for value, next_value in zip(balances, balances[1:])])),
        "undisclosed-proof-partition-order": ([["paper1", "paper1", "machine", "machine", "machine", "paper1", "machine", "machine"],
            ["paper1", "machine", "machine", "machine", "paper1", "paper1", "machine", "machine"]], [[0, 4]],
            lambda parts: ({"records": len(parts), "paper1": parts.count("paper1")},
              [int(part == "paper1") for part in parts])),
    }
    checked = {}
    for name, (worlds, queries, source) in pairs.items():
        public = []
        results = []
        for world in worlds:
            summary, values = source(world)
            public.append(summary)
            scope = {"source_sha256": aggregate.digest(summary), "program_sha256": aggregate.digest(name), "domain": name}
            blinds = [group.blind() for _ in values]
            instrument = aggregate.Instrument(scope, values, blinds)
            approved = aggregate.independently_enroll(scope, values, blinds)
            disclosure.enroll(approved, queries)
            answer, _ = isolated.detached(approved, queries, instrument.issue(queries))
            if answer != [sum(values[start:end]) for start, end in queries]:
                raise ValueError("detached sufficiency control returned a wrong result")
            results.append(answer)
        if public[0] != public[1] or results[0] == results[1]:
            raise ValueError("control failed to establish a paired information limit")
        checked[name] = {"common_summary": public[0], "detached_results": results}
    return checked


def run(frontier_source, jobs_source, output, seed):
    started = perf_counter_ns()
    contract = json.loads(CONTRACT.read_bytes())
    if (contract["wire_limit_bytes"] != aggregate.MAX_WIRE
            or contract["constructor_candidate_budget"] != evaluation.constructor.CANDIDATES
            or contract["constructor_node_limit"] != evaluation.constructor.NODES):
        raise ValueError("experimental limits disagree with the frozen contract")
    frontier = connect(frontier_source)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    evolved = evaluation.evolve(seed)
    history, (history_anchor, history_packet, history_queries, history_expected) = domain_experiment(
        "history", evolved["original_source_programs"]["history"]["program"], "shared", seed + 500, contract, output)
    citation_path = isolated.HERE / "aggregate.py"
    citation = {"path": str(citation_path.relative_to(sources.ROOT)),
                "sha256": sha256(citation_path.read_bytes()).hexdigest()}
    receipt = aggregate.digest(history)
    retained_id = frontier.retention.store(output / "flywheel", {
        "instrument": citation,
        "applicability": {**TARGET, "assumptions": ["An independent source reviewer enrolls every scalar row."],
                          "uncertainty": "Authorized additive measurements over an enrolled sequence only.",
                          "failures": []},
        "generative_operator": {"language": "CommittedPrefixSum", "program": {"mode": "shared"}},
        "provenance": frontier.provenance(), "verification": {"status": "verified-in-scope", "receipt_sha256": receipt},
        "costs": {"construct_ns": history["index_wall_ns"]}, "exposure": [], "supersedes": [],
    })
    matches = frontier.retention.retrieve(output / "flywheel", TARGET, sources.ROOT)
    retained, = [item["record"] for item in matches["records"] if item["id"] == retained_id]
    proof, _ = domain_experiment("proof", evolved["original_source_programs"]["proof"]["program"],
        retained["generative_operator"]["program"]["mode"], seed + 600, contract, output)
    findings = {"history": history, "proof": proof}
    contract_sha = sha256(CONTRACT.read_bytes()).hexdigest()
    specs = [{"id": name, "priority": 1, "dependencies": {"anchor": aggregate.digest(result["anchor"]),
              "contract": contract_sha, "instrument": citation["sha256"]}, "spec": {"domain": name}}
             for name, result in findings.items()]

    def qualify(spec):
        result = findings[spec["domain"]]
        return {"accepted": (len(result["adverse"]) == 10 and len(result["omissions"]) == 2
                             and result["accepted"]["shared"] == len(result["batches"]))}

    index = frontier.evidence_index("original-verification-instruments")
    selection = frontier.successor_select(index, specs, len(specs), qualify)
    if selection["unresolved"] or any(not route["accepted"] for route in selection["outcomes"]):
        raise ValueError("HARNESS left a domain unqualified")
    pairs = opposite_worlds()
    job = jobs_experiment.exercise(jobs_source, output / "jobs", history_anchor,
                                   history_queries, history_packet, history_expected)
    graph = frontier.graph({
        "objective": "Verify original bounded computations under scoped disclosure",
        "workshop": {"uncertainty": "Do anchored additive openings resolve scoped questions under the same budget?",
                     "routes": contract["alternatives"], "sources": [{"title": name} for name in findings],
                     "case_ids": list(findings)},
        "artifacts": {"instrument": citation, "history": {"sha256": aggregate.digest(history["anchor"])},
                      "proof": {"sha256": aggregate.digest(proof["anchor"])},
                      "jobs": {"sha256": job["external_pins"]["job_sha"]}},
        "verification": {"checks": [{"passed": True} for _ in specs]},
        "spec": {"inherited_capability": retained_id},
    }, {"status": "internally-verified"}, [])
    summary = {"schema": "cryptogenesis.verification-lab.qualification.v1", "seed": str(seed),
               "parent": contract["parent"], "contract_sha256": contract_sha, "findings": findings,
               "paired_information_limits": pairs, "constructor": evolved, "jobs": job,
               "frontier": frontier.provenance(), "retained_capability": retained_id, "graph": graph,
               "harness_outcomes": selection["outcomes"], "external_reviewer_organizations": 0,
               "wall_ns": perf_counter_ns() - started,
               "controller_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               "child_peak_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}
    (output / "qualification.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return summary


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--frontier-source", required=True, type=Path)
    parser.add_argument("--jobs-source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    run(args.frontier_source, args.jobs_source, args.output, randbits(64) if args.seed is None else args.seed)
    print(args.output / "qualification.json")


if __name__ == "__main__":
    main()
