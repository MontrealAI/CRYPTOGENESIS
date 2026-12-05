"""Measure reusable calibration across two exact engineering evidence revisions."""

from argparse import ArgumentParser
import gzip
import json
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from . import calibration_inheritance as inheritance, successor_observations as obs


ROOT = Path(__file__).resolve().parents[1]
METHODS = (Path(__file__), Path(inheritance.__file__), Path(obs.__file__))
SCOPE = "read-only engineering observations"


def timed(function):
    start, cpu = perf_counter_ns(), process_time_ns()
    result = function()
    return result, {"wall_ns": perf_counter_ns() - start, "cpu_ns": process_time_ns() - cpu}


def canonical_file(path, value):
    data = obs.canonical(value) + b"\n"
    with path.open("xb") as output:
        output.write(data)
    return obs.digest(data)


def read_catalogue(spec, phase):
    definitions = obs.parse(spec.read_bytes())
    if set(definitions) != {"initial", "successor"}:
        raise ValueError("expected the frozen two-phase source list")
    _, initial_pin = catalog_bytes(definitions["initial"], "initial", None)
    records = definitions[phase]
    source, pin = catalog_bytes(records, phase, initial_pin if phase == "successor" else None)
    return records, source, pin


def catalog_bytes(records, phase, parent):
    for record in records.values():
        path = record["path"]
        if (not path.startswith(("docs/evidence/omega-ascension/", "docs/evidence/state-transcendence/"))
                or ".." in Path(path).parts or not inheritance.valid_sha(record["sha256"])):
            raise ValueError("source outside the frozen engineering evidence scope")
    raw = obs.canonical({"schema": inheritance.CATALOG, "scope": SCOPE, "revision": phase,
                         "previous_catalog": parent, "sources": {k: v["sha256"] for k, v in records.items()}})
    return raw, obs.digest(raw)


def fetch(records):
    raw = {key: (ROOT / value["path"]).read_bytes() for key, value in records.items()}
    return raw


def freeze(spec, contract, destination):
    catalogs = {}
    for phase in ("initial", "successor"):
        records, raw, pin = read_catalogue(spec, phase)
        obs.documents(fetch(records), inheritance.catalogue(raw, pin)["sources"])
        catalogs[phase] = pin
    return canonical_file(destination, {"source_list": obs.digest(spec.read_bytes()),
                                       "contract": obs.digest(contract.read_bytes()), "catalogs": catalogs,
                                       "method_sha256": {path.name: obs.digest(path.read_bytes()) for path in METHODS}})


def requirements(raw, expected):
    cases = inheritance.admitted(raw, expected)["requirements"]
    if not 8 <= len(cases) <= 16 or len({case["id"] for case in cases}) != len(cases):
        raise ValueError("invalid independently selected task roster")
    for case in cases:
        if (set(case) != {"id", "phase", "check"} or case["phase"] not in {"initial", "successor"}
                or not isinstance(case["id"], str) or not isinstance(case["check"], dict)):
            raise ValueError("invalid claim task")
        query = case["check"]
        if query.get("op") == "equal":
            fields = {"op", "left", "right"}
        elif query.get("op") in {"literal", "present"}:
            fields = {"op", "left", "want"}
        else:
            raise ValueError("unsupported comparison")
        if set(query) != fields or (query["op"] == "present" and type(query["want"]) is not bool):
            raise ValueError("invalid observable comparison")
        for key in request([case]):
            if len(key) != 2 or not all(isinstance(value, str) for value in key):
                raise ValueError("invalid observable reference")
    return cases


def request(cases):
    return sorted({tuple(case["check"][field]) for case in cases for field in ("left", "right")
                   if field in case["check"]})


def decision(case, facts):
    check = case["check"]
    left = facts[tuple(check["left"])]
    if check["op"] == "present":
        return (left is not None) is check["want"]
    if check["op"] == "equal":
        right = facts[tuple(check["right"])]
    else:
        right = ["scalar", check["want"]]
    if left is None or right is None or left[0] != "scalar" or right[0] != "scalar":
        return None
    return obs.canonical(left[1]) == obs.canonical(right[1])


def direct(keys, raw, pins):
    names = {name for name, _ in keys}
    inputs = obs.documents({name: raw[name] for name in names}, {name: pins[name] for name in names})
    return {(name, pointer): obs.lookup(inputs[name], pointer) for name, pointer in keys}


def direct_wire(keys, raw):
    names = sorted({key[0] for key in keys})
    # Conventional reader can gzip a single jointly framed transfer and then retain its bytes.
    lengths = obs.canonical({name: len(raw[name]) for name in names}) + b"\n"
    return gzip.compress(lengths + b"".join(raw[name] for name in names), mtime=0, compresslevel=9)


def compare(cases, full_raw, full_pins, active, receipt, catalogue_bytes, catalogue_pin):
    keys = request(cases)
    snapshot_pin = obs.digest(receipt)
    packet, construct = timed(lambda: inheritance.response(keys, active, snapshot_pin))
    opened, verify = timed(lambda: inheritance.verify_response(packet, keys, receipt, snapshot_pin,
                                                                 catalogue_bytes, catalogue_pin))
    conventional, direct_check = timed(lambda: direct(keys, full_raw, full_pins))
    if obs.canonical(sorted(opened.items())) != obs.canonical(sorted(conventional.items())):
        raise ValueError("projected and full-source observations differ")
    verdicts = {case["id"]: decision(case, opened) for case in cases}
    if any(outcome is None for outcome in verdicts.values()):
        raise ValueError("a frozen claim is undecidable even with complete scoped evidence")
    direct_bytes = len(direct_wire(keys, full_raw))
    calibrated_bytes = len(gzip.compress(receipt + b"\n" + packet, mtime=0, compresslevel=9))
    return {"verdicts": verdicts, "request_sha256": obs.digest(obs.canonical(keys)), "source_count": len(full_pins),
            "views_identical": True, "cold_reply_bytes": {"whole_sources": direct_bytes, "proof_and_snapshot": calibrated_bytes},
            "construction": construct, "receiver_verification": verify, "direct_receiver_verification": direct_check}


