"""Verify the worker-launch candidate on fresh signed governed storage transitions."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from cryptogenesis import sdk, wallet
from cryptogenesis.codec import canonical
from qualification.agijobmanager_head_to_head.native_lifecycle import elapsed_resources, process_resources
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from sovereign_compute import prague_state_execution as execution
from tests.test_prague_state_governance import PragueStateGovernanceTests, word

from prague_forkserver_probe import Preloaded


def historical_state(history, expected, contract):
    history.advance(expected["height"], expected["block_id"])
    chain = history.ledger
    if state_head(chain) != expected:
        raise ValueError("fresh V5 replay does not match the original certified terminal state")
    slots = chain.state["compute"]["evm"][contract]["storage"]
    if len(slots) != 121 or slots.get(word(120)) != word(121):
        raise ValueError("authenticated V5 storage transition differs")
    return {"state": expected, "contract": contract, "storage_words": len(slots),
            "receipt_sha256": sha256(canonical(chain.state["compute"]["receipts"])).hexdigest(),
            "native_supply": sdk.native_supply(chain)}


def replay(public, expected, contract, execute_preloaded):
    timer, resources = perf_counter_ns(), process_resources()
    with ExitStack() as stack:
        supervisor = None
        if execute_preloaded:
            worker = Path(execution.__file__).with_name("prague_state_worker.py")
            supervisor = stack.enter_context(Preloaded(worker.parent.parent, worker))
            stack.enter_context(patch.object(execution, "Popen", supervisor.start_guest))
        history = stack.enter_context(closing(NativeHistory(
            wallet.read_json(public / "genesis.json"), expected["chain_id"], seal_reader(public / "seals"),
            retain_blocks=False, backend=StandardCrypto())))
        result = historical_state(history, expected, contract)
    return {"output": result, "resources": elapsed_resources(timer, resources),
            "fresh_worker_processes": len(supervisor.children) if supervisor else None}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    public = args.output / "public"
    public.mkdir()
    (public / "seals").mkdir()
    fixture = PragueStateGovernanceTests
    fixture.setUpClass()
    test = fixture()
    test.test_governed_migration_preserves_populated_contract_clock_and_receipts()
    test.test_sponsor_and_actor_pay_actual_use_and_limit_refusal_pays_reserved_fee()
    pin = state_head(fixture.terminal)
    wallet.write_json(public / "genesis.json", fixture.genesis)
    wallet.write_json(public / "terminal.json", pin)
    for height, seal in enumerate(fixture.seals, 1):
        wallet.write_json(public / "seals" / f"{height:08d}.json", seal)
    stock = replay(public, pin, fixture.address, False)
    candidate = replay(public, pin, fixture.address, True)
    if stock["output"] != candidate["output"]:
        raise ValueError("worker launch changed authenticated storage, receipts or native supply")
    if fixture.limit_receipt["status"] != "reverted":
        raise ValueError("expected resource-bound refusal")
    result = {
        "schema": "sovereign.acceleration-governed-state-control/v1",
        "scope": "fresh signed governed storage/sponsorship fixture, one run per arm",
        "stock": stock, "preloaded": candidate,
        "storage_words_before": 96,
        "successful_transition": fixture.growth_receipt,
        "resource_bound_refusal": fixture.limit_receipt,
    }
    with (args.output / "result.json").open("x") as destination:
        json.dump(result, destination, indent=2)
        destination.write("\n")
    print(json.dumps({k: result[k]["resources"] for k in ("stock", "preloaded")}))


if __name__ == "__main__":
    main()
