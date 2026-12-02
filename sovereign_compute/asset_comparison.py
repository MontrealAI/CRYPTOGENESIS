"""Compare independent complete implementations of the multi-asset reference workload."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from cryptogenesis.codec import digest
from cryptogenesis.wallet import read_json, write_json

from . import assets, native


ROOT = Path(__file__).parent
WORKLOAD = (
    (1, 1, 1, 1, 100), (1, 1, 2, 1, 300), (1, 1, 3, 2, 1), (1, 1, 4, 3, 1),
    (1, 2, 1, 1, 95), (1, 2, 2, 2, 280), (1, 2, 3, 1, 1), (1, 2, 4, 4, 1),
    (2, 2, 1, 2, 1), (1, 2, 1, 1, 6), (1, 3, 1, 0, 4), (1, 3, 1, 2, 57),
    (2, 3, 2, 3, 11), (1, 3, 3, 3, 1), (4, 3, 4, 1, 1), (2, 4, 4, 4, 1),
    (1, 4, 4, 4, 1), (1, 2, 4, 3, 1),
)


def direct():
    data = {}

    def apply(actor, op, item, other, amount):
        if not 1 <= item <= 1024 or amount <= 0:
            return False, 0
        if op == 1:
            if actor != 1 or item in data or not 1 <= other <= 3 or (other != 1 and amount != 1):
                return False, 0
            data[item] = [amount, other, 0, 0, [0] * 4]
            return True, 0
        if item not in data or not 1 <= other <= 4:
            return False, 0
        entry = data[item]
        cap, kind, issued, _, balances = entry
        if op == 2 and actor == 1 and amount <= cap - issued:
            entry[2] += amount
            entry[3] += amount
            balances[other - 1] += amount
        elif op == 3 and kind != 3 and actor != other and 1 <= actor <= 4 and balances[actor - 1] >= amount:
            balances[actor - 1] -= amount
            balances[other - 1] += amount
        elif op == 4 and actor == 1 and kind == 3 and balances[other - 1] >= amount:
            entry[3] -= amount
            balances[other - 1] -= amount
        else:
            return False, 0
        return True, 0

    return apply, data.__getitem__


def wasm():
    from .runtime import ExecutionFailure

    engine = native.engine()
    data = {"account_ids": {str(n): n for n in range(1, 5)}, "contracts": {}}
    engine._install(data, 1, 1, "deploy", {"module": assets.module(), "previous_code": None})

    def apply(actor, op, item, other, amount):
        before = data["contracts"]["1"]["words"].copy()
        try:
            result, cost = engine._execute(data, 1, actor, op, (item, other, amount), assets.FUEL, [])
        except ExecutionFailure:
            result, cost = -1, assets.FUEL
        if result < 0:
            data["contracts"]["1"]["words"] = before
        return result >= 0, cost

    def inspect(item):
        def query(op, actor=1):
            return engine._execute(data, 1, 0, op, (item, actor, 0), assets.FUEL, [], readonly=True)[0]

        return [query(3), query(4), query(5), query(2), [query(1, actor) for actor in range(1, 5)]]

    return apply, inspect


def evm(bytecode):
    from eth.chains.base import MiningChain
    from eth.db.atomic import AtomicDB
    from eth.vm.forks.cancun import CancunVM
    from eth_hash.auto import keccak

    chain = MiningChain.configure(vm_configuration=((0, CancunVM),)).from_genesis(AtomicDB(), {
        "difficulty": 0, "gas_limit": 30_000_000, "timestamp": 0,
    })
    vm = chain.get_vm()
    target = (16).to_bytes(20, "big")
    action = keccak(b"action(uint64,uint64,uint64,uint64)")[:4]
    inspect_method = keccak(b"inspect(uint64,address)")[:4]

    def call(actor, selector, *words):
        address = actor.to_bytes(20, "big")
        data = selector + b"".join(word.to_bytes(32, "big") for word in words)
        checkpoint = vm.state.snapshot()
        result = vm.execute_bytecode(address, 0, 1_000_000, target, address, 0, data, bytecode, code_address=target)
        if result.is_error:
            vm.state.revert(checkpoint)
        else:
            vm.state.commit(checkpoint)
        return result

    def apply(actor, *arguments):
        result = call(actor, action, *arguments)
        return not result.is_error, result.get_gas_used()

    def inspect(item):
        rows = []
        for actor in range(1, 5):
            result = call(actor, inspect_method, item, actor)
            if result.is_error or len(result.output) != 160:
                raise ValueError("EVM state query failed")
            rows.append([int.from_bytes(result.output[n:n + 32], "big") for n in range(0, 160, 32)])
        return rows[0][:4] + [[row[4] for row in rows]]

    return apply, inspect


def trial(factory):
    apply, inspect = factory()
    results = [apply(*arguments) for arguments in WORKLOAD]
    return {"outcomes": [success for success, _ in results], "states": [inspect(item) for item in range(1, 5)]}, [
        cost for _, cost in results]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("bytecode", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    bytecode = bytes.fromhex(args.bytecode.read_text())
    plan = read_json(ROOT / "asset-engine-plan.json")
    records = {}
    reference = None
    for name, factory in (("direct", direct), ("evm", lambda: evm(bytecode)), ("wasm", wasm)):
        started = perf_counter_ns()
        cold, costs = trial(factory)
        initial = perf_counter_ns() - started
        if reference is None:
            reference = cold
        elif cold != reference:
            raise ValueError(f"{name} disagreed on authorized outcomes or final state: {cold!r}")
        timings = []
        for _ in range(plan["repetitions"]):
            start = perf_counter_ns()
            if trial(factory) != (cold, costs):
                raise ValueError(f"{name} failed deterministic replay")
            timings.append(perf_counter_ns() - start)
        records[name] = {"first_run_ns": initial, "median_warm_ns": int(median(timings)), "resource_costs": costs}
    write_json(args.output, {"plan": digest("asset-engine-plan-v1", plan), "implementations": records,
                             "evm_bytecode_sha256": sha256(bytecode).hexdigest(), "expected": reference})


if __name__ == "__main__":
    main()