def run(args):
    frozen = inheritance.admitted(args.freeze.read_bytes(), args.freeze_sha256)
    if (obs.digest(args.sources.read_bytes()) != frozen["source_list"]
            or obs.digest(args.contract.read_bytes()) != frozen["contract"]
            or any(obs.digest(path.read_bytes()) != frozen["method_sha256"][path.name] for path in METHODS)):
        raise ValueError("source perimeter or instrument changed after freeze")
    cases = requirements(args.cases.read_bytes(), args.cases_sha256)
    first, earlier_catalog, earlier_pin = read_catalogue(args.sources, "initial")
    second, later_catalog, later_pin = read_catalogue(args.sources, "successor")
    if frozen["catalogs"] != {"initial": earlier_pin, "successor": later_pin}:
        raise ValueError("derived catalogue differs from the freeze")

    initial_raw = fetch(first)
    (before, capability, _), initial_calibration = timed(
        lambda: inheritance.rollover(earlier_catalog, earlier_pin, initial_raw))
    retained, retain_cost = timed(lambda: {name: entry.retained() for name, entry in capability.items()})
    old = inheritance.snapshot(before, obs.digest(before))["sources"]
    changed = {name: record for name, record in second.items() if first.get(name, {}).get("sha256") != record["sha256"]}
    if not changed or len(changed) == len(second):
        raise ValueError("study must exercise changed and reusable sources")
    complete_raw, full_fetch = timed(lambda: fetch(second))
    (full_snapshot, _, full_work), full_calibration = timed(lambda: inheritance.rollover(
        later_catalog, later_pin, complete_raw, previous=before, previous_pin=obs.digest(before)))
    refreshed_raw, changed_fetch = timed(lambda: fetch(changed))
    restored, restore_cost = timed(lambda: {name: inheritance.Capability.restore(retained[name], name, old[name])
                                           for name in second if name not in changed})
    (reused_snapshot, active, reused_work), resumed_calibration = timed(lambda: inheritance.rollover(
        later_catalog, later_pin, refreshed_raw, previous=before, previous_pin=obs.digest(before), retained=restored))
    if full_snapshot != reused_snapshot:
        raise ValueError("successor calibration depends on whether the retained source was used")

    warm_raw = {**{name: initial_raw[name] for name in restored}, **refreshed_raw}
    later_pins = inheritance.catalogue(later_catalog, later_pin)["sources"]
    _, warm_check = timed(lambda: obs.documents(warm_raw, later_pins))
    initial_report = compare([case for case in cases if case["phase"] == "initial"], initial_raw,
                             inheritance.catalogue(earlier_catalog, earlier_pin)["sources"], capability,
                             before, earlier_catalog, earlier_pin)
    successor_report = compare([case for case in cases if case["phase"] == "successor"], complete_raw, later_pins,
                               active, reused_snapshot, later_catalog, later_pin)
    return canonical_file(args.output, {
        "schema": "sovereign.calibration-inheritance-study.v1", "freeze_sha256": args.freeze_sha256,
        "requirements_sha256": args.cases_sha256, "initial": initial_report, "successor": successor_report,
        "portable_snapshot": {"sha256": obs.digest(reused_snapshot),
                              "matches_full_recalibration": True, "snapshot": json.loads(reused_snapshot)},
        "costs": {"initial_calibration": initial_calibration, "retain": retain_cost,
                  "full_successor_fetch": full_fetch, "full_successor_calibration": full_calibration,
                  "incremental_successor_fetch": changed_fetch, "restore": restore_cost,
                  "incremental_successor_calibration": resumed_calibration,
                  "full_work": full_work, "incremental_work": reused_work,
                  "retained_index_bytes": sum(map(len, retained.values())),
                  "ordinary_warm_raw_bytes": sum(map(len, initial_raw.values())),
                  "ordinary_warm_changed_source_bytes": sum(map(len, refreshed_raw.values())),
                  "ordinary_warm_receiver_authentication": warm_check},
        "scope": "Published historical source snapshots. No independent production trust commissioning or spending.",
    })


def main():
    cli = ArgumentParser(description=__doc__)
    options = cli.add_subparsers(dest="action", required=True)
    seal, trial = options.add_parser("freeze"), options.add_parser("run")
    for parser in (seal, trial):
        for key in ("sources", "contract", "output"):
            parser.add_argument(f"--{key}", type=Path, required=True)
    trial.add_argument("--freeze", type=Path, required=True)
    trial.add_argument("--freeze-sha256", required=True)
    trial.add_argument("--cases", type=Path, required=True)
    trial.add_argument("--cases-sha256", required=True)
    args = cli.parse_args()
    print(freeze(args.sources, args.contract, args.output) if args.action == "freeze" else run(args))


if __name__ == "__main__":
    main()
