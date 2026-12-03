"""Governed Prague message profiles and the bounded predecessor-state interface."""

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

from . import evm
from .isolated_vm import WorkerUnavailable


PROFILE = "eels-prague-sparse-message-v2"
MAX_ADDRESSES = 128
MAX_RECORDS = 24
_DEADLINE = 17


def dependencies():
    lock = Path(__file__).with_name("prague-requirements.txt").read_text(encoding="utf-8")
    return digest("sovereign-prague-dependency-list-v1", lock)


@lru_cache(maxsize=1)
def specification():
    directory = Path(__file__).parent
    files = ("prague.py", "prague_worker.py", "vm_worker.py")
    return digest("sovereign-prague-sparse-adapter-v2", {
        "predecessor": evm.specification(),
        "files": {name: sha256((directory / name).read_bytes()).hexdigest() for name in files},
    })


def active_profile(state):
    descriptor = state.get("evolution_registry", {}).get("active", {}).get("evm")
    if descriptor and descriptor["implementation"] == PROFILE and descriptor["specification"] == specification():
        return PROFILE
    if evm.admitted(state):
        return evm.PROFILE
    return None


def inputs(profile, data):
    if profile == PROFILE:
        if data.get("runtime") != PROFILE:
            raise LedgerError("sign the exact active Prague runtime profile")
        return {key: value for key, value in data.items() if key != "runtime"}
    return data


def _exchange(request, lookup):
    """The isolated worker may request only individual predecessor account rows."""
    deadline = monotonic() + _DEADLINE
    accessed = set()
    parent, child = socketpair()
    with parent, child, parent.makefile("rb") as stream:
        process = None
        try:
            process = Popen([sys.executable, "-I", "-B", str(Path(__file__).with_name("prague_worker.py"))],
                            stdin=child, stdout=child, stderr=DEVNULL, close_fds=True, env={"LANG": "C"})
            child.close()
            reply = request
            for _ in range(MAX_ADDRESSES + 1):
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError("Prague worker deadline exceeded")
                parent.settimeout(remaining)
                parent.sendall(canonical(reply) + b"\n")
                line = stream.readline(MAX_BYTES + 2)
                if not line.endswith(b"\n"):
                    raise ValueError("incomplete Prague worker frame")
                message = _object(loads(line[:-1]), label="Prague worker frame")
                if set(message) == {"result"}:
                    if process.wait(timeout=max(0, deadline - monotonic())):
                        raise ValueError("Prague worker exited before completing its response")
                    return message["result"], accessed
                _object(message, {"read"}, "Prague state read")
                address = message["read"]
                evm.hex_bytes(address, 20, exact=20, label="state address")
                if len(accessed) >= MAX_ADDRESSES or address in accessed:
                    raise ValueError("Prague worker violated the state read protocol")
                accessed.add(address)
                reply = {"row": lookup(address)}
        except (OSError, SubprocessError, ValueError) as error:
            raise WorkerUnavailable("isolated sparse Prague worker unavailable") from error
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()


def _execute(ledger, state, actor, data, height, *, static=False):
    from .runtime import ExecutionFailure

    compute, accounts = state["compute"], state["accounts"]
    records = compute.get("evm", {})
    origin = accounts[actor]
    if "to" in data:
        target = records.get(data["to"])
        if not target or evm.code_commitment(target["code"]) != data["code"]:
            raise LedgerError("EVM target differs from the exact signed runtime commitment")
    if data["value"] > origin["balance"]:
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

    request = {"actor": origin["compute_id"], "chain": ledger.chain_id, "tip": ledger.tip,
               "height": height, "static": static, "message": data}
    result, accessed = _exchange(request, lookup)
    if result == {"limit": True}:
        raise ExecutionFailure("Prague message exceeds the bounded state-access or output budget")
    try:
        _object(result, {"records", "balances", "receipt"}, "sparse Prague execution result")
        receipt = result["receipt"]
        evm.validate_output(receipt)
        changed = _object(result["records"], label="updated Prague records")
        balances = _object(result["balances"], label="updated native balances")
        if (len(changed) > MAX_RECORDS or not changed.keys() <= accessed or not balances.keys() <= principals.keys()
                or any(address.startswith(prefix) for address in changed)
                or ((static or receipt["outcome"] != "success") and (changed or balances))):
            raise LedgerError("Prague effects exceed the read set or modify a static or failed message")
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
            if not delta or (delta < 0 and (actor != name or -delta > data["value"])):
                raise LedgerError("Prague effects exceeded the signed native debit")
            if delta > 0 and not ledger._account_ready(account, set(state["retired_families"])):
                raise ExecutionFailure("native EVM recipient has no active ownership policy")
            total += delta
        if total:
            raise LedgerError("Prague effects failed native currency reconciliation")
    except LedgerError as error:
        raise WorkerUnavailable("sparse Prague worker returned invalid effects") from error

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
    from . import native

    message = evm.intent(action, data)
    order = data["first"] if action == "evm_wasm_atomic" else None
    used, events = 0, []
    if order == "wasm":
        _, used, events = native._run(ledger, state, actor, "invoke", data["wasm"], height)
    receipt = _execute(ledger, state, actor, message, height)
    if order == "evm" and receipt["outcome"] == "success":
        _, used, events = native._run(ledger, state, actor, "invoke", data["wasm"], height)
    return receipt, used + receipt["gas_used"], events


def query(ledger, actor, address, code, data, *, gas=100_000):
    config = ledger.compute_config()
    if config and config.get("evm") == evm.PROFILE:
        return evm.query(ledger, actor, address, code, data, gas=gas)
    if not config or config.get("evm") != PROFILE:
        raise LedgerError("Prague message execution is disabled")
    message = evm.intent("evm_call", {"to": address, "code": code, "data": data, "gas": gas, "value": 0})
    return _execute(ledger, ledger._state, actor, message, ledger.height + 1, static=True)
