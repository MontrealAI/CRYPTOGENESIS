"""Isolated TEST v6 capacity worker. Authenticated v5 slot engine, signed block/message gas."""

from importlib.metadata import version
from pathlib import Path
from resource import RLIMIT_AS, RLIMIT_CORE, RLIMIT_CPU, RLIMIT_FSIZE, setrlimit
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ethereum.prague import state as world
from ethereum.prague.fork_types import Account, Address
from ethereum.prague.transactions import LegacyTransaction
from ethereum.prague.trie import Trie, copy_trie
from ethereum.prague.utils.message import prepare_message
from ethereum.prague.vm import BlockEnvironment, TransactionEnvironment
from ethereum.prague.vm.interpreter import process_message_call
from ethereum_types.bytes import Bytes0, Bytes32
from ethereum_types.numeric import U64, U256, Uint

from cryptogenesis.codec import MAX_BYTES, MAX_INT, canonical
from cryptogenesis.ledger import _integer, _object
from sovereign_compute import evm, prague, prague_resources
from sovereign_compute.prague_state_intent import MAX_SLOT_READS, MAX_SLOT_WRITES
from sovereign_compute.evm_worker import native_account, unhex
from sovereign_compute.prague_worker import AccountRows, StateLimit, _receive, _send
from sovereign_compute.vm_worker import sandbox


ZERO_WORD = U256(0)


class SlotRows(dict):
    """Snapshot-local overrides of an authenticated, lazily fetched slot set."""

    def __init__(self, original, count, overrides=()):
        super().__init__(overrides)
        self.original = original
        self.count = count

    def get(self, key, default=None):
        current = dict.get(self, key)
        if current is None:
            current = self.original(key)
        return current if current else default

    def __contains__(self, key):
        return self.get(key) is not None

    def __setitem__(self, key, value):
        self.count += int(bool(value)) - int(key in self)
        dict.__setitem__(self, key, value)

    def __delitem__(self, key):
        if key not in self:
            raise KeyError(key)
        self.count -= 1
        dict.__setitem__(self, key, ZERO_WORD)

    def __eq__(self, other):
        # EELS discards an empty storage trie after SSTORE. Count all live slots,
        # including unchanged slots that have never entered this worker.
        if type(other) is dict and not other:
            return self.count == 0
        return NotImplemented

    def __copy__(self):
        # The original cache is immutable from an execution frame's perspective.
        return SlotRows(self.original, self.count, self)


def read_predecessor_word(raw):
    if raw is None:
        return ZERO_WORD
    evm.hex_bytes(raw, 32, exact=32, label="predecessor storage word")
    value = U256(int(raw, 16))
    if value == ZERO_WORD:
        raise ValueError("zero predecessor words must be absent")
    return value


