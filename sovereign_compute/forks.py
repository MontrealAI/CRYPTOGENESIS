"""Opt-in TEST successors. The v2 adapter stays byte-identical for historical replay."""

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

from . import evm, prague
from .isolated_vm import WorkerUnavailable


WARM = "eels-prague-warm-test-v1"
OSAKA = "eels-osaka-warm-test-v1"
PROFILES = (WARM, OSAKA)
P256 = f"{256:040x}"
MAX_RECORDS = prague.MAX_RECORDS
MAX_ADDRESSES = prague.MAX_ADDRESSES
_DEADLINE = 55


@lru_cache(maxsize=1)
def dependencies():
    return digest("sovereign-fork-requirements-v1", Path(__file__).with_name("fork-requirements.txt").read_text())


@lru_cache(maxsize=2)
def specification(profile):
    if profile not in PROFILES:
        raise LedgerError("unknown execution profile")
    files = ("forks.py", "fork_worker.py")
    return digest("sovereign-test-fork-v1", {
        "profile": profile, "baseline": prague.specification(), "dependencies": dependencies(),
        "files": {name: sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in files},
    })


def matches(descriptor):
    name = descriptor.get("implementation")
    return (name in PROFILES and descriptor.get("dependencies") == dependencies()
            and descriptor.get("specification") == specification(name)
            and "interpreter" not in descriptor and "reservation" not in descriptor)


def validate_edge(previous, successor):
    predecessor = previous["implementation"]
    if (not matches(successor) or not (
            (successor["implementation"] == WARM and predecessor == prague.PROFILE
             and previous["specification"] == prague.specification()
             and previous["dependencies"] == prague.dependencies())
            or (successor["implementation"] == OSAKA and predecessor == WARM and matches(previous)))):
        raise LedgerError("unreviewed fork dependency, specification or predecessor")


def active(state):
    descriptor = state.get("evolution_registry", {}).get("active", {}).get("evm", {})
    if descriptor.get("implementation") in PROFILES:
        if not matches(descriptor):
            raise LedgerError("unrecognized active TEST fork descriptor")
        return descriptor["implementation"]


def inputs(profile, data):
    if profile not in PROFILES or data.get("runtime") != profile:
        raise LedgerError("expected signed active TEST fork")
    return {key: value for key, value in data.items() if key != "runtime"}


def _exchange(profile, request, lookup):
    """The isolated worker may request only individual predecessor account rows."""
    if profile not in PROFILES:
        raise LedgerError("unknown fork")
    directory = Path(sys.prefix) / "sovereign-forks-v1"
    deadline = monotonic() + _DEADLINE
    accessed = set()
    parent, child = socketpair()
    with parent, child, parent.makefile("rb") as stream:
        process = None
        try:
            process = Popen([sys.executable, "-I", "-S", "-B", str(Path(__file__).with_name("fork_worker.py")),
                             str(directory), profile],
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
            raise WorkerUnavailable("isolated TEST fork worker unavailable") from error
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
    profile = active(state)
    result, accessed = _exchange(profile, request, lookup)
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

    if profile == OSAKA and P256 in changed:
        raise ExecutionFailure("reserved Osaka precompile address")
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
    if not config or config.get("evm") not in PROFILES:
        raise LedgerError("TEST fork execution disabled")
    message = evm.intent("evm_call", {"to": address, "code": code, "data": data, "gas": gas, "value": 0})
    return _execute(ledger, ledger._state, actor, message, ledger.height + 1, static=True)
