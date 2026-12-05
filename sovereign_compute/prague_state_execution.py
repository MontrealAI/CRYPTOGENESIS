"""Isolated Prague messages over an authenticated, incrementally read slot store."""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from socket import socketpair
from subprocess import DEVNULL, Popen, SubprocessError
import sys
from time import monotonic

from cryptogenesis import evm_storage, native_accounts
from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.evm_storage_tree import SlotTree
from cryptogenesis.ledger import LedgerError, _integer, _object

from . import evm, prague, prague_resource_execution, prague_state_intent, prague_temporal_execution
from .isolated_vm import WorkerUnavailable

PROFILE = prague_state_intent.PROFILE
MAX_STATE_REPLY_BYTES = MAX_BYTES


@lru_cache(maxsize=1)
def specification():
    root = Path(__file__).parent.parent
    files = (
        "cryptogenesis/evm_storage_tree.py", "cryptogenesis/evm_storage.py",
        "sovereign_compute/prague_state_execution.py", "sovereign_compute/prague_state_worker.py",
        "sovereign_compute/prague_state_intent.py",
    )
    return digest("sovereign-prague-authenticated-storage-v5", {
        "predecessor": prague_temporal_execution.specification(),
        "files": {name: sha256((root / name).read_bytes()).hexdigest() for name in files},
        "slot_reads": prague_state_intent.MAX_SLOT_READS,
        "slot_writes": prague_state_intent.MAX_SLOT_WRITES,
        "state_reply_bytes": MAX_STATE_REPLY_BYTES,
    })


def dependencies():
    return prague.dependencies()


def _exchange(request, account_lookup, slot_lookup):
    deadline = monotonic() + prague._DEADLINE
    accounts, slots = set(), set()
    remaining_bytes = MAX_STATE_REPLY_BYTES
    parent, child = socketpair()
    with parent, child, parent.makefile("rb") as stream:
        process = None
        try:
            worker = Path(__file__).with_name("prague_state_worker.py")
            process = Popen([sys.executable, "-I", "-B", str(worker)], stdin=child, stdout=child,
                            stderr=DEVNULL, close_fds=True, env={"LANG": "C"})
            child.close()
            encoded = canonical(request) + b"\n"
            for _ in range(prague.MAX_ADDRESSES + prague_state_intent.MAX_SLOT_READS + 1):
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError("authenticated Prague worker deadline exceeded")
                parent.settimeout(remaining)
                parent.sendall(encoded)
                line = stream.readline(MAX_BYTES + 2)
                if not line.endswith(b"\n"):
                    raise ValueError("incomplete authenticated Prague worker frame")
                message = _object(loads(line[:-1]), label="authenticated Prague worker frame")
                if set(message) == {"result"}:
                    if process.wait(timeout=max(0, deadline - monotonic())):
                        raise ValueError("authenticated Prague worker failed")
                    return message["result"], accounts, slots
                if set(message) == {"read"}:
                    address = message["read"]
                    evm.hex_bytes(address, 20, exact=20, label="account read address")
                    if address in accounts or len(accounts) >= prague.MAX_ADDRESSES:
                        raise ValueError("unexpected authenticated Prague account read")
                    accounts.add(address)
                    reply = {"row": account_lookup(address)}
                else:
                    _object(message, {"slot"}, "Prague slot request")
                    coordinate = message["slot"]
                    if type(coordinate) is not list or len(coordinate) != 2:
                        raise ValueError("invalid authenticated Prague slot coordinate")
                    address, key = coordinate
                    raw = evm.hex_bytes(address, 20, exact=20, label="slot account address")
                    evm.hex_bytes(key, 32, exact=32, label="slot read key")
                    pair = (address, key)
                    if (address not in accounts or raw.startswith(evm.ADDRESS_PREFIX) or pair in slots
                            or len(slots) >= prague_state_intent.MAX_SLOT_READS):
                        raise ValueError("unexpected authenticated Prague slot read")
                    slots.add(pair)
                    reply = {"word": slot_lookup(address, key)}
                encoded = canonical(reply) + b"\n"
                remaining_bytes -= len(encoded)
                if remaining_bytes < 0:
                    raise ValueError("authenticated Prague state replies exceed the broker budget")
            raise ValueError("authenticated Prague worker exhausted the exchange")
        except (OSError, SubprocessError, ValueError) as error:
            raise WorkerUnavailable("isolated authenticated Prague worker unavailable") from error
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()


def _validated_delta(changed, accounts, access, records):
    if (len(changed) > prague.MAX_RECORDS or not changed.keys() <= accounts
            or any(address.startswith(evm.ADDRESS_PREFIX.hex()) for address in changed)):
        raise LedgerError("Prague account writes exceed the read set")
    total_words = 0
    converted = {}
    for address, change in changed.items():
        before = records.get(address)
        if change is None:
            # Prague cannot self-destruct an account that already contained state
            # in the predecessor. A touched empty predecessor can be removed.
            if before is None or any(before[key] for key in ("nonce", "balance", "code", "storage")):
                raise LedgerError("Prague cannot delete a populated predecessor account")
            converted[address] = None
            continue
        _object(change, {"balance", "nonce", "code", "slots"}, "authenticated Prague account delta")
        words = _object(change["slots"], label="authenticated Prague slot writes")
        total_words += len(words)
        if total_words > prague_state_intent.MAX_SLOT_WRITES:
            raise LedgerError("Prague slot writes exceed the operation budget")
        tree = SlotTree() if before is None else before["storage"]
        for key, value in words.items():
            if (address, key) not in access:
                raise LedgerError("Prague slot write has no authenticated predecessor read")
            if value is not None and not any(evm.hex_bytes(value, 32, exact=32, label="slot word")):
                raise LedgerError("Prague slot deletion must omit a zero word")
            if tree.get(key) == value:
                raise LedgerError("Prague worker returned an unchanged slot")
            tree = tree.write(key, value)
        record = {"balance": change["balance"], "nonce": change["nonce"], "code": change["code"], "storage": tree}
        evm_storage.validate_record(address, record)
        if before is not None and not words and all(before[k] == record[k] for k in ("balance", "nonce", "code")):
            raise LedgerError("Prague worker returned an unchanged account")
        converted[address] = record
    return converted