class SparseMessageState(world.State):
    """Enough of the pinned EELS trie interface for one bounded message."""

    def __init__(self, lookup_account, lookup_slot):
        super().__init__()
        self.lookup_account = lookup_account
        self.lookup_slot = lookup_slot
        self.initial = {}
        self.original_slots = {}
        self.slot_reads = 0
        self.materialized = 0
        self._main_trie._data = AccountRows(self.load)

    def original_value(self, address, key):
        slots = self.original_slots.setdefault(address, {})
        if key not in slots:
            if self.slot_reads == MAX_SLOT_READS:
                raise StateLimit
            self.slot_reads += 1
            word = read_predecessor_word(self.lookup_slot(address.hex(), key.hex()))
            predecessor = self.initial[address]
            if word and (predecessor is None or not predecessor["storage_count"]):
                raise ValueError("predecessor word contradicts authenticated account metadata")
            slots[key] = word
        return slots[key]

    def load(self, address):
        if address in self.initial:
            return
        if len(self.initial) == prague.MAX_ADDRESSES:
            raise StateLimit
        row = self.lookup_account(address.hex())
        self.initial[address] = row
        if row is None:
            return
        storage = None
        if not address.startswith(evm.ADDRESS_PREFIX):
            self.materialized += 1
            if self.materialized > prague.MAX_RECORDS:
                raise StateLimit
            count = _integer(row["storage_count"], 0, label="predecessor storage count")
            if count:
                storage = Trie(secured=True, default=ZERO_WORD,
                               _data=SlotRows(lambda key: self.original_value(address, key), count))
        account = Account(Uint(row["nonce"]), U256(row["balance"]), unhex(row.get("code", "")))
        for main, tries in (*self._snapshots, (self._main_trie, self._storage_tries)):
            dict.__setitem__(main._data, address, account)
            if storage is not None:
                tries[address] = copy_trie(storage)

    def changed_slots(self, address, before):
        trie = self._storage_tries.get(address)
        current = {} if trie is None else trie._data
        count = 0 if before is None else before["storage_count"]
        if isinstance(current, SlotRows):
            candidates = current.keys()
        else:
            # After the last initialized word is deleted, EELS can replace a
            # sparse trie with an ordinary empty/new trie. Every formerly live
            # key must have been fetched before it could be deleted.
            loaded = self.original_slots.get(address, {})
            if sum(bool(value) for value in loaded.values()) != count:
                raise StateLimit
            candidates = current.keys() | loaded.keys()
        delta = {}
        for key in sorted(candidates):
            value = current.get(key, ZERO_WORD)
            original = self.original_value(address, key)
            if value != original:
                delta[key.hex()] = f"{int(value):064x}" if value else None
        return delta

    def effects(self, origin):
        records, balances = {}, {}
        # The write budget counts net persistent slot entries. Message gas
        # bounds intermediate writes, including writes in rolled-back frames.
        slot_writes = 0
        for address, before in self.initial.items():
            account = dict.get(self._main_trie._data, address)
            if address.startswith(evm.ADDRESS_PREFIX):
                if account is None and not (before and before["balance"]):
                    continue
                if (not before or account is None or account.code
                        or int(account.nonce) != before["nonce"] + (address == origin)
                        or int(account.balance) > MAX_INT):
                    raise StateLimit
                if int(account.balance) != before["balance"]:
                    balances[address.hex()] = int(account.balance)
                continue
            after = None
            if account and (account.balance or account.nonce or account.code):
                balance, nonce = int(account.balance), int(account.nonce)
                if ((balance and not account.code) or len(account.code) > evm.MAX_CODE_BYTES
                        or max(balance, nonce) > MAX_INT):
                    raise StateLimit
                slots = self.changed_slots(address, before)
                slot_writes += len(slots)
                if slot_writes > MAX_SLOT_WRITES:
                    raise StateLimit
                after = {"balance": balance, "nonce": nonce, "code": account.code.hex(), "slots": slots}
                if (before is not None and not slots
                        and all(after[key] == before[key] for key in ("balance", "nonce", "code"))):
                    continue
            if after != before:
                if len(records) == prague.MAX_RECORDS:
                    raise StateLimit
                records[address.hex()] = after
        return records, balances


def transition(request, lookup_account, lookup_slot):
    _object(request, {"actor", "chain", "tip", "height", "timestamp", "static", "message", "block_gas"},
            "sparse Prague worker request")
    height = _integer(request["height"], 1, label="sparse execution height")
    timestamp = _integer(request["timestamp"], 1, label="certified Unix timestamp")
    state = SparseMessageState(lookup_account, lookup_slot)
    origin = native_account(request["actor"])
    message = request["message"]
    zero = Bytes32(bytes(32))
    beneficiary = Address(bytes(20))
    hashes = [zero] * min(256, height)
    if request["tip"] is not None:
        hashes[-1] = Bytes32(unhex(request["tip"][:64]))
    block = BlockEnvironment(U64(int(request["chain"][:16], 16)), state, Uint(_integer(request["block_gas"],1,label="admitted block gas")),
                             hashes, beneficiary, Uint(height), Uint(0), U256(timestamp), zero, U64(0), zero)
    gas = Uint(_integer(message["gas"],1,request["block_gas"],"admitted message gas"))
    environment = TransactionEnvironment(origin, Uint(0), gas, {beneficiary}, set(), world.TransientStorage(),
                                         (), (), None, None, [])
    creating = "to" not in message
    destination = Bytes0(b"") if creating else Address(unhex(message["to"]))
    nonce = world.get_account(state, origin).nonce
    world.increment_nonce(state, origin)
    transaction = LegacyTransaction(U256(nonce), Uint(0), gas, destination, U256(message["value"]),
                                    unhex(message["data"]), U256(0), U256(0), U256(0))
    call = prepare_message(block, environment, transaction)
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

    def lookup_account(address):
        _send({"read": address})
        return _object(_receive(), {"row"}, "sparse account reply")["row"]

    def lookup_slot(address, key):
        _send({"slot": [address, key]})
        return _object(_receive(), {"word"}, "sparse slot reply")["word"]

    try:
        result = transition(_receive(), lookup_account, lookup_slot)
    except StateLimit:
        result = {"limit": True}
    _send({"result": result})


if __name__ == "__main__":
    main()
