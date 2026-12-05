"""Governed Prague v4 execution with certified Unix-second block time."""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from socket import socketpair
from subprocess import DEVNULL, Popen, SubprocessError
import sys
from time import monotonic

from cryptogenesis import native_accounts
from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _integer, _object

from . import evm, prague, prague_resource_execution, prague_temporal_intent
from .isolated_vm import WorkerUnavailable
from .prague_resource_execution import _validate_creation, validate_receipt


PROFILE = prague_temporal_intent.PROFILE


@lru_cache(maxsize=1)
def specification():
    directory = Path(__file__).parent
    files = ("prague_temporal_execution.py", "prague_temporal_worker.py", "prague_temporal_intent.py")
    return digest("sovereign-prague-certified-time-v4", {
        "predecessor": prague_resource_execution.specification(),
        "files": {name: sha256((directory / name).read_bytes()).hexdigest() for name in files},
    })


def dependencies():
    return prague.dependencies()


def _certified_timestamp(state, height):
    head = _object(state.get("certified_time"), {"timestamp", "slot", "height", "activation_height"},
                   "certified temporal block context")
    _integer(height, 1, label="temporal execution height")
    _integer(head["activation_height"], 0, height - 1, "prior certified-time activation height")
    _integer(head["height"], height, height, "matching certified temporal height")
    _integer(head["slot"], 1, label="certified elapsed slot")
    return _integer(head["timestamp"], 1, label="certified Unix timestamp")


def _exchange(request, lookup):
    deadline = monotonic() + prague._DEADLINE
    accessed = set()
    parent, child = socketpair()
    with parent, child, parent.makefile("rb") as stream:
        process = None
        try:
            program = Path(__file__).with_name("prague_temporal_worker.py")
            process = Popen([sys.executable, "-I", "-B", str(program)], stdin=child, stdout=child,
                            stderr=DEVNULL, close_fds=True, env={"LANG": "C"})
            child.close()
            reply = request
            for _ in range(prague.MAX_ADDRESSES + 1):
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError("Prague temporal worker deadline exceeded")
                parent.settimeout(remaining)
                parent.sendall(canonical(reply) + b"\n")
                line = stream.readline(MAX_BYTES + 2)
                if not line.endswith(b"\n"):
                    raise ValueError("incomplete Prague temporal worker frame")
                message = _object(loads(line[:-1]), label="Prague temporal worker frame")
                if set(message) == {"result"}:
                    if process.wait(timeout=max(0, deadline - monotonic())):
                        raise ValueError("Prague temporal worker failed")
                    return message["result"], accessed
                _object(message, {"read"}, "Prague temporal state read")
                address = message["read"]
                evm.hex_bytes(address, 20, exact=20, label="state address")
                if len(accessed) >= prague.MAX_ADDRESSES or address in accessed:
                    raise ValueError("Prague temporal worker violated the state read protocol")
                accessed.add(address)
                reply = {"row": lookup(address)}
        except (OSError, SubprocessError, ValueError) as error:
            raise WorkerUnavailable("isolated Prague temporal worker unavailable") from error
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()


def _execute(ledger, state, actor, action, message, height, *, static=False):
    from .runtime import ExecutionFailure

    timestamp = _certified_timestamp(state, height)
    compute, accounts = state["compute"], state["accounts"]
    records = compute.get("evm", {})
    origin = accounts[actor]
    if action == "evm_call":
        target = records.get(message["to"])
        if not target or evm.code_commitment(target["code"]) != message["code"]:
            raise LedgerError("EVM target differs from the exact signed runtime commitment")
    if message["value"] > origin["balance"]:
        raise LedgerError("insufficient native funds for the signed EVM message")
    prefix = evm.ADDRESS_PREFIX.hex()
    principals = {}

    def lookup(address):
        if not address.startswith(prefix):
            return records.get(address)
        number = int(address[len(prefix):], 16)
        name = actor if number == origin["compute_id"] else native_accounts.compute_name(accounts, number)
        if name is None:
            return None
        account = accounts[name]
        principals[address] = (name, account)
        return {"balance": account["balance"], "nonce": account["nonce"]}

    # A transaction sees the current native tip as its parent. A static query
    # evaluates the certified head, for which this interface has no parent tip.
    request = {"actor": origin["compute_id"], "chain": ledger.chain_id, "tip": None if static else ledger.tip,
               "height": height, "timestamp": timestamp, "static": static, "message": message}
    result, accessed = _exchange(request, lookup)
    if result == {"limit": True}:
        raise ExecutionFailure("Prague resource message exceeds its state-access or output budget")
    try:
        _object(result, {"records", "balances", "receipt"}, "Prague resource execution result")
        receipt = _object(result["receipt"], label="Prague resource receipt")
        validate_receipt(receipt, action)
        if receipt["gas_used"] > message["gas"]:
            raise LedgerError("Prague resource effects exceed the signed gas reservation")
        if action == "evm_call" and receipt["address"] != message["to"]:
            raise LedgerError("Prague call receipt changes the signed destination")
        changed = _object(result["records"], label="updated Prague resource records")
        balances = _object(result["balances"], label="updated native balances")
        if (len(changed) > prague.MAX_RECORDS or not changed.keys() <= accessed or not balances.keys() <= principals.keys()
                or any(address.startswith(prefix) for address in changed)
                or ((static or receipt["outcome"] != "success") and (changed or balances))):
            raise LedgerError("Prague resource effects exceed the read set or modify a static or failed message")
        if receipt["outcome"] != "success" or static:
            return receipt
        total = 0
        for address, record in changed.items():
            if record is not None:
                evm.validate_world({address: record})
            before = records.get(address)
            if record == before:
                raise LedgerError("Prague worker returned a redundant state delta")
            total += (record or {}).get("balance", 0) - (before or {}).get("balance", 0)
        for address, value in balances.items():
            name, account = principals[address]
            delta = _integer(value, label="Prague native balance") - account["balance"]
            if not delta or (delta < 0 and (actor != name or -delta > message["value"])):
                raise LedgerError("Prague effects exceeded the signed native debit")
            if delta > 0 and not ledger._account_ready(account, set(state["retired_families"])):
                raise ExecutionFailure("native EVM recipient has no active ownership policy")
            total += delta
        if total:
            raise LedgerError("Prague resource effects failed native currency reconciliation")
        if action == "evm_create":
            _validate_creation(receipt, changed, records, origin)
    except LedgerError as error:
        raise WorkerUnavailable("Prague temporal worker returned invalid effects") from error

    world = compute.setdefault("evm", {})
    for address, record in changed.items():
        if record is None:
            del world[address]
        else:
            world[address] = record
    for address, value in balances.items():
        principals[address][1]["balance"] = value
    return receipt


def apply(ledger, state, actor, action, data, height):
    message = prague_temporal_intent.prepare(action, data)
    receipt = _execute(ledger, state, actor, action, message, height)
    return receipt, receipt["gas_used"], []


def query(ledger, actor, address, code, data, *, gas=100_000):
    config = ledger.compute_config()
    if not config or config.get("evm") != PROFILE:
        raise LedgerError("Prague certified-time message execution is disabled")
    message = evm.intent("evm_call", {"to": address, "code": code, "data": data, "gas": gas, "value": 0})
    return _execute(ledger, ledger._state, actor, "evm_call", message, ledger.height, static=True)