def _execute(ledger, state, actor, action, message, height, *, static=False):
    from .runtime import ExecutionFailure

    timestamp = prague_temporal_execution._certified_timestamp(state, height)
    accounts, records = state["accounts"], state["compute"]["evm"]
    origin = accounts[actor]
    if action == "evm_call":
        target = records.get(message["to"])
        if not target or evm.code_commitment(target["code"]) != message["code"]:
            raise LedgerError("EVM target differs from the exact signed runtime commitment")
    if message["value"] > origin["balance"]:
        raise LedgerError("insufficient native funds for the signed EVM message")
    prefix = evm.ADDRESS_PREFIX.hex()
    principals = {}

    def account_lookup(address):
        if not address.startswith(prefix):
            record = records.get(address)
            if record is None:
                return None
            return {"balance": record["balance"], "nonce": record["nonce"], "code": record["code"],
                    "storage_count": len(record["storage"])}
        number = int(address[len(prefix):], 16)
        name = actor if number == origin["compute_id"] else native_accounts.compute_name(accounts, number)
        if name is None:
            return None
        account = accounts[name]
        principals[address] = account
        return {"balance": account["balance"], "nonce": account["nonce"]}

    def slot_lookup(address, key):
        row = records.get(address)
        return None if row is None else row["storage"].get(key)

    request = {"actor": origin["compute_id"], "chain": ledger.chain_id,
               "tip": None if static else ledger.tip, "height": height, "timestamp": timestamp,
               "static": static, "message": message}
    result, accessed, slots = _exchange(request, account_lookup, slot_lookup)
    if result == {"limit": True}:
        raise ExecutionFailure("Prague message exceeds the authenticated state or output operation budget")
    try:
        _object(result, {"records", "balances", "receipt"}, "authenticated Prague execution result")
        receipt = _object(result["receipt"], label="authenticated Prague receipt")
        prague_resource_execution.validate_receipt(receipt, action)
        if receipt["gas_used"] > message["gas"]:
            raise LedgerError("Prague execution exceeds the signed gas reservation")
        if action == "evm_call" and receipt["address"] != message["to"]:
            raise LedgerError("Prague receipt changes the signed destination")
        changed = _object(result["records"], label="authenticated Prague account writes")
        balances = _object(result["balances"], label="native Prague balance writes")
        if (not balances.keys() <= principals.keys()
                or ((static or receipt["outcome"] != "success") and (changed or balances))):
            raise LedgerError("Prague effects modify unproved accounts, a static query, or a failed message")
        if receipt["outcome"] != "success" or static:
            return receipt
        effects = _validated_delta(changed, accessed, slots, records)
        total = sum((record or {}).get("balance", 0) - (records.get(address) or {}).get("balance", 0)
                    for address, record in effects.items())
        for address, value in balances.items():
            account = principals[address]
            delta = _integer(value, label="Prague native balance") - account["balance"]
            if not delta or (delta < 0 and (account is not origin or -delta > message["value"])):
                raise LedgerError("Prague effects exceed the signed native debit")
            if delta > 0 and not ledger._account_ready(account, set(state["retired_families"])):
                raise ExecutionFailure("native EVM recipient has no active ownership policy")
            total += delta
        if total:
            raise LedgerError("Prague effects violate native currency conservation")
        if action == "evm_create":
            prague_resource_execution._validate_creation(receipt, effects, records, origin)
            predecessor = records.get(receipt["address"])
            if predecessor is not None and len(predecessor["storage"]):
                raise LedgerError("CREATE receipt cannot replace populated storage")
    except ValueError as error:
        raise WorkerUnavailable("authenticated Prague worker returned invalid effects") from error

    for address, record in effects.items():
        if record is None:
            del records[address]
        else:
            records[address] = record
    for address, value in balances.items():
        principals[address]["balance"] = value
    return receipt


def apply(ledger, state, actor, action, data, height):
    message = prague_state_intent.prepare(action, data)
    receipt = _execute(ledger, state, actor, action, message, height)
    return receipt, receipt["gas_used"], []


def query(ledger, actor, address, code, data, *, gas=100_000):
    if (ledger.compute_config() or {}).get("evm") != PROFILE:
        raise LedgerError("authenticated-storage Prague execution is disabled")
    message = evm.intent("evm_call", {"to": address, "code": code, "data": data, "gas": gas, "value": 0})
    return _execute(ledger, ledger._state, actor, "evm_call", message, ledger.height, static=True)
