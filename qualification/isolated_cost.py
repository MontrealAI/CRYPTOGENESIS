"""Compare isolated execution shapes on identical public contract inputs."""

from argparse import ArgumentParser
from pathlib import Path
from resource import RUSAGE_CHILDREN, RUSAGE_SELF, getrusage
from statistics import median
from subprocess import DEVNULL, PIPE, Popen, TimeoutExpired
import sys
from time import perf_counter_ns

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.wallet import write_json
from sovereign_compute import assets, isolated_vm


ROUNDS = 3
UNIQUE = 8
ARM = ("fresh", "exact-memo", "persistent", "persistent-cold-compile", "batch-per-client")
PLAN = {"scope": "public benign multi-asset reference, local Linux CPU",
        "attempts": ROUNDS, "distinct_requests": UNIQUE, "requests_per_run": UNIQUE * 2,
        "workload": "define, issue and transfer across three exact portable pre-states", "arms": list(ARM),
        "observation": "every accepted effect, storage change and instruction charge must match",
        "start": "every measured arm starts cold, including persistent process creation",
        "limit": "the persistent worker and per-client batch share trust across calls in this lab only"}


def _request(args, operation, words):
    contract = {"module": assets.module(), "code": assets.CODE, "epoch": 1, "balance": 0,
                "owner": 1, "words": words}
    arguments = ({"1": contract}, 1, 1, operation, args, assets.FUEL, "11", {})
    frame = {"kind": "execute", "contracts": {"1": canonical(contract).decode("ascii")}, "identity": 1,
             "caller": 1, "operation": operation, "args": list(args), "fuel": assets.FUEL, "payable": "11",
             "dependencies": [], "readonly": False, "strict": True}
    return arguments, frame


def _corpus():
    entries = []
    for lot in (1, 2, 3):
        define = _request((lot, 1, 1000), 1, {})
        defined = isolated_vm._request(canonical(define[1]))
        mint = _request((lot, 1, 100), 2, loads(defined["words"]["1"]))
        minted = isolated_vm._request(canonical(mint[1]))
        transfer = _request((lot, 2, 25), 3, loads(minted["words"]["1"]))
        entries.extend((define, mint, transfer))
    return entries[:UNIQUE] * 2


def _worker(frames, *, cold, batch):
    entry = Path(__file__).with_name("isolated_cost_worker.py")
    command = [sys.executable, "-I", "-B", str(entry)]
    with Popen(command, stdin=PIPE, stdout=PIPE, stderr=DEVNULL, close_fds=True, env={"LANG": "C"}) as child:
        requests = [frames] if batch else [[frame] for frame in frames]
        data = b"".join(canonical({"calls": group, "cold_compile": cold}) + b"\n" for group in requests)
        try:
            output, _ = child.communicate(data, timeout=12)
        except TimeoutExpired:
            child.kill()
            child.communicate()
            raise
        ready, *rows = output.splitlines()
        if child.returncode != 0 or ready != b"ready" or len(rows) != len(requests):
            raise RuntimeError("isolated comparator did not finish")
        return [loads(record) for row in rows for record in loads(row)]


def _cpu():
    records = [getrusage(which) for which in (RUSAGE_SELF, RUSAGE_CHILDREN)]
    return round(1_000_000_000 * sum(record.ru_utime + record.ru_stime for record in records))


def _control(arm, entries):
    frames = [item[1] for item in entries]
    if arm == "fresh":
        return [isolated_vm._request(canonical(frame)) for frame in frames]
    if arm == "exact-memo":
        old, isolated_vm._EFFECTS = isolated_vm._EFFECTS, isolated_vm._EffectMemo()
        try:
            result = [isolated_vm.execute(*args, strict=True) for args, _ in entries]
        finally:
            isolated_vm._EFFECTS = old
        for effect in result:
            effect["words"] = {key: canonical(words).decode("ascii") for key, words in effect["words"].items()}
        return result
    return _worker(frames, cold=arm == "persistent-cold-compile", batch=arm == "batch-per-client")


def run():
    entries = _corpus()
    result, sample = None, {arm: [] for arm in ARM}
    for trial in range(ROUNDS):
        for arm in ARM[trial:] + ARM[:trial]:
            cpu, wall = _cpu(), perf_counter_ns()
            observed = _control(arm, entries)
            sample[arm].append({"wall_ns": perf_counter_ns() - wall, "cpu_ns": _cpu() - cpu})
            if any(effect["status"] != "committed" for effect in observed):
                raise ValueError("the prescribed public reference operation did not commit")
            if result is None:
                result = observed
            elif observed != result:
                raise ValueError("execution arms disagree on fees or effects")
    medians = {arm: {key: int(median(item[key] for item in ledger)) for key in ("wall_ns", "cpu_ns")}
               for arm, ledger in sample.items()}
    return {"plan": PLAN, "samples": sample, "medians": medians,
            "requests": digest("sovereign-isolated-cost-input-v1", [item[1] for item in entries]),
            "effects": digest("sovereign-isolated-cost-effects-v1", result), "oracle": "all effects exact"}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--freeze-only", action="store_true")
    args = parser.parse_args(argv)
    write_json(args.output, PLAN if args.freeze_only else run())


if __name__ == "__main__":
    main()
