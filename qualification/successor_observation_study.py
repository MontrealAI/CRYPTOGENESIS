"""Prospective paired acquisition study on pinned, nonfinancial engineering evidence."""

from argparse import ArgumentParser
from functools import cache
import gzip
from io import BytesIO
from itertools import combinations
import json
from pathlib import Path
import resource
from time import perf_counter_ns, process_time_ns

from . import successor_observations as obs


CAPS = (1024, 2048, 4096, 8192)
HERE = Path(__file__).resolve().parent
FILES = (Path(__file__), HERE / "successor_observations.py", HERE / "successor_observation_contract.json")
MAX_FRAME = 6 * obs.MAX_SOURCE_BYTES


def persist(path, value):
    raw = obs.canonical(value) + b"\n"
    with path.open("xb") as stream:
        stream.write(raw)
    return obs.digest(raw)


def timed(function, *args):
    start, cpu = perf_counter_ns(), process_time_ns()
    value = function(*args)
    return value, {"wall_ns": perf_counter_ns() - start, "cpu_ns": process_time_ns() - cpu}


def source_files(specification):
    catalog = obs.parse(specification.read_bytes())
    paths = {key: row["path"] for key, row in catalog.items()}
    if any(not name.startswith(("docs/evidence/omega-ascension/", "docs/evidence/state-transcendence/"))
           or ".." in Path(name).parts
           for name in paths.values()) or not 2 <= len(paths) <= 5:
        raise ValueError("study accepts only the pinned public engineering scope")
    raw = {key: (HERE.parent / path).read_bytes() for key, path in paths.items()}
    pins = {key: row["sha256"] for key, row in catalog.items()}
    obs.documents(raw, pins)
    return raw, pins


def freeze(specification, output):
    source_files(specification)
    return persist(output, {"sources_sha256": obs.digest(specification.read_bytes()),
                            "method_sha256": {file.name: obs.digest(file.read_bytes()) for file in FILES},
                            "caps": CAPS})


def requirement_keys(case, pins):
    if set(case) != {"id", "phase", "checks"} or not isinstance(case["id"], str) or case["phase"] not in (
        "initial", "successor",
    ) or not 1 <= len(case["checks"]) <= 8:
        raise ValueError("invalid independently selected requirement")
    for check in case["checks"]:
        fields = {"source", "pointer", "test", "want"}
        if set(check) != fields or check["test"] not in {"equals", "exists"}:
            raise ValueError("unsupported acceptance observation")
        if check["test"] == "exists" and type(check["want"]) is not bool:
            raise ValueError("presence requires a Boolean expectation")
    return obs.selectors(((check["source"], check["pointer"]) for check in case["checks"]), pins)


def decide(case, evidence):
    """Semantic acceptance comes only from opened observations, not transport quotes."""
    outcomes = []
    for check in case["checks"]:
        key = check["source"], check["pointer"]
        if key not in evidence:
            return None
        row = evidence[key]
        if check["test"] == "exists":
            outcomes.append((row is not None) is check["want"])
        elif row is None or row[0] != "scalar":
            # A field equality is not discharged by a missing field or structural summary.
            return None
        else:
            outcomes.append(obs.canonical(row[1]) == obs.canonical(check["want"]))
    return all(outcomes)


def subsets(items):
    for count in range(len(items) + 1):
        yield from combinations(items, count)


def direct(keys, raw, pins):
    names = {name for name, _ in keys}
    parsed = obs.documents({name: raw[name] for name in names}, {name: pins[name] for name in names})
    return {(name, pointer): obs.lookup(parsed[name], pointer) for name, pointer in keys}


def wire_message(names, raw, proof):
    bounds = obs.canonical({"sources": [[name, len(raw[name])] for name in names], "proof": proof})
    framed = len(bounds).to_bytes(4, "big") + bounds + b"".join(raw[name] for name in names)
    return gzip.compress(framed, compresslevel=9, mtime=0)


