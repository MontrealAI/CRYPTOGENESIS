"""Dedicated TEST worker for EELS 2.20.0. No ambient Python site packages."""

from hashlib import file_digest, sha256
import os
from pathlib import Path
from resource import RLIMIT_AS, RLIMIT_CORE, RLIMIT_CPU, RLIMIT_FSIZE, setrlimit
import sys

def check_dependencies(root):
    h = sha256()
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if path.is_symlink() or path.suffix == ".pyc":
            raise RuntimeError("unexpected link or cached bytecode")
        if not path.is_file():
            continue
        if relative.parts[0] == "bin" or (relative.parts[0].endswith(".dist-info")
                and path.name in {"RECORD", "INSTALLER", "REQUESTED", "direct_url.json"}):
            continue
        h.update(relative.as_posix().encode() + b"\x00")
        with path.open("rb") as f:
            h.update(file_digest(f, "sha256").digest())
    if h.hexdigest() != "0dfba1f163c5e8edd2a236352be5c4f1bd91c29864f9cb89bda9b85affefca0e":
        raise RuntimeError("unrecognized EELS installation")


if __name__ != "__main__" or len(sys.argv) != 3 or not sys.flags.isolated or not sys.flags.no_site:
    raise RuntimeError("fork worker requires its isolated launcher")
check_dependencies(Path(sys.argv[1]))
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), sys.argv[1]]
from sovereign_compute import forks
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.asymmetric import ec

if sys.argv[2] == forks.OSAKA:
    from ethereum.forks.osaka import state as world
    from ethereum.forks.osaka.fork_types import Account, Address
    from ethereum.forks.osaka.transactions import LegacyTransaction
    from ethereum.forks.osaka.trie import Trie, copy_trie
    from ethereum.forks.osaka.utils.message import prepare_message
    from ethereum.forks.osaka.vm import BlockEnvironment, TransactionEnvironment
    from ethereum.forks.osaka.vm.interpreter import process_message_call
elif sys.argv[2] == forks.WARM:
    from ethereum.forks.prague import state as world
    from ethereum.forks.prague.fork_types import Account, Address
    from ethereum.forks.prague.transactions import LegacyTransaction
    from ethereum.forks.prague.trie import Trie, copy_trie
    from ethereum.forks.prague.utils.message import prepare_message
    from ethereum.forks.prague.vm import BlockEnvironment, TransactionEnvironment
    from ethereum.forks.prague.vm.interpreter import process_message_call
else:
    raise RuntimeError("unknown fork")
from ethereum_types.bytes import Bytes, Bytes0, Bytes32
from ethereum_types.numeric import U64, U256, Uint

from cryptogenesis.codec import MAX_BYTES, MAX_INT, canonical, loads
from sovereign_compute import evm, prague
unhex = bytes.fromhex
from sovereign_compute.vm_worker import sandbox


class StateLimit(Exception):
    """The message exceeded a deterministic profile budget."""


class AccountRows(dict):
    """EELS accesses its account trie via get, membership, assignment and copy."""

    def __init__(self, load, rows=()):
        super().__init__(rows)
        self.load = load

    def get(self, key, default=None):
        self.load(key)
        return super().get(key, default)

    def __contains__(self, key):
        self.load(key)
        return super().__contains__(key)

    def __setitem__(self, key, value):
        self.load(key)
        super().__setitem__(key, value)

    def __copy__(self):
        return AccountRows(self.load, self)


