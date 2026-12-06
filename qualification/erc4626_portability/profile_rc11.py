"""Measure the stock and opt-in supervised RC.11 workers on the registered vault."""

from argparse import ArgumentParser
from collections import defaultdict
from contextlib import nullcontext
import cProfile
from importlib.util import find_spec
import json
from pathlib import Path
import platform
import pstats
from resource import RUSAGE_CHILDREN, RUSAGE_SELF, getrusage
import sys
from time import perf_counter_ns
from zipfile import ZipFile

from cryptogenesis import evolution_registry
from qualification import prague_supervised_broker
from sovereign_compute import prague_state_execution as issued

import qualify


RC11_SOURCE = "812eb31e81fd5c2fee133b46ed6efe4b5e5065ce"
RC11_WHEEL = "092d43d3a616392aa34ea7fe64121e994f8a44b82bb70fd15a882286ba4226e8"
FIELDS = ("case", "status", "logs", "quote", "state")


def verify_release_wheel(wheel):
    qualify.require(qualify.hash_file(wheel) == RC11_WHEEL, "RC.11 wheel digest differs")
    qualify.verify_installation(wheel)
    with ZipFile(wheel) as archive:
        for name in ("prague_supervised_broker", "prague_worker_supervisor"):
            origin = Path(find_spec(f"qualification.{name}").origin).resolve()
            qualify.require(origin.is_relative_to(Path(sys.prefix).resolve())
                            and origin.read_bytes() == archive.read(f"qualification/{name}.py"),
                            f"installed qualification {name} differs from the authenticated wheel")


def distribution(samples):
    values = sorted(samples)
    count = len(values)
    return {"count": count, "total_ns": sum(values), **{
        "p" + str(percent): values[(percent * count + 99) // 100 - 1]
        for percent in (50, 95, 99)
    }}


def resource_usage(before, after):
    return {
        "user_seconds": round(after.ru_utime - before.ru_utime, 6),
        "system_seconds": round(after.ru_stime - before.ru_stime, 6),
        "input_blocks": after.ru_inblock - before.ru_inblock,
        "output_blocks": after.ru_oublock - before.ru_oublock,
        "process_peak_rss_kib": after.ru_maxrss,
    }


def attribution(profiler):
    stats = pstats.Stats(profiler).stats
    ranked = sorted(stats.items(), key=lambda item: item[1][3], reverse=True)
    return [{"file": Path(path).name, "line": line, "function": name,
             "calls": count, "self_seconds": round(own, 6),
             "inclusive_seconds": round(cumulative, 6)}
            for (path, line, name), (_, count, own, cumulative, _) in ranked[:50]]


def matched_execution(current, reference):
    current_rows = json.loads((current / "native-public/report.json").read_bytes())["rows"]
    prior_rows = json.loads(reference.read_bytes())
    if "matched_effects" in prior_rows:
        prior_rows = prior_rows["matched_effects"]
    else:
        prior_rows = prior_rows["rows"]
    for current_row, prior_row in zip(current_rows, prior_rows, strict=True):
        qualify.require(all(current_row[field] == prior_row[field] for field in FIELDS),
                        "registered outcome differs from the reference")
    return len(current_rows)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("native", "replay"))
    parser.add_argument("--profile", choices=("stock", "supervised"), required=True)
    for name in ("compiled", "wheel", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--reference", type=Path,
                        help="registered producer receipt or stock replay of the same archive")
    parser.add_argument("--archive", type=Path, help="existing native producer output directory for replay")
    args = parser.parse_args()
    verify_release_wheel(args.wheel)
    audit = qualify.Audit(json.loads(args.compiled.read_bytes()))
    # Retain the historical fixture inputs and enroll the installed RC.11 source.
    audit.plan["native_source"] = RC11_SOURCE
    if args.mode == "replay" and args.archive is None:
        parser.error("--archive is required for exact-history replay")
    if args.reference is None and (args.mode == "native" or args.profile == "supervised"):
        parser.error("--reference is required for producer matching or supervised comparison")
    if args.mode == "replay":
        genesis = json.loads((args.archive / "native-public/genesis.json").read_bytes())
        source = evolution_registry.active(genesis, "evm")["source"]
        qualify.require(source == RC11_SOURCE, "native history enrolls a different release source")
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    profiler = cProfile.Profile()
    durations = defaultdict(list)
    stock = issued._exchange
    parent_before, child_before = getrusage(RUSAGE_SELF), getrusage(RUSAGE_CHILDREN)
    start = perf_counter_ns()
    supervisor_open_ns = 0
    manager = nullcontext(stock) if args.profile == "stock" else prague_supervised_broker.supervised(
        specification=issued.specification(), dependencies=issued.dependencies())
    with manager as active:
        supervisor_open_ns = perf_counter_ns() - start if args.profile == "supervised" else 0

        def measured(request, account_lookup, slot_lookup):
            tick = perf_counter_ns()
            try:
                return active(request, account_lookup, slot_lookup)
            finally:
                key = "read_only" if request["static"] else "transaction"
                durations[key].append(perf_counter_ns() - tick)

        issued._exchange = measured
        try:
            profiler.enable()
            if args.mode == "native":
                result = qualify.execute_native(audit, args.output)
            else:
                qualify.replay_native(audit, args.output, args.archive / "native-public",
                                      args.archive / "native-recipient-pin.json")
                result = json.loads((args.output / "native-keyless.json").read_bytes())
        finally:
            profiler.disable()
            issued._exchange = stock
    wall_ns = perf_counter_ns() - start
    if args.mode == "native":
        matched = matched_execution(args.output, args.reference)
    else:
        if args.reference is not None:
            prior = json.loads(args.reference.read_bytes())
            for key in ("head", "certificates", "receipts", "terminal"):
                qualify.require(result[key] == prior[key], f"same-archive replay differs in {key}")
        matched = result["receipts"]
    profiler.dump_stats(args.output / "timings.pstats")
    qualify.record(args.output / "profile.json", {
        "source": RC11_SOURCE, "wheel_sha256": RC11_WHEEL, "mode": args.mode,
        "launcher": args.profile, "compiled_sha256": qualify.hash_file(args.compiled),
        "protocol_sha256": qualify.hash_file(qualify.PLAN_PATH),
        "profile_specification": issued.specification(), "profile_dependencies": issued.dependencies(),
        "platform": platform.platform(), "python": platform.python_version(),
        "wall_ns_including_bootstrap_and_shutdown": wall_ns,
        "fixture_timed_ns": result["elapsed_ns"], "supervisor_open_ns": supervisor_open_ns,
        "prague_exchange": {key: distribution(values) for key, values in durations.items()},
        "parent": resource_usage(parent_before, getrusage(RUSAGE_SELF)),
        "children": resource_usage(child_before, getrusage(RUSAGE_CHILDREN)),
        "parent_profiler": attribution(profiler), "matched_receipts": matched,
        "scope": "Profiled local valueless run. Parent inclusive times overlap. "
                 "Broker intervals include worker startup, IPC and EVM work.",
    })
    print(args.mode, args.profile, matched, result["elapsed_ns"] / 1e9)


if __name__ == "__main__":
    main()