def decode(wire, keys, pins, receipt, pin):
    with gzip.GzipFile(fileobj=BytesIO(wire)) as stream:
        raw = stream.read(MAX_FRAME + 1)
    if len(raw) > MAX_FRAME or len(raw) < 4:
        raise ValueError("observation frame outside the study envelope")
    size = int.from_bytes(raw[:4], "big")
    header = obs.parse(raw[4:4 + size])
    if size + 4 > len(raw) or set(header) != {"sources", "proof"}:
        raise ValueError("malformed observation frame")
    cursor = 4 + size
    direct_sources = {}
    for name, count in header["sources"]:
        if name in direct_sources or type(count) is not int or count < 1 or cursor + count > len(raw):
            raise ValueError("invalid direct observation frame")
        direct_sources[name] = raw[cursor:cursor + count]
        cursor += count
    raw_keys = tuple(key for key in keys if key[0] in direct_sources)
    projected_keys = tuple(key for key in keys if key[0] not in direct_sources)
    if (cursor != len(raw) or set(direct_sources) != {key[0] for key in raw_keys}
            or bool(projected_keys) != bool(header["proof"])):
        raise ValueError("observation frame differs from its requested scope")
    output = direct(raw_keys, direct_sources, pins) if raw_keys else {}
    if projected_keys:
        output.update(obs.verify(header["proof"], projected_keys, receipt, pin))
    return output


def choose(experiment, quote, cap, construction):
    """Optimize the same static portfolio objective with and without reusable query unions."""
    if construction == "exhaustive":
        selections = ((frozenset().union(*(experiment[key] for key in ids)), ids) for ids in subsets(tuple(experiment)))
    else:
        states = {frozenset(): ()}
        for key, scopes in experiment.items():
            for prior, ids in list(states.items()):
                union = prior | scopes
                proposed = (*ids, key)
                incumbent = states.get(union)
                if incumbent is None or (-len(proposed), proposed) < (-len(incumbent), incumbent):
                    states[union] = proposed
        selections = states.items()
    best, considered = (0, 0, (), frozenset()), 0
    for keys, ids in selections:
        units = len(quote(tuple(sorted(keys))))
        considered += 1
        if units <= cap and (-len(ids), units, ids) < best[:3]:
            best = -len(ids), units, ids, keys
    return {"selected": list(best[2]), "keys": sorted(best[3]), "bytes": best[1], "states_considered": considered}


def measure_group(cases, raw, pins, index, receipt, pin):
    by_id = {case["id"]: case for case in cases}
    experiment = {key: frozenset(requirement_keys(case, pins)) for key, case in sorted(by_id.items())}
    exact = {key: decide(by_id[key], direct(keys, raw, pins)) for key, keys in experiment.items()}
    rows = []
    for cap in CAPS:
        for equipped in (False, True):
            for algorithm in ("exhaustive", "compiled"):
                @cache
                def quote(keys):
                    if not keys:
                        return b""
                    names = tuple(sorted({key[0] for key in keys}))
                    if not equipped:
                        return wire_message(names, raw, None)
                    alternatives = []
                    for direct_names in subsets(names):
                        requested = tuple(key for key in keys if key[0] not in direct_names)
                        proof = index.prove(requested) if requested else None
                        alternatives.append(wire_message(direct_names, raw, proof))
                    return min(alternatives, key=len)

                plan, construction = timed(choose, experiment, quote, cap, algorithm)
                wire = quote(tuple(plan["keys"]))
                opened, verification = timed(decode, wire, plan["keys"], pins, receipt, pin) if wire else ({}, {})
                answers = {key: decide(case, opened) if key in plan["selected"] else None for key, case in by_id.items()}
                errors = sum(value is not None and value is not exact[key] for key, value in answers.items())
                correct = sum(value is not None and value is exact[key] for key, value in answers.items())
                rows.append({"budget_bytes": cap, "inherited_observations": equipped, "planner": algorithm,
                             "answers": answers, "correct": correct, "errors": errors,
                             "false_acceptances": sum(value is True and exact[key] is not True for key, value in answers.items()),
                             "abstentions": len(cases) - correct - errors, "plan": plan,
                             "construction": construction, "quote_cache": quote.cache_info()._asdict(),
                             "verification": verification})
            left, right = rows[-2:]
            for field in ("selected", "keys", "bytes"):
                if left["plan"][field] != right["plan"][field]:
                    raise ValueError("compiled search differs from unrestricted exact enumeration")
    return {"exact_reference": exact, "rows": rows}


