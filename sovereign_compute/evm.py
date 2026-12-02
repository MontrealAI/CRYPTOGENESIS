"""The opt-in native Prague message execution boundary. Native accounts retain signing authority."""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from subprocess import DEVNULL, TimeoutExpired, run
import sys
from tempfile import TemporaryFile

from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _integer, _object

from .isolated_vm import WorkerUnavailable, _EffectMemo


PROFILE = "eels-prague-native-message-v1"
ACTIONS = {"evm_create", "evm_call", "evm_wasm_atomic"}
MAX_GAS = 2_000_000
MAX_ACCOUNTS = 16
MAX_CODE_BYTES = 24_576
MAX_INPUT = 49_152
MAX_SLOTS = 96
MAX_LOG_BYTES = 8_192
MAX_RETURN_BYTES = 16_384
ADDRESS_PREFIX = bytes.fromhex("ff" * 11 + "01")
_EFFECTS = _EffectMemo(limit=2 * MAX_BYTES, entries=32)


def hex_bytes(value, limit, *, exact=None, label="bytes"):
    if (type(value) is not str or len(value) % 2 or len(value) > 2 * limit
            or (exact is not None and len(value) != 2 * exact)
            or any(char not in "0123456789abcdef" for char in value)):
        raise LedgerError(f"expected canonical lowercase hexadecimal {label}")
    return bytes.fromhex(value)


@lru_cache(maxsize=1)
def specification():
    directory = Path(__file__).parent
    files = ("evm.py", "evm_worker.py", "prague-requirements.txt")
    return digest("sovereign-prague-reviewed-adapter-v1", {name: sha256((directory / name).read_bytes()).hexdigest()
                                                           for name in files})


def admitted(state):
    from cryptogenesis.evolution_registry import active

    descriptor = active(state, "evm")
    return bool(descriptor and descriptor["implementation"] == PROFILE and descriptor["specification"] == specification())


def require_admission(state):
    if not admitted(state):
        raise LedgerError("the installed Prague implementation has no matching governed admission")


def native_address(compute_id):
    return (ADDRESS_PREFIX + _integer(compute_id, 1, label="native address").to_bytes(8, "big")).hex()


def code_commitment(code):
    return digest("sovereign-prague-runtime-code-v1", code)


def intent(action, inputs):
    if action == "evm_wasm_atomic":
        _object(inputs, {"first", "evm", "wasm"}, "cross-runtime order")
        if inputs["first"] not in ("evm", "wasm"):
            raise LedgerError("specify the signed cross-runtime order")
        _object(inputs["wasm"], {"contract", "code", "epoch", "value", "call", "dependencies"}, "Wasm leg")
        _integer(inputs["wasm"]["value"], label="Wasm native value")
        data = inputs["evm"]
    else:
        data = inputs
    create = action == "evm_create"
    fields = {"data", "gas", "value"} if create else {"to", "code", "data", "gas", "value"}
    _object(data, fields, "native EVM action")
    bytecode = hex_bytes(data["data"], MAX_INPUT, label="EVM input")
    if create and not bytecode:
        raise LedgerError("native EVM creation requires initcode")
    if not create:
        from .native import commitment

        hex_bytes(data["to"], 20, exact=20, label="EVM destination")
        commitment(data["code"])
    _integer(data["gas"], 1, MAX_GAS, "EVM message gas")
    _integer(data["value"], label="EVM native value")
    return data


def declared(action, inputs):
    from .native import invocation
    gas = intent(action, inputs)["gas"]
    return gas + (invocation(inputs["wasm"]["call"])[2] if action == "evm_wasm_atomic" else 0)


def validate_world(records):
    _object(records, label="Prague accounts")
    if len(records) > MAX_ACCOUNTS:
        raise LedgerError("EVM account capacity exhausted")
    for address, record in records.items():
        raw = hex_bytes(address, 20, exact=20, label="account address")
        if raw.startswith(ADDRESS_PREFIX):
            raise LedgerError("EVM contracts cannot occupy the authenticated native namespace")
        _object(record, {"code", "nonce", "balance", "storage"}, "Prague account")
        code = hex_bytes(record["code"], MAX_CODE_BYTES, label="runtime code")
        _integer(record["nonce"], label="EVM account nonce")
        _integer(record["balance"], label="EVM contract balance")
        if record["balance"] and not code:
            raise LedgerError("native value requires a registered native account or executable EVM contract")
        slots = _object(record["storage"], label="contract storage")
        if len(slots) > MAX_SLOTS:
            raise LedgerError("EVM contract storage capacity exhausted")
        for key, value in slots.items():
            hex_bytes(key, 32, exact=32, label="slot")
            if not any(hex_bytes(value, 32, exact=32, label="storage word")):
                raise LedgerError("EVM storage omits zero values")


def validate_output(meta):
    _object(meta, {"address", "output", "logs", "gas_used", "outcome"}, "EVM receipt")
    hex_bytes(meta["address"], 20, exact=20, label="receipt address")
    hex_bytes(meta["output"], MAX_RETURN_BYTES, label="return data")
    _integer(meta["gas_used"], 0, MAX_GAS, "consumed message gas")
    if meta["outcome"] not in ("success", "reverted") or type(meta["logs"]) is not list:
        raise LedgerError("invalid Prague output")
    if (meta["outcome"] == "reverted" and meta["logs"]) or len(canonical(meta["logs"])) > MAX_LOG_BYTES:
        raise LedgerError("EVM logs outside the certified receipt bound")
    for entry in meta["logs"]:
        _object(entry, {"address", "topics", "data"}, "EVM log")
        hex_bytes(entry["address"], 20, exact=20)
        topics = entry["topics"]
        if type(topics) is not list or len(topics) > 4:
            raise LedgerError("invalid EVM log topics")
        for topic in topics:
            hex_bytes(topic, 32, exact=32)
        hex_bytes(entry["data"], MAX_LOG_BYTES)


