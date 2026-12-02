"""Run a complete conventional EVM and direct-rule control for a shared transition."""

import json
from pathlib import Path
from statistics import median
from sys import argv
from time import perf_counter_ns

from eth.chains.base import MiningChain
from eth.db.atomic import AtomicDB
from eth.vm.forks.cancun import CancunVM
from wasmtime import Module, Store

from .runtime import _engine


# Debit/credit same whole magnitudes supplied in three 32-byte ABI words.
# Two result words on success. An empty revert denotes insufficient funds.
EVM = bytes.fromhex('60403560003510602357'
                    '60403560003503600052'
                    '60203560403501602052'
                    '60406000f3'
                    '5b60006000fd')
WAT = '''(module (func (export "transfer") (param $a i64) (param $b i64) (param $c i64) (result i64 i64)
  (if (i64.lt_u (local.get $a) (local.get $c)) (then (return (i64.const -1) (i64.const -1))))
  (i64.sub (local.get $a) (local.get $c)) (i64.add (local.get $b) (local.get $c))))'''


def direct(a, b, c):
    return ((a - c, b + c) if a >= c else None), None


def evm_engine():
    chain = MiningChain.configure(vm_configuration=((0, CancunVM),)).from_genesis(AtomicDB(), {
        'difficulty': 0, 'gas_limit': 30_000_000, 'timestamp': 0,
    })
    vm = chain.get_vm()
    account = bytes(20)

    def execute(*values):
        data = b''.join(value.to_bytes(32, 'big') for value in values)
        computed = vm.execute_bytecode(account, 0, 100_000, account, account, 0, data, EVM)
        if computed.is_error:
            from eth.exceptions import Revert
            if not isinstance(computed.error, Revert):
                raise RuntimeError(str(computed.error))
            return None, computed.get_gas_used()
        assert len(computed.output) == 64
        return tuple(int.from_bytes(computed.output[n:n + 32], 'big') for n in (0, 32)), computed.get_gas_used()
    return execute


def wasm_engine():
    from wasmtime import Instance
    engine = _engine()
    store = Store(engine)
    store.set_fuel(100_000)
    module = Module(engine, WAT)
    transfer = Instance(store, module, []).exports(store)['transfer']

    def execute(*values):
        store.set_fuel(100_000)
        result = transfer(store, *values)
        return (None if result == [-1, -1] else tuple(result)), 100_000 - store.get_fuel()
    return execute


def run():
    from cryptogenesis.codec import digest
    plan = json.loads(Path(__file__).with_name('benchmark-plan.json').read_text())
    results = {}
    for engine_name, engine in (('wasmtime', wasm_engine()), ('py_evm_cancun', evm_engine()), ('python_direct', direct)):
        all_latencies, costs = [], []
        for values in plan['cases']:
            promised, _ = direct(*values)
            for _ in range(plan['warmups_per_case']):
                assert engine(*values)[0] == promised
            for _ in range(plan['repetitions_per_case']):
                before = perf_counter_ns()
                actual, cost = engine(*values)
                all_latencies.append(perf_counter_ns() - before)
                assert actual == promised, (engine_name, values, actual, promised)
            costs.append(cost)
        all_latencies.sort()
        results[engine_name] = {'median_ns': int(median(all_latencies)),
                                'p95_ns': all_latencies[(95 * len(all_latencies) + 99) // 100 - 1],
                                'successful_comparisons': len(all_latencies), 'engine_meter_per_case': costs}
    return {'plan': digest('sovereign-compute-benchmark-v1', plan), 'results': results, 'scope': plan['measure']}


if __name__ == '__main__':
    report = json.dumps(run(), indent=2, sort_keys=True) + '\n'
    Path(argv[1]).write_text(report) if len(argv) > 1 else print(report, end='')