def run(specification, sealed, cases_path, case_sha, output):
    frozen = obs.parse(sealed.read_bytes())
    if (obs.digest(specification.read_bytes()) != frozen["sources_sha256"] or tuple(frozen["caps"]) != CAPS
            or any(obs.digest(file.read_bytes()) != frozen["method_sha256"][file.name] for file in FILES)):
        raise ValueError("method or scope changed after freeze")
    raw, pins = source_files(specification)
    cases_raw = cases_path.read_bytes()
    if obs.digest(cases_raw) != case_sha:
        raise ValueError("successor requirements changed after selection")
    cases = obs.parse(cases_raw)["requirements"]
    if len({case["id"] for case in cases}) != len(cases) or any(
        not 5 <= sum(case["phase"] == phase for case in cases) <= 9 for phase in ("initial", "successor")
    ):
        raise ValueError("invalid initial and successor case coverage")
    start = perf_counter_ns()
    index, build = timed(obs.Index.compile, raw, pins)
    receipt, check = timed(obs.calibrate, index, raw, pins)
    pin = obs.digest(receipt)
    phases = {phase: measure_group([case for case in cases if case["phase"] == phase], raw, pins, index, receipt, pin)
              for phase in ("initial", "successor")}
    full_wire, full_wire_cost = timed(wire_message, tuple(sorted(raw)), raw, None)
    retained_raw, retained_raw_cost = timed(obs.documents, raw, pins)
    keys = tuple(sorted(set().union(*(requirement_keys(case, pins) for case in cases))))
    _, retained_query_cost = timed(lambda: {key: obs.lookup(retained_raw[key[0]], key[1]) for key in keys})
    effects = {}
    for phase, outcomes in phases.items():
        effects[phase] = {}
        for cap in CAPS:
            pair = [row for row in outcomes["rows"] if row["budget_bytes"] == cap and row["planner"] == "exhaustive"]
            effects[phase][cap] = pair[1]["correct"] - pair[0]["correct"]
    errors = sum(row["errors"] for phase in phases.values() for row in phase["rows"])
    instrument_effect = not errors and all(any(value > 0 for value in phase.values()) for phase in effects.values())
    result = {"schema": "sovereign.successor-observation-study.v1", "requirements_sha256": case_sha,
              "freeze_sha256": obs.digest(sealed.read_bytes()), "phases": phases, "production_authority": False,
              "inherited_instrument_effect": {"coverage_delta_by_cap": effects, "scoped_acceptance": instrument_effect,
                                               "planner_superiority": False},
              "calibration": {"receipt_sha256": pin, "receipt": json.loads(receipt), "bytes": len(receipt),
                              "scoped_source_bytes": {name: len(data) for name, data in raw.items()},
                              "build": build, "independent_full_source_check": check},
              "warm_ordinary_reuse": {"full_catalogue_bytes": len(full_wire), "compression": full_wire_cost,
                                      "source_authentication": retained_raw_cost,
                                      "retained_query": retained_query_cost, "further_source_bytes": 0},
              "scope": {"administration": "shared project executor, separate requirement selector",
                        "assignment": "static complete-observation portfolios, exact over both admitted transports",
                        "warm_control": "an ordinary reviewer retaining all authenticated raw sources pays no further source transfer",
                        "unpriced": "developer and selector labor, electrical costs, external administration and production adoption",
                        "financial_or_launch_decision": False},
              "execution": {"wall_ns": perf_counter_ns() - start,
                            "process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    return persist(output, result)


def main():
    cli = ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    prep = commands.add_parser("freeze")
    study = commands.add_parser("run")
    study.add_argument("--freeze", type=Path, required=True)
    study.add_argument("--cases", type=Path, required=True)
    study.add_argument("--cases-sha256", required=True)
    for command in (prep, study):
        command.add_argument("--sources", type=Path, required=True)
        command.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    if args.action == "freeze":
        print(freeze(args.sources, args.output))
    else:
        print(run(args.sources, args.freeze, args.cases, args.cases_sha256, args.output))


if __name__ == "__main__":
    main()
