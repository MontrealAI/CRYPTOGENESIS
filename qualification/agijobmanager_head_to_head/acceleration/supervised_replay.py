"""Replay an independently pinned history with the supervised Prague V5 launcher."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from qualification import native_history, unified_network
from qualification.agijobmanager_head_to_head import native_lifecycle as workload
from qualification.checkpoint_sync import state_head
from sovereign_compute import prague_state_execution as execution
from sovereign_compute.prague_worker_supervisor import PragueWorkerSupervisor


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("history", "opening", "binding", "terminal", "reference", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("opening", "binding", "terminal", "reference"):
        parser.add_argument("--" + name + "-sha256", required=True)
    parser.add_argument("--specification", required=True)
    parser.add_argument("--dependencies", required=True)
    parser.add_argument("--libcrypto", type=Path)
    args = parser.parse_args()

    def pinned(name):
        return workload.checked_json(getattr(args, name), getattr(args, name + "_sha256"))

    opening, binding, terminal, reference = (pinned(name) for name in
                                             ("opening", "binding", "terminal", "reference"))
    reference.pop("cold_keyless_replay", None)
    frozen, geth = workload.references()
    genesis = wallet.read_json(args.history / "genesis.json")
    start, resource_at = perf_counter_ns(), workload.process_resources()
    backend = (unified_network.StandardCrypto(memory_library=args.libcrypto)
               if args.libcrypto else unified_network.StandardCrypto())
    worker_launches = 0
    with ExitStack() as stack:
        supervisor = stack.enter_context(PragueWorkerSupervisor(
            Path(execution.__file__).parents[1], specification=args.specification, dependencies=args.dependencies))

        def launch(*positional, **keywords):
            nonlocal worker_launches
            result = supervisor.start_guest(*positional, **keywords)
            worker_launches += 1
            return result

        stack.enter_context(patch.object(execution, "Popen", launch))
        history = stack.enter_context(closing(native_history.NativeHistory(
            genesis, opening["chain_id"], native_history.seal_reader(args.history / "seals"),
            retain_blocks=False, backend=backend)))
        plan = workload.prepare(history, opening, binding, frozen, geth)
        result = workload.verify(history, plan, terminal, frozen, geth)
        if state_head(history.ledger) != terminal or canonical(result) != canonical(reference):
            raise ValueError("supervised replay differs from the independently pinned history or complete outcome")
    provider = args.libcrypto if args.libcrypto else Path(backend.binary)
    report = {"schema": "sovereign.agijobmanager-supervised-replay/v1",
              "status": "PASS_EXACT_FROZEN_REPLAY",
              "engine_specification": args.specification, "dependencies": args.dependencies,
              "signature_provider": {"name": provider.name, "version": backend.version,
                                     "sha256": sha256(provider.read_bytes()).hexdigest()},
              "result_sha256": sha256(canonical(result)).hexdigest(), "calls": len(result["calls"]),
              "supervisor_preload_ns": supervisor.preload_ns, "fresh_children": worker_launches,
              "terminal": terminal, "resources": workload.elapsed_resources(start, resource_at)}
    with args.output.open("x") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    print(json.dumps({key: report[key] for key in ("status", "fresh_children", "calls", "result_sha256", "resources")}))


if __name__ == "__main__":
    main()
