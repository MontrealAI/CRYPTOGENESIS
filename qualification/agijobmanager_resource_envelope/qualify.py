"""Measure a harmless code-deposit envelope on exact valueless RC.8 and standalone Prague."""

import argparse
from contextlib import closing
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
from subprocess import TimeoutExpired, check_output
import sys
from time import perf_counter_ns
from unittest.mock import patch

PLAN_FILE = Path(__file__).with_name("protocol.json")
PLAN = json.loads(PLAN_FILE.read_bytes())
OWNERS = ["sponsor-0", "reviewer-0", "reviewer-1", "worker-0"]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def initcode(size):
    # Standard CODECOPY/RETURN constructor with no chain or token condition.
    payload = bytes(size)
    program = bytes.fromhex(f"61{size:04x}61000d5f3961{size:04x}5ff3")
    require(len(program) == 13, "constructor data offset is wrong")
    return (program + payload).hex()


def record(chain, previous, packet, size, expected):
    txid = transaction_id(packet)
    receipt = chain.state["compute"]["receipts"][txid]
    effect = receipt["evm"]
    actor = packet["body"]["actor"]
    before, after = [ledger_state.state["accounts"][actor] for ledger_state in (previous, chain)]
    require(effect["outcome"] == expected and len(effect["logs"]) == 0, "native execution outcome differs")
    require(set(packet["signatures"]) == set(ledger.PQ_ONLY_ALGORITHMS)
            and after["nonce"] == before["nonce"] + 1
            and before["balance"] - after["balance"] == receipt["fee"]
            and receipt["fee"] == packet["body"]["payload"]["fee"]
            and sdk.native_supply(previous)["total"] == sdk.native_supply(chain)["total"],
            "native signature, fee, nonce or monetary conservation differs")
    world = chain.state["compute"].get("evm", {})
    if expected == "success":
        code = world[effect["address"]]["code"]
        require(code == effect["output"] == bytes(size).hex(), "deployed runtime or receipt bytes differ")
    else:
        require(world == previous.state["compute"].get("evm", {})
                and effect["output"] == "" and effect["gas_used"] == evm.MAX_GAS,
                "revert did not preserve EVM state or exact gas")
    return {"height": chain.height, "block": chain.tip, "transaction": txid,
            "native_owner": actor, "runtime_bytes": size, "initcode_bytes": len(initcode(size)) // 2,
            "status": effect["outcome"], "signed_gas": packet["body"]["payload"]["input"]["gas"],
            "native_fee": receipt["fee"], "gas_used": effect["gas_used"],
            "return_bytes": len(effect["output"]) // 2, "contract_address": effect["address"]}


def certify(destination):
    genesis, fixture, keys = native_material(PLAN["native_source"])
    rows = []
    for owner, size, outcome in zip(OWNERS, PLAN["runtime_bytes"], PLAN["native_expected_outcomes"], strict=True):
        prior = fixture.ledger
        inputs = {"data": initcode(size), "gas": PLAN["native_declared_gas"], "value": 0}
        payload = native_sdk.proposal(prior, owner, "evm_create", inputs)["payload"]
        body = prior.transaction("compute", owner, payload, valid_for=1)
        packet = ledger.envelope(body, wallet.sign_message(prior.crypto, keys[owner], ledger.tx_message(body)))
        fixture.include(packet)
        rows.append(record(fixture.ledger, prior, packet, size, outcome))

    # Public evidence contains no signing material.
    wallet.write_json(destination / "genesis.json", genesis)
    for height, seal in enumerate(fixture.seals, 1):
        wallet.write_json(destination / "seals" / f"{height:08d}.json", seal)
    chain = fixture.ledger
    wallet.write_json(destination / "head.json", state_head(chain))
    wallet.write_json(destination / "results.json", rows)
    for row in rows:
        if row["status"] == "success":
            proof = native_sdk.record_proof(chain, "evm", row["contract_address"])
            wallet.write_json(destination / f"runtime-{row['runtime_bytes']}-proof.json", proof)
    return {"status": "PASS_RC8_NATIVE_ENVELOPE", "head": state_head(chain), "results": rows}


def cold(directory, pin_file):
    read = wallet.read_json
    genesis = read(directory / "genesis.json")
    pin = read(pin_file)
    seals = seal_reader(directory / "seals")
    rows = []
    with closing(NativeHistory(genesis, pin["chain_id"], seals, retain_blocks=False)) as replay:
        replay.advance(1, ledger.block_id(seals(1)["native_block"]["body"]))
        for h, size, expected in zip(range(2, 6), PLAN["runtime_bytes"], PLAN["native_expected_outcomes"], strict=True):
            block = seals(h)["native_block"]
            (packet,) = block["body"]["transactions"]
            require(packet["body"]["payload"]["input"] ==
                    {"data": initcode(size), "gas": PLAN["native_declared_gas"], "value": 0},
                    "certified input differs from registration")
            previous = replay.ledger
            advanced, _ = replay.advance(h, ledger.block_id(block["body"]))
            row = record(advanced, previous, packet, size, expected)
            rows.append(row)
        final = replay.ledger
    require(state_head(final) == pin and rows == read(directory / "results.json"), "retained checkpoint differs")
    projections = []
    for row in rows:
        if row["status"] == "success":
            proof = read(directory / f"runtime-{row['runtime_bytes']}-proof.json")
            result = native_sdk.verify_record_proof(proof, pin["state_root"], "evm", row["contract_address"])
            receipt = final.state["compute"]["receipts"][row["transaction"]]["evm"]
            stored = bytes.fromhex(result["code"])
            require(stored == bytes(row["runtime_bytes"]), "portable runtime proof differs")
            projection = project_successful_creation(row["contract_address"], bytes.fromhex(receipt["output"]), stored)
            projections.append({"runtime_bytes": len(stored), "compact": projection,
                                "compact_json_bytes": len(canonical(projection))})
    return {"status": "PASS_KEYLESS_NATIVE_REPLAY", "head": pin, "results": rows,
            "verified_code_proofs": len(projections), "unadmitted_compact_readback": projections}


def reference(size, gas):
    from ethereum.prague import state as world
    from ethereum.prague.fork_types import Account, Address
    from ethereum.prague.transactions import LegacyTransaction
    from ethereum.prague.utils.message import prepare_message
    from ethereum.prague.vm import BlockEnvironment, TransactionEnvironment
    from ethereum.prague.vm.interpreter import process_message_call
    from ethereum_types.bytes import Bytes, Bytes0, Bytes32
    from ethereum_types.numeric import U64, U256, Uint

    state = world.State()
    origin = Address(b"\x11" * 20)
    world.set_account(state, origin, Account(Uint(1), U256(0), Bytes(b"")))
    zero = Bytes32(bytes(32))
    block = BlockEnvironment(U64(31337), state, Uint(gas), [zero], Address(bytes(20)),
                             Uint(1), Uint(0), U256(1), zero, U64(0), zero)
    environment = TransactionEnvironment(origin, Uint(0), Uint(gas), set(), set(), world.TransientStorage(),
                                         (), (), None, None, [])
    tx = LegacyTransaction(U256(0), Uint(0), Uint(gas), Bytes0(b""), U256(0), Bytes(bytes.fromhex(initcode(size))),
                           U256(0), U256(0), U256(0))
    call = prepare_message(block, environment, tx)
    start = perf_counter_ns()
    result = process_message_call(call)
    duration = perf_counter_ns() - start
    output = bytes(result.return_data)
    stored = bytes(world.get_account(state, call.current_target).code)
    if not result.error:
        require(stored == output == bytes(size), "reference runtime was lost or changed")
    else:
        require(not stored and not output, "reference failed deployment left runtime")
    projected = None
    below_receipt_limit = len(output) <= evm.MAX_RETURN_BYTES
    if not result.error:
        projected = project_successful_creation(call.current_target.hex(), output, stored)
    return {"runtime_bytes": size, "declared_gas": gas, "used_gas": gas - int(result.gas_left),
            "status": "reverted" if result.error else "success", "error": type(result.error).__name__ if result.error else None,
            "return_bytes": len(output), "state_code_bytes": len(stored), "worker_return_bound_bytes": evm.MAX_RETURN_BYTES,
            "below_native_return_bound": below_receipt_limit, "unadmitted_compact_projection": projected,
            "direct_engine_wall_ns": duration}


def project_successful_creation(address, returned_runtime, state_runtime):
    """Prototype a receipt binding against state, without adopting a new native profile."""
    require(returned_runtime == state_runtime and len(state_runtime) <= evm.MAX_CODE_BYTES,
            "successful creation output differs from bounded state runtime")
    return {"address": address, "code_bytes": len(state_runtime), "code_commitment": evm.code_commitment(state_runtime.hex())}


def interruption_control():
    from sovereign_compute.isolated_vm import WorkerUnavailable

    request = {
        "accounts": ["0" * 32], "evm": {}, "actor": 1, "chain": "1" * 96 + ":" + "2" * 96,
        "tip": "3" * 96 + ":" + "4" * 96, "height": 1, "static": False,
        "message": {"data": initcode(64), "gas": PLAN["native_declared_gas"], "value": 0},
    }
    transient = TimeoutExpired(["isolated certified-runtime worker"], 17)
    with patch.object(evm, "run", side_effect=transient):
        try:
            evm._worker(request)
        except WorkerUnavailable:
            pass
        else:
            raise ValueError("interrupted real-worker request returned an application outcome")
    result = evm._worker(request)
    require(result["receipt"]["outcome"] == "success" and result["receipt"]["output"] == bytes(64).hex(),
            "positive retry changed after injected worker timeout")
    return {"uncertified_timeout": "WorkerUnavailable", "real_retry": "success", "runtime_bytes": 64}


def compare():
    require(version("ethereum-execution") == "1.17.0", "unexpected standalone reference package")
    rows = [reference(size, gas) for gas in PLAN["reference_declared_gas"] for size in PLAN["runtime_bytes"]]
    require([row["status"] for row in rows[:4]] == PLAN["native_expected_outcomes"], "standalone native-cap control differs")
    upper = rows[-1]
    require(upper["status"] == "success" and upper["return_bytes"] == 24537
            and not upper["below_native_return_bound"], "second resource boundary was not observed")
    try:
        project_successful_creation("11" * 20, bytes(64), b"x" * 64)
    except ValueError:
        mismatch_refused = True
    else:
        raise ValueError("compact receipt prototype accepted a mismatched state commitment")
    return {"status": "PASS_STANDALONE_DEPOSIT_AND_RETURN_BOUND", "reference": version("ethereum-execution"),
            "native_receipt_semantics_changed": False, "projection_mismatch_refused": mismatch_refused, "results": rows}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", required=True, type=Path)
    sub = cli.add_subparsers(dest="mode", required=True)
    sub.add_parser("reference")
    sub.add_parser("interruption")
    for mode in ("certify", "verify"):
        parser = sub.add_parser(mode)
        parser.add_argument("directory", type=Path)
        if mode == "verify":
            parser.add_argument("--pin", type=Path, required=True)
    args = cli.parse_args()
    identity = check_output(["git", "-C", str(args.source), "rev-parse", "HEAD"], text=True).strip()
    require(identity == PLAN["native_source"], "wrong RC.8 source")
    require(not check_output(["git", "-C", str(args.source), "status", "--porcelain", "--untracked-files=no"]),
            "tracked RC.8 source differs")
    sys.path.insert(0, str(args.source.resolve()))
    global ledger, sdk, wallet, canonical, transaction_id, state_head, native_material, NativeHistory, seal_reader, evm, native_sdk
    from cryptogenesis import ledger, sdk, wallet
    from cryptogenesis.codec import canonical
    from cryptogenesis.submission import transaction_id
    from qualification.checkpoint_sync import state_head
    from qualification.commission_pool_campaign import native_material
    from qualification.native_history import NativeHistory, seal_reader
    from sovereign_compute import evm, native_sdk
    if args.mode == "certify":
        result = certify(args.directory)
    elif args.mode == "reference":
        result = compare()
    elif args.mode == "interruption":
        result = interruption_control()
    else:
        result = cold(args.directory, args.pin)
    print(json.dumps({"native_source": identity, "protocol_sha256": sha256(PLAN_FILE.read_bytes()).hexdigest(),
                      **result}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