class MessageState(world.State):
    def __init__(self, lookup):
        super().__init__()
        self.lookup = lookup
        self.initial = {}
        self.materialized = 0
        self._main_trie._data = AccountRows(self.load)

    def load(self, address):
        if address in self.initial:
            return
        if len(self.initial) == prague.MAX_ADDRESSES:
            raise StateLimit
        row = self.lookup(address.hex())
        self.initial[address] = row
        if row is None:
            return
        is_native = address.startswith(evm.ADDRESS_PREFIX)
        if not is_native:
            self.materialized += 1
            if self.materialized > prague.MAX_RECORDS:
                raise StateLimit
        account = Account(Uint(row["nonce"]), U256(row["balance"]), unhex(row.get("code", "")))
        words = {Bytes32(unhex(slot)): U256(int(value, 16)) for slot, value in row.get("storage", {}).items()}
        storage = Trie(secured=True, default=U256(0), _data=words)
        # First access precedes any mutation of the address. Its predecessor row
        # therefore belongs in every open frame, including the SSTORE gas baseline.
        # In the pinned engine message targets (also delegate/storage contexts)
        # and CREATE collision candidates resolve the account before storage.
        for main, tries in (*self._snapshots, (self._main_trie, self._storage_tries)):
            dict.__setitem__(main._data, address, account)
            if words:
                tries[address] = copy_trie(storage)

    def effects(self, origin):
        records, balances = {}, {}
        for target, before in self.initial.items():
            account = self._main_trie._data.get(target)
            if target.startswith(evm.ADDRESS_PREFIX):
                if account is None and not (before and before["balance"]):
                    continue
                if (not before or account is None or account.code
                        or int(account.nonce) != before["nonce"] + (target == origin)
                        or int(account.balance) > MAX_INT):
                    raise StateLimit
                if int(account.balance) != before["balance"]:
                    balances[target.hex()] = int(account.balance)
                continue
            after = None
            if account and (account.balance or account.nonce or account.code):
                trie = self._storage_tries.get(target)
                words = {slot.hex(): f"{int(value):064x}" for slot, value in trie._data.items()} if trie else {}
                balance, nonce = int(account.balance), int(account.nonce)
                if ((balance and not account.code) or len(words) > evm.MAX_SLOTS
                        or len(account.code) > evm.MAX_CODE_BYTES or max(balance, nonce) > MAX_INT):
                    raise StateLimit
                after = {"balance": balance, "nonce": nonce, "code": account.code.hex(),
                         "storage": words}
            if after != before:
                if len(records) == prague.MAX_RECORDS:
                    raise StateLimit
                records[target.hex()] = after
        return records, balances


def transition(request, lookup):
    state = MessageState(lookup)
    origin = Address(unhex(evm.native_address(request["actor"])))
    message = request["message"]
    zero = Bytes32(b"\x00" * 32)
    hashes = [zero] * min(256, request["height"])
    if hashes:
        hashes[-1] = Bytes32(unhex(request["tip"][:64]))
    block = BlockEnvironment(U64(int(request["chain"][:16], 16)), state, Uint(evm.MAX_GAS), hashes,
                             Address(b"\x00" * 20), Uint(request["height"]), Uint(0),
                             U256(request["height"]), zero, U64(0), zero)
    gas = Uint(message["gas"])
    environment = TransactionEnvironment(origin, Uint(0), gas, {block.coinbase}, set(), world.TransientStorage(),
                                         (), (), None, None)
    to = Address(unhex(message["to"])) if "to" in message else Bytes0(b"")
    nonce = world.get_account(state, origin).nonce
    world.increment_nonce(state, origin)
    tx = LegacyTransaction(U256(nonce), Uint(0), gas, to, U256(message["value"]), unhex(message["data"]),
                           U256(0), U256(0), U256(0))
    call = prepare_message(block, environment, tx)
    call.is_static = request["static"]
    result = process_message_call(call)
    for deleted in sorted(result.accounts_to_delete):
        world.destroy_account(state, deleted)
    output = bytes(result.return_data)
    logs = [{"address": entry.address.hex(), "topics": [topic.hex() for topic in entry.topics], "data": entry.data.hex()}
            for entry in result.logs]
    if (len(output) > evm.MAX_RETURN_BYTES or len(logs) > 64
            or any(len(entry["data"]) > evm.MAX_LOG_BYTES for entry in logs)
            or len(canonical(logs)) > evm.MAX_LOG_BYTES):
        raise StateLimit
    records, balances = ({}, {}) if result.error else state.effects(origin)
    return {"records": records, "balances": balances,
            "receipt": {"address": call.current_target.hex(), "outcome": "reverted" if result.error else "success",
                        "output": output.hex(), "logs": logs, "gas_used": int(gas) - int(result.gas_left)}}


def _receive():
    frame = sys.stdin.buffer.readline(MAX_BYTES + 2)
    if not frame.endswith(b"\n"):
        raise ValueError("incomplete predecessor-state reply")
    return loads(frame[:-1])


def _send(frame):
    stream = memoryview(canonical(frame) + b"\n")
    while stream:
        stream = stream[os.write(1, stream):]


def main():
    if not default_backend().elliptic_curve_supported(ec.SECP256R1()):
        raise RuntimeError("P-256 provider unavailable")
    setrlimit(RLIMIT_CORE, (0, 0))
    setrlimit(RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    setrlimit(RLIMIT_CPU, (36, 36))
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
