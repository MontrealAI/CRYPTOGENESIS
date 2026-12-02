"""Isolated Ethereum Execution Layer Specification adapter for Prague message calls."""

from importlib.metadata import version
import os
from pathlib import Path
from resource import RLIMIT_AS, RLIMIT_CORE, RLIMIT_CPU, RLIMIT_FSIZE, setrlimit
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ethereum.prague import state as world
from ethereum.prague.fork_types import Account, Address
from ethereum.prague.transactions import LegacyTransaction
from ethereum.prague.utils.message import prepare_message
from ethereum.prague.vm import BlockEnvironment, TransactionEnvironment
from ethereum.prague.vm.interpreter import process_message_call
from ethereum_types.bytes import Bytes, Bytes0, Bytes32
from ethereum_types.numeric import U64, U256, Uint

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from sovereign_compute import evm
from sovereign_compute.vm_worker import sandbox


def unhex(value):
    return Bytes(bytes.fromhex(value))


def native_account(number):
    return Address(evm.ADDRESS_PREFIX + number.to_bytes(8, "big"))


def transition(request):
    message = request["message"]
    state = world.State()
    native = {}
    for chunk in request["accounts"]:
        for start in range(0, len(chunk), 32):
            value, nonce = int(chunk[start:start+16], 16), int(chunk[start+16:start+32], 16)
            alias = native_account(len(native) + 1)
            native[alias] = (value, nonce)
            world.set_account(state, alias, Account(Uint(nonce), U256(value), Bytes(b"")))
    for address, record in request["evm"].items():
        target = Address(unhex(address))
        world.set_account(state, target, Account(Uint(record["nonce"]), U256(record["balance"]), unhex(record["code"])))
        for slot, value in record["storage"].items():
            world.set_storage(state, target, Bytes32(unhex(slot)), U256(int(value, 16)))

    origin = native_account(request["actor"])
    # Native consensus has no wall-clock timestamp, external beacon randomness or
    # Ethereum block header. This profile exposes the certified height as time.
    zero = Bytes32(b"\x00" * 32)
    hashes = [zero] * min(256, request["height"])
    if hashes:
        hashes[-1] = Bytes32(unhex(request["tip"][:64]))
    block = BlockEnvironment(U64(int(request["chain"][:16], 16)), state, Uint(evm.MAX_GAS),
            hashes, Address(b"\x00" * 20),
            Uint(request["height"]), Uint(0), U256(request["height"]), zero, U64(0), zero)
    gas = Uint(message["gas"])
    environment = TransactionEnvironment(origin, Uint(0), gas, set(), set(), world.TransientStorage(), (), (), None, None, [])
    to = Address(unhex(message["to"])) if "to" in message else Bytes0(b"")
    nonce = native[origin][1]
    world.increment_nonce(state, origin)
    # prepare_message uses the transaction's call/deploy fields, with native
    # authenticated origin injected above. Ethereum signatures are never read.
    tx = LegacyTransaction(U256(nonce), Uint(0), gas, to, U256(message["value"]), unhex(message["data"]),
                           U256(0), U256(0), U256(0))
    call = prepare_message(block, environment, tx)
    call.is_static = request["static"]
    result = process_message_call(call)
    address = call.current_target.hex()
    for deleted in result.accounts_to_delete:
        world.destroy_account(state, deleted)
    output = bytes(result.return_data)
    logs = [{"address": entry.address.hex(), "topics": [topic.hex() for topic in entry.topics], "data": entry.data.hex()}
            for entry in result.logs]
    if (len(output) > evm.MAX_RETURN_BYTES or len(logs) > 64
            or any(len(entry["data"]) > evm.MAX_LOG_BYTES for entry in logs)
            or len(canonical(logs)) > evm.MAX_LOG_BYTES):
        return {"limit": True}
    receipt = {"address": address, "outcome": "reverted" if result.error else "success",
               "output": output.hex(), "logs": logs, "gas_used": int(gas) - int(result.gas_left)}
    if result.error:
        return {"records": {}, "balances": {}, "receipt": receipt}
    records, changes = {}, {}
    for target, account in state._main_trie._data.items():
        if account is None:
            continue
        if bytes(target).startswith(evm.ADDRESS_PREFIX):
            if target not in native or account.code or int(account.nonce) != native[target][1] + (target == origin):
                return {"limit": True}
            if int(account.balance) != native[target][0]:
                changes[str(int.from_bytes(target[12:], "big"))] = int(account.balance)
            continue
        if account.balance and not account.code:
            return {"limit": True}
        if not (account.balance or account.nonce or account.code):
            continue
        trie = state._storage_tries.get(target)
        storage = {key.hex(): f"{int(val):064x}" for key, val in trie._data.items() if val} if trie else {}
        if len(storage) > evm.MAX_SLOTS or len(account.code) > evm.MAX_CODE_BYTES or len(records) >= evm.MAX_ACCOUNTS:
            return {"limit": True}
        records[target.hex()] = {"balance": int(account.balance), "nonce": int(account.nonce),
                                "code": account.code.hex(), "storage": storage}
    return {"records": records, "balances": changes, "receipt": receipt}


def main():
    for line in Path(__file__).with_name("prague-requirements.txt").read_text().splitlines():
        name, expected = line.split("==")
        if version(name) != expected:
            raise RuntimeError("installed Prague execution dependencies differ from the signed profile")
    setrlimit(RLIMIT_CORE, (0, 0))
    setrlimit(RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    setrlimit(RLIMIT_CPU, (12, 12))
    setrlimit(RLIMIT_FSIZE, (MAX_BYTES, MAX_BYTES))
    sandbox()
    request = sys.stdin.buffer.read(MAX_BYTES + 1)
    result = canonical(transition(loads(request)))
    stream = memoryview(result)
    while stream:
        stream = stream[os.write(1, stream):]


if __name__ == "__main__":
    main()
