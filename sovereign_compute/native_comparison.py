"""Compare general execution and fixed rules on completed asset workloads."""

from argparse import ArgumentParser
from pathlib import Path
from time import perf_counter_ns

from cryptogenesis.codec import canonical, digest
from cryptogenesis.wallet import read_json, write_json

from .native import engine
from .runtime import ExecutionFailure, compile_contract


ROOT = Path(__file__).parent
WORKLOADS = {
    "fungible": [(1, 1, (1, 500, 0)), (1, 2, (2, 57, 0)), (1, 3, (3, 11, 0)),
                 (3, 4, (1, 2, 4)), (3, 4, (1, 2, 8)), (2, 1, (2, 50, 0))],
    "collection": [(1, 1, (20, 1, 0)), (1, 2, (20, 2, 0)), (1, 1, (21, 2, 1)),
                   (2, 2, (21, 3, 0)), (1, 3, (21, 0, 0)), (1, 1, (21, 2, 1))],
}


def direct(workload, operations):
    balances, allowances, holders, terms, statuses = {}, {}, {}, {}, []
    issued = 0
    for actor, action, (first, second, third) in operations:
        success = False
        if workload == "fungible":
            if action == 1 and actor == 1 and second > 0:
                issued += second
                balances[first] = balances.get(first, 0) + second
                success = True
            elif action == 3 and second >= 0:
                allowances[actor, first] = second
                success = True
            elif action == 2 and 0 < second <= balances.get(actor, 0):
                balances[actor] -= second
                balances[first] = balances.get(first, 0) + second
                success = True
            elif action == 4 and 0 < third <= min(allowances.get((first, actor), 0), balances.get(first, 0)):
                allowances[first, actor] -= third
                balances[first] -= third
                balances[second] = balances.get(second, 0) + third
                success = True
        elif action == 1 and actor == 1 and first not in holders:
            holders[first], terms[first] = second, third
            success = True
        elif action == 2 and holders.get(first) == actor and not terms[first]:
            holders[first] = second
            success = True
        elif action == 3 and actor == 1 and terms.get(first) and holders[first] > 0:
            holders[first] = -1
            success = True
        statuses.append(success)
    if workload == "fungible":
        observed = {"balances": [balances.get(n, 0) for n in (1, 2, 3)],
                    "allowance": allowances.get((1, 3), 0), "issued": issued}
    else:
        observed = {"owners": [holders.get(n, 0) for n in (20, 21)],
                    "bound": [terms.get(n, 0) for n in (20, 21)]}
    return {"statuses": statuses, "state": observed}, None


def wasm(workload, operations):
    vm = engine()
    source = (ROOT / "contracts" / (workload + ".wat")).read_text()
    module = compile_contract(source)
    state = {"account_ids": {"owner": 1, "recipient": 2, "agent": 3}, "contracts": {}}
    with vm._lock:
        vm._install(state, 1, 1, "deploy", {"module": module, "previous_code": None})
        statuses, fuel = [], 0
        for actor, operation, arguments in operations:
            original = state["contracts"]["1"]["words"].copy()
            try:
                value, used = vm._execute(state, 1, actor, operation, arguments, 1000, [])
                fuel += used
            except ExecutionFailure:
                value = -1
                fuel += 1000
            if value < 0:
                state["contracts"]["1"]["words"] = original
            statuses.append(value >= 0)

        def query(op, args):
            result, _ = vm._execute(state, 1, 0, op, args, 1000, [], readonly=True)
            return result

        if workload == "fungible":
            balances = [query(1, (identity, 0, 0)) for identity in (1, 2, 3)]
            observed = {"balances": balances, "allowance": query(2, (1, 3, 0)), "issued": sum(balances)}
        else:
            observed = {"owners": [query(1, (identity, 0, 0)) for identity in (20, 21)],
                        "bound": [query(2, (identity, 0, 0)) for identity in (20, 21)]}
    return {"statuses": statuses, "state": observed}, fuel


def compare():
    plan = read_json(ROOT / "native-comparison-plan.json")
    report = {"plan": digest("native-comparison-plan-v1", plan), "workloads": {}}
    for workload, operations in WORKLOADS.items():
        results = {}
        for executor in (direct, wasm):
            began = perf_counter_ns()
            observed, fuel = executor(workload, operations)
            cold = perf_counter_ns() - began
            began = perf_counter_ns()
            for _ in range(plan["repetitions"]):
                if executor(workload, operations) != (observed, fuel):
                    raise AssertionError("implementation produced inconsistent results")
            results[executor.__name__] = {"warm_total_ns": perf_counter_ns() - began, "cold_ns": cold,
                                          "fuel": fuel, "result": observed,
                                          "logical_state_bytes": len(canonical(observed["state"]))}
        if results["wasm"]["result"] != results["direct"]["result"]:
            raise AssertionError(f"{workload} reference and Wasmtime results diverge: {results}")
        report["workloads"][workload] = results
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_json(args.output, compare())


if __name__ == "__main__":
    main()
