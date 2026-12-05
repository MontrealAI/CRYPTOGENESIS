"""Restore an empty keyless store and verify it across a close and reopen."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from cryptogenesis import wallet
from qualification.agijobmanager_head_to_head import native_lifecycle as workload
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, restore, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeStore
from sovereign_compute import prague_state_execution as execution

from prague_forkserver_probe import Preloaded


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("history", "terminal", "destination", "output", "libcrypto"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--terminal-sha256", required=True)
    args = parser.parse_args()
    pin = workload.checked_json(args.terminal, args.terminal_sha256)
    genesis = wallet.read_json(args.history / "genesis.json")
    start, resources = perf_counter_ns(), workload.process_resources()
    with ExitStack() as stack:
        worker = Path(execution.__file__).with_name("prague_state_worker.py")
        supervisor = stack.enter_context(Preloaded(worker.parent.parent, worker))
        stack.enter_context(patch.object(execution, "Popen", supervisor.start_guest))
        library = args.libcrypto.resolve(strict=True)
        backend = StandardCrypto(memory_library=library)
        history = stack.enter_context(closing(NativeHistory(genesis, pin["chain_id"], seal_reader(args.history / "seals"),
                                                           retain_blocks=False, backend=backend)))
        restore(history, pin["height"], pin["block_id"], args.destination)
        restored_at = perf_counter_ns()
        with closing(StandardNativeStore(args.destination, genesis, crypto=backend)) as reopened:
            if (state_head(reopened.ledger) != pin or reopened._pinned_validator is not None
                    or reopened.ledger.state_commitment() != history.ledger.state_commitment()):
                raise ValueError("reopened keyless observer differs from the authenticated terminal pin")
    result = {"schema": "sovereign.acceleration-observer-restoration/v1",
              "status": "PASS_FRESH_KEYLESS_OBSERVER_AND_REOPEN", "terminal": pin,
              "restore_wall_ns": restored_at - start,
              "resources": workload.elapsed_resources(start, resources),
              "fresh_worker_processes": len(supervisor.children),
              "store_bytes": sum(file.stat().st_size for file in args.destination.rglob("*") if file.is_file()),
              "installed_worker_sha256": sha256(worker.read_bytes()).hexdigest()}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(result["status"])


if __name__ == "__main__":
    main()
