"""Execute one bounded Osaka message against a disposable supplied state."""

from importlib.metadata import version
from pathlib import Path
from resource import RLIMIT_AS, RLIMIT_CORE, RLIMIT_CPU, RLIMIT_FSIZE, setrlimit
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.asymmetric import ec
from ethereum.forks.osaka import state as world
from ethereum.forks.osaka.fork_types import Account, Address
from ethereum.forks.osaka.transactions import LegacyTransaction
from ethereum.forks.osaka.utils.message import prepare_message
from ethereum.forks.osaka.vm import BlockEnvironment, TransactionEnvironment
from ethereum.forks.osaka.vm.interpreter import process_message_call
from ethereum_types.bytes import Bytes0, Bytes32
from ethereum_types.numeric import U64, U256, Uint

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.ledger import _integer, _object
from sovereign_compute import evm
from sovereign_compute.vm_worker import ADDRESS_SPACE, sandbox


MAX_RECORDS = evm.MAX_ACCOUNTS + 1
ZERO = Bytes32(bytes(32))


def execution(request):
    _object(request, {"sender", "accounts", "message", "static"}, "Osaka trial request")
    accounts = _object(request["accounts"], label="trial accounts")
    if len(accounts) >= MAX_RECORDS or type(request["static"]) is not bool:
        raise ValueError("Osaka trial exceeds its state projection or static flag bound")
    # The predecessor commits existing code and storage in the same bounded form as the legacy bridge.
    evm.validate_world(accounts)
    principal = _object(request["sender"], {"balance", "nonce"}, "trial native principal")
    balance = _integer(principal["balance"], label="trial native balance")
    nonce = _integer(principal["nonce"], label="trial native nonce")
    sender = Address(bytes.fromhex(evm.native_address(1)))
    message = _object(request["message"], label="trial message")
    action = "evm_call" if "to" in message else "evm_create"
    message = evm.intent(action, message)
    if "to" in message:
        target = accounts.get(message["to"])
        if message["code"] != evm.code_commitment(target["code"] if target else ""):
            raise ValueError("trial target differs from the committed predecessor code")
    if request["static"] and (action != "evm_call" or message["value"]):
        raise ValueError("a static trial requires a zero-value message call")
    if message["value"] > balance:
        raise ValueError("insufficient predecessor funds")

    state = world.State()
    world.set_account(state, sender, Account(Uint(nonce), U256(balance), b""))
    for alias, row in accounts.items():
        key = Address(bytes.fromhex(alias))
        world.set_account(state, key, Account(Uint(row["nonce"]), U256(row["balance"]), bytes.fromhex(row["code"])))
        for slot, value in row["storage"].items():
            world.set_storage(state, key, Bytes32(bytes.fromhex(slot)), U256(int(value, 16)))
    block = BlockEnvironment(U64(1), state, Uint(evm.MAX_GAS), [], Address(bytes(20)),
                             Uint(1), Uint(0), U256(1), ZERO, U64(0), ZERO)
    gas = Uint(message["gas"])
    environment = TransactionEnvironment(sender, Uint(0), gas, set(), set(), world.TransientStorage(),
                                         (), (), None, None)
    to = Address(bytes.fromhex(message["to"])) if "to" in message else Bytes0(b"")
    tx = LegacyTransaction(U256(nonce), Uint(0), gas, to, U256(message["value"]),
                           bytes.fromhex(message["data"]), U256(0), U256(0), U256(0))
    world.increment_nonce(state, sender)
    call = prepare_message(block, environment, tx)
    call.is_static = request["static"]
    result = process_message_call(call)
    for deleted in sorted(result.accounts_to_delete):
        world.destroy_account(state, deleted)
    logs = [{"address": log.address.hex(), "topics": [topic.hex() for topic in log.topics], "data": log.data.hex()}
            for log in result.logs]
    receipt = {"address": call.current_target.hex(), "outcome": "reverted" if result.error else "success",
               "output": bytes(result.return_data).hex(), "logs": logs, "gas_used": int(gas) - int(result.gas_left)}
    evm.validate_output(receipt)
    # Report post-state rows for supplied addresses and newly created accounts. The trial never commits them.
    tracked = set(state._main_trie._data) | {Address(bytes.fromhex(key)) for key in accounts}
    if len(tracked) > MAX_RECORDS:
        raise ValueError("Osaka trial exceeds the post-state record bound")
    post = {}
    for key in sorted(tracked):
        row = world.get_account(state, key)
        trie = state._storage_tries.get(key)
        storage = trie._data if trie else {}
        post[key.hex()] = {"balance": int(row.balance), "nonce": int(row.nonce), "code": row.code.hex(),
                           "storage": {slot.hex(): f"{int(word):064x}" for slot, word in storage.items() if word}}
    native = post[sender.hex()]
    if native["code"] or native["storage"] or native["nonce"] != nonce + 1:
        raise ValueError("trial writes exceeded the native principal boundary")
    _integer(native["balance"], label="trial result native balance")
    evm.validate_world({key: row for key, row in post.items() if key != sender.hex()})
    return {"receipt": receipt, "accounts": post}


def main():
    lock = Path(__file__).with_name("linux-x86_64-cp312.lock.txt")
    for line in lock.read_text(encoding="ascii").splitlines():
        name, required = line.split()[0].split("==")
        if version(name) != required:
            raise RuntimeError(f"Osaka trial dependency differs from lock: {name}")
    # EELS resolves cryptography's OpenSSL provider lazily on the first valid P-256 input.
    # Load the pinned provider with no input before restricting file opens and process calls.
    if not default_backend().elliptic_curve_supported(ec.SECP256R1()):
        raise RuntimeError("the pinned cryptography provider lacks P-256 support")
    setrlimit(RLIMIT_CORE, (0, 0))
    setrlimit(RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    setrlimit(RLIMIT_CPU, (12, 12))
    setrlimit(RLIMIT_FSIZE, (MAX_BYTES, MAX_BYTES))
    sandbox()
    raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Osaka trial request exceeds the frame bound")
    sys.stdout.buffer.write(canonical(execution(loads(raw))) + b"\n")


if __name__ == "__main__":
    main()
