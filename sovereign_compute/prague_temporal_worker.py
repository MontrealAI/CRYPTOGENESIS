"""Isolated Prague v4 worker for independently supplied height and Unix time."""

from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from importlib.metadata import version
from resource import RLIMIT_AS, RLIMIT_CORE, RLIMIT_CPU, RLIMIT_FSIZE, setrlimit

from ethereum.prague import state as world
from ethereum.prague.fork_types import Address
from ethereum.prague.transactions import LegacyTransaction
from ethereum.prague.utils.message import prepare_message
from ethereum.prague.vm import BlockEnvironment, TransactionEnvironment
from ethereum.prague.vm.interpreter import process_message_call
from ethereum_types.bytes import Bytes0, Bytes32
from ethereum_types.numeric import U64, U256, Uint

from cryptogenesis.codec import MAX_BYTES, canonical
from cryptogenesis.ledger import _integer, _object
from sovereign_compute import evm, prague_resources
from sovereign_compute.evm_worker import native_account, unhex
from sovereign_compute.prague_worker import MessageState, StateLimit, _receive, _send
from sovereign_compute.vm_worker import sandbox


def transition(request, lookup):
    _object(request, {"actor", "chain", "tip", "height", "timestamp", "static", "message"},
            "temporal Prague worker request")
    height = _integer(request["height"], 1, label="temporal execution height")
    timestamp = _integer(request["timestamp"], 1, label="certified Unix timestamp")
    state = MessageState(lookup)
    origin = native_account(request["actor"])
    message = request["message"]
    zero = Bytes32(bytes(32))
    hashes = [zero] * min(256, height)
    if request["tip"] is not None:
        hashes[-1] = Bytes32(unhex(request["tip"][:64]))
    block = BlockEnvironment(U64(int(request["chain"][:16], 16)), state, Uint(prague_resources.MAX_CREATE_GAS),
                             hashes, Address(bytes(20)), Uint(height), Uint(0),
                             U256(timestamp), zero, U64(0), zero)
    gas = Uint(message["gas"])
    environment = TransactionEnvironment(origin, Uint(0), gas, set(), set(), world.TransientStorage(),
                                         (), (), None, None, [])
    creating = "to" not in message
    destination = Bytes0(b"") if creating else Address(unhex(message["to"]))
    nonce = world.get_account(state, origin).nonce
    world.increment_nonce(state, origin)
    tx = LegacyTransaction(U256(nonce), Uint(0), gas, destination, U256(message["value"]),
                           unhex(message["data"]), U256(0), U256(0), U256(0))
    call = prepare_message(block, environment, tx)
    call.is_static = request["static"]
    result = process_message_call(call)
    for account in sorted(result.accounts_to_delete):
        world.destroy_account(state, account)

    output = bytes(result.return_data)
    logs = [{"address": entry.address.hex(), "topics": [topic.hex() for topic in entry.topics],
             "data": entry.data.hex()} for entry in result.logs]
    if (len(logs) > 64 or any(len(entry["data"]) > evm.MAX_LOG_BYTES for entry in logs)
            or len(canonical(logs)) > evm.MAX_LOG_BYTES):
        raise StateLimit
    records, balances = ({}, {}) if result.error else state.effects(origin)
    address = call.current_target.hex()
    receipt = {"address": address, "outcome": "reverted" if result.error else "success",
               "logs": logs, "gas_used": int(gas) - int(result.gas_left), "output": ""}
    if creating and not result.error:
        installed = records.get(address)
        # Only a persistent installed runtime can be acknowledged by this creation profile.
        if installed is None or len(output) > evm.MAX_CODE_BYTES or installed["code"] != output.hex():
            raise StateLimit
        receipt["creation"] = {"code_commitment": evm.code_commitment(installed["code"]),
                               "runtime_bytes": len(output)}
    else:
        if len(output) > evm.MAX_RETURN_BYTES:
            raise StateLimit
        receipt["output"] = output.hex()
    return {"records": records, "balances": balances, "receipt": receipt}


def main():
    for line in Path(__file__).with_name("prague-requirements.txt").read_text(encoding="utf-8").splitlines():
        name, expected = line.split("==")
        if version(name) != expected:
            raise RuntimeError("installed Prague dependencies differ from the signed profile")
    setrlimit(RLIMIT_CORE, (0, 0))
    setrlimit(RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    setrlimit(RLIMIT_CPU, (12, 12))
    setrlimit(RLIMIT_FSIZE, (MAX_BYTES, MAX_BYTES))
    sandbox()

    def lookup(address):
        _send({"read": address})
        return _receive()["row"]

    try:
        result = transition(_receive(), lookup)
    except StateLimit:
        result = {"limit": True}
    _send({"result": result})


if __name__ == "__main__":
    main()