def _worker(request):
    encoded = canonical(request)
    cached = _EFFECTS.get(encoded)
    if cached is not None:
        return loads(cached)
    try:
        with TemporaryFile() as output:
            process = run([sys.executable, "-I", "-B", str(Path(__file__).with_name("evm_worker.py"))],
                          input=encoded, stdout=output, stderr=DEVNULL, close_fds=True, env={"LANG": "C"}, timeout=17)
            output.seek(0)
            response = output.read(MAX_BYTES + 1)
    except (OSError, TimeoutExpired) as error:
        raise WorkerUnavailable("isolated Prague worker unavailable") from error
    if process.returncode:
        raise WorkerUnavailable(f"isolated Prague worker exited with status {process.returncode}")
    try:
        value = loads(response)
        _object(value, label="Prague isolated response")
    except ValueError as error:
        raise WorkerUnavailable("Prague worker returned an invalid response") from error
    _EFFECTS.record(encoded, response)
    return value


def _execute(ledger, state, actor, data, height, *, static=False):
    from .runtime import ExecutionFailure

    records = state["compute"].get("evm", {})
    if "to" in data:
        target = records.get(data["to"])
        if not target or code_commitment(target["code"]) != data["code"]:
            raise LedgerError("EVM target differs from the exact signed runtime commitment")
    accounts = sorted(state["accounts"].items(), key=lambda row: row[1]["compute_id"])
    # Compact fixed-width chunks include the whole native account namespace, even
    # on a network larger than the JSON item budget for a single protocol frame.
    packed = ["".join(f'{entry["balance"]:016x}{entry["nonce"]:016x}' for _, entry in accounts[start:start+1024])
              for start in range(0, len(accounts), 1024)]
    request = {"accounts": packed, "evm": records, "actor": state["accounts"][actor]["compute_id"],
               "chain": ledger.chain_id, "tip": ledger.tip, "height": height, "static": static, "message": data}
    if data["value"] > state["accounts"][actor]["balance"]:
        raise LedgerError("insufficient native funds for the signed EVM message")
    result = _worker(request)
    if result == {"limit": True}:
        raise ExecutionFailure("EVM effect exceeds the bounded application profile")
    _object(result, {"records", "balances", "receipt"}, "Prague execution result")
    validate_output(result["receipt"])
    if result["receipt"]["outcome"] != "success":
        return result["receipt"]
    world = result["records"]
    validate_world(world)
    deltas = _object(result["balances"], label="native EVM balances")
    total = sum(entry["balance"] for entry in world.values()) - sum(entry["balance"] for entry in records.values())
    for number, value in deltas.items():
        if type(number) is not str or not number.isascii() or not number.isdecimal() or str(int(number)) != number:
            raise WorkerUnavailable("invalid EVM native account coordinate")
        identity = _integer(int(number), 1, len(accounts), "changed EVM principal")
        name, account = accounts[identity - 1]
        balance = _integer(value, label="native EVM result balance")
        delta = balance - account["balance"]
        if delta < 0 and (actor != name or -delta > data["value"]):
            raise WorkerUnavailable("Prague effects exceeded signed native debit")
        if delta > 0 and not ledger._account_ready(account, set(state["retired_families"])):
            raise ExecutionFailure("native EVM recipient has no active ownership policy")
        total += delta
        account["balance"] = balance
    if total:
        raise WorkerUnavailable("Prague effects failed native currency reconciliation")
    state["compute"]["evm"] = world
    return result["receipt"]


def apply(ledger, state, actor, action, inputs, height):
    from . import native
    data = intent(action, inputs)
    cross = action == "evm_wasm_atomic"
    used, events = 0, []
    if cross and inputs["first"] == "wasm":
        _, used, events = native._run(ledger, state, actor, "invoke", inputs["wasm"], height)
    meta = _execute(ledger, state, actor, data, height)
    if meta["outcome"] == "success" and cross and inputs["first"] == "evm":
        _, used, events = native._run(ledger, state, actor, "invoke", inputs["wasm"], height)
    return meta, used + meta["gas_used"], events


def signing_review(payload):
    action = payload.get("action")
    if action not in ACTIONS:
        return {}
    data = intent(action, payload["input"])
    fields = {"evm_action": action, "evm_selector": data["data"][:8] if action != "evm_create" else None, "evm_address": data.get("to"), "evm_code": data.get("code"),
              "evm_gas": str(data["gas"]), "evm_value": str(data["value"]),
              "evm_bytes": str(len(data["data"]) // 2), "evm_input": digest("sovereign-prague-call-data-v1", data["data"])}
    if action == "evm_wasm_atomic":
        wasm = payload["input"]["wasm"]
        fields.update(evm_first=payload["input"]["first"], evm_wasm_contract=str(wasm["contract"]),
                      evm_wasm_code=wasm["code"], evm_wasm_value=str(wasm["value"]))
    paid_value = data["value"] + (wasm["value"] if action == "evm_wasm_atomic" else 0)
    fields["evm_native_debit"] = str(paid_value + (0 if "fee_sponsor" in payload else payload["fee"]))
    return fields


def query(ledger, actor, address, code, data, *, gas=100_000):
    config = ledger.compute_config()
    if not config or config.get("evm") != PROFILE:
        raise LedgerError("Prague message execution is disabled")
    require_admission(ledger.state)
    args = intent("evm_call", {"to": address, "code": code, "data": data, "gas": gas, "value": 0})
    return _execute(ledger, ledger.state, actor, args, ledger.height + 1, static=True)
