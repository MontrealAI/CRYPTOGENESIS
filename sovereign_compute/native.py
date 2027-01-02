"""Consensus transition rules for the opt-in valueless Compute profile."""

from copy import deepcopy
from functools import lru_cache, partial
from hashlib import sha256
import re

from cryptogenesis import state_pages
from cryptogenesis.codec import MAX_INT, canonical, digest
from cryptogenesis.ledger import (LedgerError, MAX_NATIVE_BATCH_BYTES, MAX_TRANSACTIONS,
                                  _identifier, _integer, _object, fee_sponsor_message)

from . import ordinary_job_archive, wide_economy
from . import evm, forks, portable_runtime, isolated_vm, native_jobs, omega_capital, omega_commerce, omega_meter, omega_protocol, prague, prague_resources, prague_state_intent, prague_temporal_intent, wasm_memory


PROFILE = "sovereign-native-compute-valueless-v1"
BATCH_PROFILE = "sovereign-native-compute-valueless-v2"
ECONOMY_PROFILE = "sovereign-native-compute-valueless-v3"
STRICT_PROFILE = "sovereign-native-compute-valueless-v4"
FINANCIAL_PROFILE = "sovereign-native-compute-financial-v1"
COMMERCE_PROFILE = "sovereign-native-compute-financial-commerce-v1"
FEE_SPONSORSHIP = "cosigned-compute-fee-v1"
FINANCIAL_PROFILES = (FINANCIAL_PROFILE, COMMERCE_PROFILE)
STRICT_PROFILES = (STRICT_PROFILE, *FINANCIAL_PROFILES)
ISOLATED_PROFILES = (ECONOMY_PROFILE, *STRICT_PROFILES)
POOLED_PROFILES = (BATCH_PROFILE, *ISOLATED_PROFILES)
EXCLUSIVE_ACTIONS = {"deploy", "upgrade", native_jobs.BUNDLE_ACTION, omega_meter.FUND}
MAX_RECEIPTS = 32
MAX_GRANTS = 256
MAX_FUEL = 250_000
MAX_CODE = 24 * 1024
MAX_CONTRACTS = 48
MAX_DEPENDENCIES = 8
VM_ACTIONS = {"deploy", "upgrade", "invoke", "agent_invoke"}
HASH = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
TXID = re.compile(r"[0-9a-f]{64}")


@lru_cache(maxsize=1)
def engine():
    try:
        from .runtime import Executor
    except ImportError as error:
        raise LedgerError("native Compute requires the pinned Wasmtime dependency") from error
    return Executor(native=True)


def validate_config(config):
    fields = {"profile", "base_fee", "fuel_price"}
    batch = config.get("profile") in POOLED_PROFILES if type(config) is dict else False
    if batch:
        fields.update({"batch", "storage"})
    if batch and config["profile"] in STRICT_PROFILES:
        fields.add("compile_byte_fee")
        if ordinary_job_archive.FIELD in config:
            if (not ordinary_job_archive.enabled(config)
                    or config.get(native_jobs.BOUND_FIELD) != native_jobs.BOUND_PROFILE):
                raise LedgerError("terminal Job storage requires the signed ordinary sponsor-bound profile")
            fields.add(ordinary_job_archive.FIELD)
        if native_jobs.BOUND_FIELD in config:
            if config["profile"] != STRICT_PROFILE or config[native_jobs.BOUND_FIELD] != native_jobs.BOUND_PROFILE:
                raise LedgerError("sponsor-bound Jobs require explicit strict valueless enrollment")
            fields.add(native_jobs.BOUND_FIELD)
        if "fee_sponsorship" in config:
            if config["profile"] != STRICT_PROFILE or config["fee_sponsorship"] != FEE_SPONSORSHIP:
                raise LedgerError("Compute fee sponsorship requires the strict valueless profile")
            fields.add("fee_sponsorship")
        extensions = config["profile"] in (STRICT_PROFILE, COMMERCE_PROFILE)
        if extensions and wide_economy.FIELD in config:
            wide_economy.validate_config(config[wide_economy.FIELD])
            fields.add(wide_economy.FIELD)
        if extensions and "omega_assets" in config:
            if config["omega_assets"] != omega_protocol.PROFILE:
                raise LedgerError("unknown sealed asset policy")
            fields.add("omega_assets")
        if extensions and "omega_commerce" in config:
            if not omega_commerce.enabled(config) or config.get("omega_assets") != omega_protocol.PROFILE:
                raise LedgerError("atomic commerce requires the sealed Ω Asset profile")
            if config["omega_commerce"] == omega_commerce.LOT_PROFILE and config["profile"] != STRICT_PROFILE:
                raise LedgerError("fungible-lot licence settlement requires separate financial admission")
            fields.add("omega_commerce")
        if extensions and "omega_usage" in config:
            if not omega_meter.enabled(config) or not omega_commerce.enabled(config):
                raise LedgerError("native usage requires the strict Ω Asset commerce profile")
            fields.add("omega_usage")
        if config["profile"] == COMMERCE_PROFILE and not {"omega_assets", "omega_commerce", "omega_usage"} <= fields:
            raise LedgerError("financial commerce requires the complete sealed asset and usage profile")
    _object(config, fields, "Compute configuration")
    if config["profile"] not in (PROFILE, *POOLED_PROFILES):
        raise LedgerError("unknown native Compute profile")
    _integer(config["base_fee"], 1, MAX_INT // 2, "Compute base fee")
    _integer(config["fuel_price"], 1, MAX_INT // (2 * MAX_FUEL), "Compute fuel price")
    if config["profile"] in STRICT_PROFILES:
        _integer(config["compile_byte_fee"], 1, MAX_INT // (4 * MAX_CODE), "Wasm compilation byte fee")
        _integer(config["base_fee"] + MAX_FUEL * config["fuel_price"] + MAX_CODE * config["compile_byte_fee"],
                 1, label="maximum strict execution fee")
    if batch:
        limits = _object(config["batch"], {"actions", "bytes", "fuel", "collect_ms"}, "Compute batch policy")
        _integer(limits["actions"], 2, MAX_TRANSACTIONS, "Compute batch actions")
        _integer(limits["bytes"], 1, MAX_NATIVE_BATCH_BYTES, "Compute batch bytes")
        _integer(limits["fuel"], 1, MAX_FUEL, "aggregate Compute batch fuel")
        _integer(limits["collect_ms"], 0, 5_000, "Compute collection milliseconds")
        state_pages.validate_storage(config["storage"])
        if config["profile"] == COMMERCE_PROFILE and "profile" in config["storage"]:
            raise LedgerError("expanded application storage requires a valueless Compute profile")


def initialize(state, config):
    validate_config(config)
    engine()
    state["compute"] = {"contracts": {}, "jobs": {}, "grants": {}, "receipts": {}}
    if ordinary_job_archive.enabled(config):
        state["compute"].update(retired_jobs={}, retired_job_bytes=0)
    if wide_economy.FIELD in config:
        wide_economy.validate_roles(config[wide_economy.FIELD], state["accounts"])
        state["compute"][wide_economy.FIELD] = {}
    if "storage" in config:
        state["compute"]["storage"] = deepcopy(config["storage"])
    for identity, name in enumerate(sorted(state["accounts"]), 1):
        state["accounts"][name]["compute_id"] = identity


def commitment(value):
    if type(value) is not str or HASH.fullmatch(value) is None:
        raise LedgerError("expected a complete dual commitment")
    return value


def invocation(arguments):
    _object(arguments, {"operation", "args", "fuel"}, "Compute invocation")
    args = arguments["args"]
    if type(args) is not list or len(args) != 3:
        raise LedgerError("Compute invocation requires three word arguments")
    return (_integer(arguments["operation"], label="Compute operation"),
            tuple(_integer(word, -MAX_INT, MAX_INT, "Compute argument") for word in args),
            _integer(arguments["fuel"], 1, MAX_FUEL, "Compute fuel"))


def required_fee(config, payload, *, economic=False):
    from . import economic_delegation
    if config is None:
        raise LedgerError("native Compute is disabled at this genesis")
    fields = {"action", "input"}
    if "batch" in payload and config["profile"] in POOLED_PROFILES and payload["batch"] is True:
        fields.add("batch")
    if "fee_sponsor" in payload and config.get("fee_sponsorship") == FEE_SPONSORSHIP:
        fields.add("fee_sponsor")
    if set(payload) not in (fields, fields | {"fee"}):
        raise LedgerError("invalid Compute payload fields")
    action = _identifier(payload["action"], "Compute action")
    data = _object(payload["input"], label="Compute input")
    if action == portable_runtime.ACTION:
        if config.get("profile") != STRICT_PROFILE or "batch" in fields:
            raise LedgerError("portable runtime calls require the isolated strict profile and their own block")
        fuel = portable_runtime.inputs(data)[2]
        return _integer(config["base_fee"] + config["fuel_price"] * fuel, 1, label="portable runtime fee")
    if action in evm.ACTIONS:
        profile = config.get("evm")
        from . import capacity_v6_intent
        if profile == capacity_v6_intent.PROFILE:
            if "batch" in fields: raise LedgerError("capacity v6 requires an exclusive native block")
            reservation=config["capacity_v6"]
            capacity_v6_intent.prepare(action,data,reservation)
            return capacity_v6_intent.required_fee(data,reservation)
        if (profile not in (evm.PROFILE, *forks.PROFILES, prague.PROFILE, prague_resources.PROFILE,
                            prague_temporal_intent.PROFILE, prague_state_intent.PROFILE)
                or "batch" in fields):
            raise LedgerError("Prague messages require their separately admitted profile and one transaction per block")
        if profile == prague_state_intent.PROFILE:
            data = prague_state_intent.prepare(action, data)
            gas = data["gas"]
        elif profile == prague_temporal_intent.PROFILE:
            data = prague_temporal_intent.prepare(action, data)
            gas = data["gas"]
        elif profile == prague_resources.PROFILE:
            data = prague_resources.prepare(action, data)
            gas = data["gas"]
        else:
            data = (forks if profile in forks.PROFILES else prague).inputs(profile, data)
            gas = evm.declared(action, data)
        compilation = config["compile_byte_fee"] * (len(data["data"]) // 2) if action == "evm_create" else 0
        return _integer(config["base_fee"] + gas * config["fuel_price"] + compilation, 1, label="Prague fee")
    if action in economic_delegation.ACTIONS:
        if not economic or "batch" in fields or "fee_sponsor" in fields:
            raise LedgerError("economic mandates require their own actor-paid, enrolled valueless block")
        if action == economic_delegation.REVOKE:
            return _integer(data.get("revocation_fee"), 1, label="reserved mandate revocation fee")
        authorizations = 2 if action == economic_delegation.ACT and data.get("kind") == "hire" else 1
        return _integer(authorizations * config["base_fee"] + declared_fuel(payload) * config["fuel_price"],
                        1, label="mandate fee")
    if action == omega_capital.ACTION:
        if "batch" in fields or not omega_commerce.enabled(config):
            raise LedgerError("capital requires a separate native commerce block")
        omega_capital._terms(data)
        return config["base_fee"]
    if action == wide_economy.ACTION:
        if wide_economy.FIELD not in config or "batch" in fields:
            raise LedgerError("economic fabric requires its enrolled standalone profile")
        wide_economy.read_input(data)
        return config["base_fee"] + declared_fuel(payload) * config["fuel_price"]
    if action == ordinary_job_archive.ACTION:
        if not ordinary_job_archive.enabled(config) or "batch" in fields:
            raise LedgerError("terminal ordinary Job retirement requires its enrolled standalone profile")
        return config["base_fee"]
    if action == native_jobs.BUNDLE_ACTION:
        if config["profile"] not in ISOLATED_PROFILES or "batch" in fields:
            raise LedgerError("milestone commission requires an isolated profile and its own block")
        return _integer(config["base_fee"] * len(native_jobs.bundle_steps(data)), 1, label="milestone fee")
    if action in omega_meter.ACTIONS:
        if not omega_meter.enabled(config):
            raise LedgerError("agreement-bound usage is disabled at this genesis")
        if action == omega_meter.FUND:
            if "batch" in fields:
                raise LedgerError("metered funding requires its own block")
            return _integer(config["base_fee"] * len(omega_meter.funding_steps(data)), 1, label="metered funding fee")
        return config["base_fee"] + declared_fuel(payload) * config["fuel_price"]
    if action in omega_commerce.ACTIONS:
        if not omega_commerce.enabled(config):
            raise LedgerError("atomic Ω Asset commerce is disabled at this genesis")
        omega_commerce.set_fields(action, data)
        if action in (omega_commerce.OFFER, omega_commerce.BUY) and omega_commerce.payment_fields(data):
            if config.get("omega_commerce") != omega_commerce.LOT_PROFILE:
                raise LedgerError("application settlement is disabled at this genesis")
        return config["base_fee"] + declared_fuel(payload) * config["fuel_price"]
    if action not in VM_ACTIONS | native_jobs.ACTIONS | {"grant", "revoke"}:
        raise LedgerError("unknown Compute action")
    if "batch" in fields and action in EXCLUSIVE_ACTIONS:
        raise LedgerError("module installation must use its own block")
    fuel = declared_fuel(payload)
    if config["profile"] in STRICT_PROFILES and action in {"deploy", "upgrade"}:
        from cryptogenesis.crypto import _decode_base64

        compilation = len(_decode_base64(data.get("module"), MAX_CODE)) * config["compile_byte_fee"]
        return _integer(config["base_fee"] + fuel * config["fuel_price"] + compilation, 1, label="Compute fee")
    return config["base_fee"] + fuel * config["fuel_price"]


def declared_fuel(payload):
    action, data = payload["action"], payload["input"]
    if action == wide_economy.ACTION:
        return wide_economy.declared_fuel(data)
    if action == portable_runtime.ACTION:
        return portable_runtime.inputs(data)[2]
    if action in evm.ACTIONS:
        from . import capacity_v6_intent
        if data.get("runtime")==capacity_v6_intent.PROFILE:
            return _integer(data["gas"],1,label="capacity declared gas")
        if data.get("runtime") == prague_state_intent.PROFILE:
            return prague_state_intent.prepare(action, data)["gas"]
        if data.get("runtime") == prague_temporal_intent.PROFILE:
            return prague_temporal_intent.prepare(action, data)["gas"]
        if data.get("runtime") == prague_resources.PROFILE:
            return prague_resources.prepare(action, data)["gas"]
        return evm.declared(action, data)
    if action == omega_commerce.BUY:
        from . import assets

        return omega_commerce.FUEL + (assets.FUEL if omega_commerce.payment_fields(data) else 0)
    if action == "economic_act" and data.get("kind") == "operate":
        from .omega_assets import FUEL
        return FUEL
    if action == omega_meter.OPERATE:
        return omega_meter.FUEL
    if action in {"invoke", "agent_invoke"}:
        return invocation(data.get("call"))[2]
    if action == "upgrade" and data.get("migration") is not None:
        return invocation(data["migration"])[2]
    return 0


def batchable(item):
    payload = item["body"]["payload"]
    return item["body"]["kind"] == "compute" and payload.get("batch") is True


def storage_contract_limit(compute):
    storage = compute.get("storage")
    return min(storage["pages"], storage["reserved_bytes"] // state_pages.RECORD_RESERVES["contracts"]) if storage else MAX_CONTRACTS


def _target(contracts, identity, code, epoch, *, address_limit=MAX_CONTRACTS):
    key = str(_integer(identity, 1, address_limit, "contract ID"))
    _integer(epoch, 1, label="contract epoch")
    contract = contracts.get(key)
    if contract is None or commitment(code) != contract["code"] or epoch != contract["epoch"]:
        raise LedgerError("contract differs from the signed code and epoch")
    return contract


def _payment(ledger, state, account, amount):
    value = _integer(amount, label="native payment")
    recipient = state["accounts"].get(account)
    if recipient is None or not ledger._account_ready(recipient, set(state["retired_families"])):
        raise LedgerError("native recipient requires an active ownership policy")
    recipient["balance"] += value


def _dependencies(dependencies, contracts, *, active=True, address_limit=MAX_CONTRACTS):
    _object(dependencies, label="Compute dependency map")
    if len(dependencies) > MAX_DEPENDENCIES:
        raise LedgerError("too many pinned contract dependencies")
    for key, pin in dependencies.items():
        identity = _word_key(key, 1, address_limit)
        _object(pin, {"code", "epoch"}, "dependency pin")
        if active:
            _target(contracts, identity, pin["code"], pin["epoch"], address_limit=address_limit)
        else:
            commitment(pin["code"])
            _integer(pin["epoch"], 1, label="dependency epoch")


def _payable(ledger, state, recipients):
    retired = set(state["retired_families"])
    return "".join("1" if ledger._account_ready(state["accounts"][recipients[identity]], retired) else "0"
                   for identity in range(1, len(recipients) + 1))


def _runtime_profile(ledger, state, component):
    if component is None:
        return None
    if (component != wasm_memory.COMPONENT or ledger.compute_config(state)["profile"] != STRICT_PROFILE
            or "evolution_registry" not in state):
        raise LedgerError("unknown or ineligible Wasm runtime")
    from cryptogenesis import evolution_registry

    descriptor = evolution_registry.active(state, "wasm")
    if descriptor is None or descriptor["implementation"] != component:
        raise LedgerError("Wasm execution requires its active governed implementation")
    wasm_memory.validate_descriptor(descriptor)
    return wasm_memory.PROFILE


def _runtime_commitment(component, module):
    if component is None:
        return digest("sovereign-compute-module-v1", module)
    return digest("sovereign-versioned-wasm-v1", {"runtime": component, "module": module})


def _call_memory_profile(ledger, state, contracts, identity, dependencies):
    profiles = {_runtime_profile(ledger, state, contracts[key].get("runtime"))
                for key in {str(identity), *dependencies}}
    return wasm_memory.PROFILE if wasm_memory.PROFILE in profiles else None


def _run(ledger, state, actor, action, data, height):
    from .runtime import ExecutionFailure

    executor = engine()
    config = ledger.compute_config(state)
    profile = config["profile"]
    sealed_assets = config.get("omega_assets") == omega_protocol.PROFILE
    isolated = profile in ISOLATED_PROFILES
    strict = profile in STRICT_PROFILES
    compute = state["compute"]
    contracts = compute["contracts"]
    account_ids = {name: item["compute_id"] for name, item in state["accounts"].items()}
    recipients = {identity: name for name, identity in account_ids.items()}
    vm = {"account_ids": account_ids, "contracts": contracts}
    address_limit = storage_contract_limit(compute)
    identity = _integer(data.get("contract"), 1, address_limit, "contract ID")
    caller = account_ids[actor]
    key = str(identity)
    events = []
    charged, result = 0, 0
    with executor._lock:
        if (action in ("deploy", "upgrade") and len(state.get("profile_reviews", ())) == 1
                and omega_protocol.descriptor(data.get("module"))):
            raise LedgerError("the sealed asset template requires commerce admission")
        if action in ("deploy", "upgrade"):
            existing = contracts.get(key, {})
            component = data.get("runtime") if action == "deploy" else existing.get("runtime")
            if "runtime" in data and data["runtime"] != wasm_memory.COMPONENT:
                raise LedgerError("unknown explicitly requested Wasm runtime")
            memory_profile = _runtime_profile(ledger, state, component)
            if component and omega_protocol.descriptor(data.get("module")):
                raise LedgerError("sealed productive assets use their admitted runtime")
            validate = partial(isolated_vm.validate, strict=strict, memory_profile=memory_profile) if isolated else None
        if action == "deploy":
            fields = {"contract", "module"}
            if "runtime" in data:
                fields.add("runtime")
            _object(data, fields, "native contract deployment")
            executor._install(vm, caller, identity, "deploy", {"module": data["module"], "previous_code": None},
                              validate=validate)
            contracts[key]["balance"] = 0
            if component:
                contracts[key].update(runtime=component, code=_runtime_commitment(component, data["module"]))
            return result, charged, events
        if action == "upgrade":
            _object(data, {"contract", "code", "epoch", "module", "migration", "dependencies"}, "native contract upgrade")
            old = _target(contracts, identity, data["code"], data["epoch"], address_limit=address_limit)
            if sealed_assets and (omega_protocol.descriptor(old["module"]) or omega_protocol.descriptor(data["module"])):
                raise LedgerError("sealed Ω Asset contracts cannot change bytecode in place")
            if old["epoch"] == MAX_INT:
                raise LedgerError("contract epoch counter is exhausted")
            executor._install(vm, caller, identity, "upgrade",
                              {"module": data["module"], "previous_code": data["code"]}, validate=validate)
            contracts[key]["balance"] = old["balance"]
            if component:
                contracts[key].update(runtime=component, code=_runtime_commitment(component, data["module"]))
            if data["migration"] is None:
                if data["dependencies"] != {}:
                    raise LedgerError("an upgrade without migration has no dependencies")
                return result, charged, events
            request = data["migration"]
        else:
            fields = {"contract", "code", "epoch", "value", "call", "dependencies"}
            if action == "agent_invoke":
                fields.add("grant")
            _object(data, fields, "native contract invocation")
            _target(contracts, identity, data["code"], data["epoch"], address_limit=address_limit)
            request = data["call"]
            value = _integer(data["value"], label="contract deposit")
            if sealed_assets and value and omega_protocol.descriptor(contracts[key]["module"]):
                raise LedgerError("Ω Asset rights calls do not accept native deposits")
            source = actor
            if action == "agent_invoke":
                grant = compute["grants"].get(_identifier(data["grant"], "agent grant"))
                if (grant is None or "type" in grant or grant["agent"] != actor or grant["revoked"] or height > grant["expires"]
                        or grant["contract"] != identity or grant["code"] != data["code"]
                        or grant["epoch"] != data["epoch"] or grant["operation"] != request["operation"]
                        or grant["args"] != request["args"] or grant["dependencies"] != data["dependencies"]
                        or value > min(grant["per_use"], grant["remaining"])
                        or grant["policy_version"] != state["accounts"][grant["owner"]]["policy"]["version"]):
                    raise LedgerError("invocation exceeds the agent's current grant")
                grant["remaining"] -= value
                source = grant["owner"]
            source_account = state["accounts"][source]
            if value > source_account["balance"]:
                raise LedgerError("insufficient native balance for contract deposit")
            source_account["balance"] -= value
            contracts[key]["balance"] += value

        def pay(contract, recipient, amount):
            vault = contracts[str(contract)]
            _integer(amount, 1, vault["balance"], "contract payout")
            _payment(ledger, state, recipients.get(recipient), amount)
            vault["balance"] -= amount

        dependencies = data["dependencies"]
        _dependencies(dependencies, contracts, address_limit=address_limit)

        def call_allowed(other):
            if str(other) not in dependencies:
                raise LedgerError("nested call requires a signed dependency pin")

        operation, args, fuel = invocation(request)
        if sealed_assets:
            if any(omega_protocol.descriptor(contracts[dependency]["module"]) for dependency in dependencies):
                raise LedgerError("Ω Asset rights require a native account call")
            if omega_protocol.descriptor(contracts[key]["module"]):
                if args[2] != 0 or dependencies:
                    raise LedgerError("Ω Asset rights use certified height and no nested dependencies")
                args = (*args[:2], height)
        if isolated:
            payable = _payable(ledger, state, recipients)
            memory_profile = _call_memory_profile(ledger, state, contracts, identity, dependencies)
            effects = isolated_vm.execute(contracts, identity, caller, operation, args, fuel, payable, dependencies,
                                          strict=strict, memory_profile=memory_profile)
            for contract, words in effects["words"].items():
                contracts[contract]["words"] = words
            for source, target, volume in effects["payments"]:
                pay(source, target, volume)
            result, charged, events = effects["result"], effects["fuel"], effects["events"]
        else:
            result, charged = executor._execute(vm, identity, caller, operation, args, fuel, events,
                                                pay=pay, call_allowed=call_allowed)
        if result < 0:
            raise ExecutionFailure("the contract declined this invocation")
    return result, charged, events


def _grant(state, actor, action, data, height):
    compute = state["compute"]
    grants = compute["grants"]
    if action == "revoke":
        _object(data, {"grant"}, "grant revocation")
        grant = grants.get(_identifier(data["grant"], "grant ID"))
        if grant is None or "type" in grant or grant["owner"] != actor or grant["revoked"]:
            raise LedgerError("grant revocation requires its active owner")
        grant["revoked"] = True
        return
    _object(data, {"grant", "agent", "contract", "code", "epoch", "operation", "args", "per_use",
                   "limit", "expires", "dependencies"}, "agent grant")
    identity = _identifier(data["grant"], "grant ID")
    agent = _identifier(data["agent"], "agent account")
    if (identity in grants or ("storage" not in compute and len(grants) >= MAX_GRANTS)
            or agent == actor or agent not in state["accounts"]):
        raise LedgerError("grant identity, agent account, or capacity is invalid")
    address_limit = storage_contract_limit(compute)
    _target(compute["contracts"], data["contract"], data["code"], data["epoch"], address_limit=address_limit)
    _dependencies(data["dependencies"], compute["contracts"], address_limit=address_limit)
    invocation({"operation": data["operation"], "args": data["args"], "fuel": 1})
    _integer(data["expires"], height + 1, min(MAX_INT, height + 100_000), "grant expiry")
    limit = _integer(data["limit"], label="grant budget")
    _integer(data["per_use"], 0, limit, "per-use grant budget")
    grants[identity] = deepcopy({key: value for key, value in data.items() if key != "grant"})
    grants[identity].update(owner=actor, remaining=limit, revoked=False,
                            policy_version=state["accounts"][actor]["policy"]["version"])


def apply(ledger, state, item, height, *, charge=True):
    body = item["body"]
    payload = body["payload"]
    from . import economic_delegation
    enrolled = economic_delegation.FIELD in ledger._genesis
    config = ledger.compute_config(state)
    fee = required_fee(config, payload, economic=enrolled)
    if _integer(payload.get("fee"), label="signed Compute fee") != fee:
        raise LedgerError("signed Compute fee differs from the genesis schedule")
    actor, action, data = body["actor"], payload["action"], payload["input"]
    accounts = state["accounts"]
    if "fee_sponsor" in payload:
        payer = ledger._fee_sponsor(state, actor, payload["fee_sponsor"], fee)
        if charge:
            ledger._authorize(payer["policy"], item["proof"], fee_sponsor_message(body), state["retired_families"])
        payer["nonce"] += 1
    else:
        if item["proof"]:
            raise LedgerError("a Compute action cannot carry possession proof")
        payer = accounts[actor]
        if payer["balance"] < fee:
            raise LedgerError("insufficient native balance for Compute fee")
    payer["balance"] -= fee

    status, result, used, events = "committed", 0, 0, []
    evm_receipt = economic_receipt = evm_meter = wide_receipt = capacity_meter = None
    from . import capacity_v6_intent
    if action == wide_economy.ACTION:
        from .runtime import ExecutionFailure

        staged = deepcopy(state)
        try:
            wide_receipt, used, events = wide_economy.apply(ledger, staged, body, height)
            state_pages.check_application_reservation(staged["compute"])
        except ExecutionFailure as error:
            raise LedgerError("the licensed operation refused the exact settlement") from error
        state.update(staged)
    elif action == portable_runtime.ACTION:
        from .runtime import ExecutionFailure

        try:
            result, used = portable_runtime.evaluate(state, actor, data)
        except ExecutionFailure:
            status, result, used = "reverted", -1, None
    elif action in evm.ACTIONS and config.get("evm")==capacity_v6_intent.PROFILE:
        from . import capacity_v6_execution as adapter,capacity_policy_v6
        profile=config["evm"]
        reservation=config["capacity_v6"]
        compute=state["compute"]
        staged={**state,"accounts":deepcopy(accounts),"compute":{**compute,"evm":compute["evm"].copy()}}
        evm_receipt,actual,outcome=adapter.execute(ledger,staged,actor,action,data,height,len(canonical(item)))
        if outcome=="success":
            try: state_pages.check_application_reservation(staged["compute"])
            except ValueError:
                # Execute work was real, but no durable effect can be committed.
                evm_receipt=None
                actual["storage_growth_bytes"]=0
                outcome="reverted"
        settlement=capacity_policy_v6.settle(reservation["policy"],reservation=data["reservation"],
                       actual=actual,outcome=outcome,worker_gas_used=actual["gas"])
        if settlement["reserved_fee"]!=fee: raise LedgerError("capacity prefund mismatch")
        if settlement["commit_effects"]:
            state.update(staged)
            result,used=1,actual["gas"]
        else:
            status,result,used,events="reverted",-1,None,[]
        payer_id=payload.get("fee_sponsor",{}).get("account",actor)
        state["accounts"][payer_id]["balance"]+=settlement["refund"]
        fee=settlement["charged_fee"]
        capacity_meter={"actual":actual,"settlement":settlement}
    elif action in evm.ACTIONS:
        from .runtime import ExecutionFailure
        profile = config["evm"]
        if profile == prague_state_intent.PROFILE:
            from . import prague_state_execution as adapter

            message = data
        elif profile == prague_temporal_intent.PROFILE:
            from . import prague_temporal_execution as adapter

            message = data
        elif profile == prague_resources.PROFILE:
            from . import prague_resource_execution as adapter

            message = data
        elif profile in forks.PROFILES:
            adapter = forks
            message = forks.inputs(profile, data)
        else:
            adapter = prague if profile == prague.PROFILE else evm
            message = prague.inputs(profile, data)
        sparse_message = (profile in (*forks.PROFILES, prague.PROFILE, prague_resources.PROFILE,
                                      prague_temporal_intent.PROFILE, prague_state_intent.PROFILE)
                          and action in ("evm_call", "evm_create"))
        if sparse_message:
            # Pure sparse messages replace complete validated EVM rows and change native balances.
            # Sharing predecessor rows is safe: the adapter only assigns or deletes whole rows.
            compute = state["compute"]
            staged = {**state, "accounts": deepcopy(accounts),
                      "compute": {**compute, "evm": compute.get("evm", {}).copy()}}
        else:
            staged = deepcopy(state)
        result_gas = None
        settlement = "operation-limit"
        try:
            evm_receipt, used, events = adapter.apply(ledger, staged, actor, action, message, height)
            result_gas = evm_receipt["gas_used"]
            settlement = "execution"
            if evm_receipt["outcome"] != "success":
                raise ExecutionFailure("Prague message reverted")
            try:
                if sparse_message:
                    state_pages.check_application_reservation(staged["compute"])
                else:
                    state_pages.index(staged)
            except ValueError as error:
                # A valid call cannot create state beyond the signed storage reservation.
                raise ExecutionFailure("Prague effects exceed the application state budget") from error
        except ExecutionFailure:
            status, result, used, events = "reverted", -1, None, []
            if evm_receipt and evm_receipt["outcome"] == "success":
                evm_receipt = None
                settlement = "storage-reservation"
        else:
            result = 1
            state.update(staged)
        if profile == prague_state_intent.PROFILE:
            gas_limit = message["gas"]
            charged_gas = gas_limit if result_gas is None else result_gas
            evm_meter = {"reserved_fee": fee, "gas_limit": gas_limit,
                         "charged_gas": charged_gas, "settlement": settlement}
            refund = (gas_limit - charged_gas) * config["fuel_price"]
            if refund:
                payer_id = payload.get("fee_sponsor", {}).get("account", actor)
                state["accounts"][payer_id]["balance"] += refund
                fee -= refund
    elif action in VM_ACTIONS | omega_commerce.ACTIONS | omega_meter.ACTIONS:
        from .runtime import ExecutionFailure

        staged = deepcopy(state)
        try:
            transition = _run
            if action in omega_commerce.ACTIONS:
                transition = omega_commerce.apply
            elif action in omega_meter.ACTIONS:
                transition = omega_meter.apply
            result, used, events = transition(ledger, staged, actor, action, data, height)
        except ExecutionFailure:
            status, result, used = "reverted", -1, None
        else:
            state.update(staged)
    elif action in economic_delegation.ACTIONS:
        result, used, events, economic_receipt = economic_delegation.apply(ledger, state, actor, payload, height)
    elif action == omega_capital.ACTION:
        omega_capital.apply(ledger, state, actor, payload, height)
    elif action == ordinary_job_archive.ACTION:
        ordinary_job_archive.retire(state, actor, data)
    elif action == native_jobs.BUNDLE_ACTION:
        result = native_jobs.commission_bundle(state, actor, data, height)
    elif action in native_jobs.ACTIONS:
        pool = ledger._genesis.get("contribution_pool", {}).get("account")
        sponsor_bound = config.get(native_jobs.BOUND_FIELD) == native_jobs.BOUND_PROFILE
        job_name = native_jobs.job_identifier(data.get("job")) if sponsor_bound else _identifier(data.get("job"), "Job ID")
        from cryptogenesis import frontier_institution as institution
        if institution.FIELD in state and institution.is_job(job_name):
            if action not in ("job_submit","job_review","job_dispute"):
                raise LedgerError("institutional settlement and refunds require their approved native authorization")
        elif (pool and state["compute"]["jobs"].get(job_name, {}).get("sponsor") == pool
                and action not in ("job_cancel", "job_refund")):
            raise LedgerError("sponsored Job releases require the parent-bound contribution acceptance")
        native_jobs.apply(state, actor, action, data, height,
                          lambda recipient, value: _payment(ledger, state, recipient, value), sponsor_bound=sponsor_bound)
    else:
        if enrolled and _identifier(data.get("grant")).startswith(economic_delegation.PREFIX):
            raise LedgerError("typed economic mandate IDs require holder-authorized economic instructions")
        _grant(state, actor, action, data, height)

    for payee, amount in ledger.split_fee(state, fee).items():
        if amount:
            _payment(ledger, state, payee, amount)
    receipt = {"height": height, "action": action, "status": status, "fee": fee, "result": result,
               "fuel_used": used, "events": events}
    if action == portable_runtime.ACTION:
        receipt["runtime"] = portable_runtime.receipt(data)
    if wide_receipt is not None:
        receipt[wide_economy.FIELD] = wide_receipt
    if economic_receipt is not None:
        receipt[economic_delegation.FIELD] = economic_receipt
    if evm_receipt is not None:
        receipt["evm"] = evm_receipt
        if profile in (prague_resources.PROFILE, prague_temporal_intent.PROFILE):
            receipt["evm_profile"] = profile
    if evm_meter is not None:
        receipt["evm_profile"] = prague_state_intent.PROFILE
        receipt["evm_meter"] = evm_meter
    if capacity_meter is not None:
        receipt["evm_profile"]=capacity_v6_intent.PROFILE
        receipt["capacity_meter"]=capacity_meter
    if "fee_sponsor" in payload:
        receipt["fee_sponsor"] = payload["fee_sponsor"]["account"]
    omega_capital.stamp(ledger, state, body, receipt)
    if charge:
        receipts = state["compute"]["receipts"]
        if len(receipts) == MAX_RECEIPTS:
            oldest = min(receipts, key=lambda key: (receipts[key]["height"], key))
            del receipts[oldest]
        receipts[sha256(canonical(item)).hexdigest()] = receipt
        from . import capacity_v7_renewal
        capacity_v7_renewal.prune(state)
    return receipt


def locked_supply(state):
    compute = state["compute"]
    return (sum(_integer(item["balance"], label="contract balance") for item in compute["contracts"].values())
            + sum(_integer(item["escrow"], label="Job escrow") for item in compute["jobs"].values())
            + sum(_integer(item["balance"], label="Prague custody") for item in compute.get("evm", {}).values()))


def validate_snapshot(ledger, state, height):
    from .runtime import MAX_WORDS

    accounts = state["accounts"]
    numbers = {_integer(item["compute_id"], 1, len(accounts), "Compute account ID") for item in accounts.values()}
    if len(numbers) != len(accounts):
        raise LedgerError("snapshot contains duplicate Compute account IDs")
    config = ledger.compute_config(state)
    fields = {"contracts", "jobs", "grants", "receipts"}
    if wide_economy.FIELD in config:
        fields.add(wide_economy.FIELD)
    if ordinary_job_archive.enabled(config):
        fields.update({ordinary_job_archive.SECTION, ordinary_job_archive.BYTES})
    registered = config["profile"] == STRICT_PROFILE and "evolution_registry" in ledger.genesis
    profile = config.get("evm")
    from . import capacity_v6_intent
    resource_profiles = (prague_resources.PROFILE, prague_temporal_intent.PROFILE, prague_state_intent.PROFILE, capacity_v6_intent.PROFILE)
    resource_activation = temporal_activation = storage_activation = None
    from . import capacity_v7_renewal
    renewal=capacity_v7_renewal.active(state)
    capacity_activation=(config["capacity_v6"]["policy"]["activation_height"] if profile==capacity_v6_intent.PROFILE else None)
    if renewal:
        capacity_activation=capacity_v7_renewal.first_activation(state["evolution_registry"]["active"]["evm"])
        capacity_v7_renewal.validate_history(state,height)
    if profile in resource_profiles:
        resource_activation = next((entry["height"] for entry in state["evolution_registry"]["transitions"]
                                    if entry["component"] == "evm"
                                    and entry["successor"]["implementation"] == prague_resources.PROFILE), None)
    if profile in (prague_temporal_intent.PROFILE, prague_state_intent.PROFILE, capacity_v6_intent.PROFILE):
        temporal_activation = state["certified_time"]["activation_height"]
    if profile in (prague_state_intent.PROFILE,capacity_v6_intent.PROFILE):
        from cryptogenesis import evm_storage

        fields.add(evm_storage.ACTIVATION)
        storage_activation = _integer(state["compute"].get(evm_storage.ACTIVATION),
                                      temporal_activation + 1, height, "storage activation height")
        registry = state["evolution_registry"]
        recent = next((entry["height"] for entry in registry["transitions"] if entry["component"] == "evm"
                       and entry["successor"]["implementation"] == prague_state_intent.PROFILE), None)
        archive = registry.get("archive", {})
        if (recent is not None and storage_activation != recent) or (recent is None and (
                storage_activation > archive.get("height", 0)
                or (archive.get("active", {}).get("evm") != registry["active"]["evm"]
                    if profile==prague_state_intent.PROFILE else
                    archive.get("active",{}).get("evm",{}).get("implementation") not in
                    (prague_state_intent.PROFILE,*capacity_v7_renewal.PROFILES)))):
            raise LedgerError("storage activation differs from its governed lineage")
        if "evm" not in state["compute"]:
            raise LedgerError("authenticated-storage snapshot omits its contract store")
    if registered and "evm" in state["compute"]:
        fields.add("evm")
        records = _object(state["compute"]["evm"], label="Prague accounts")
        if profile in (prague_state_intent.PROFILE,capacity_v6_intent.PROFILE):
            for address, row in records.items():
                evm_storage.validate_record(address, row)
        elif profile in (*forks.PROFILES, prague.PROFILE, *resource_profiles):
            for address, row in records.items():
                evm.validate_world({address: row})
        else:
            evm.validate_world(records)
    if config["profile"] in POOLED_PROFILES:
        fields.add("storage")
    compute = _object(state["compute"], fields, "Compute state")
    if compute.get("storage") != config.get("storage"):
        raise LedgerError("snapshot differs from the signed application storage policy")
    state_pages.layout(state_pages.index(state))
    if wide_economy.FIELD in config:
        wide_economy.validate_snapshot(ledger, state, config[wide_economy.FIELD], height)
    address_limit = storage_contract_limit(compute)
    executor = engine()
    for identity, contract in compute["contracts"].items():
        _word_key(identity, 1, address_limit)
        fields = {"owner", "code", "module", "epoch", "words", "balance"}
        if "runtime" in contract:
            if contract["runtime"] != wasm_memory.COMPONENT:
                raise LedgerError("unknown snapshot contract runtime")
            fields.add("runtime")
        _object(contract, fields, "snapshot contract")
        component = contract.get("runtime")
        memory_profile = _runtime_profile(ledger, state, component)
        _integer(contract["owner"], 1, len(accounts), "contract owner")
        _integer(contract["epoch"], 1, label="contract epoch")
        if contract["code"] != _runtime_commitment(component, contract["module"]):
            raise LedgerError("contract code differs from the snapshot commitment")
        with executor._lock:
            if config["profile"] in ISOLATED_PROFILES:
                isolated_vm.validate(contract["module"], strict=config["profile"] in STRICT_PROFILES,
                                     memory_profile=memory_profile)
            else:
                executor._code(contract["module"])
        words = _object(contract["words"], label="contract words")
        if len(words) > MAX_WORDS:
            raise LedgerError("snapshot exceeds the contract storage budget")
        for word, value in words.items():
            _word_key(word, 0)
            if _integer(value, -MAX_INT, label="storage word") == 0:
                raise LedgerError("zero storage words are omitted from canonical state")
        if omega_commerce.enabled(config) and omega_protocol.descriptor(contract["module"]):
            collections = compute["contracts"] if config["omega_commerce"] == omega_commerce.LOT_PROFILE else None
            omega_commerce.validate_snapshot(contract, numbers, height, lot_collections=collections)
    records = compute["jobs"]
    if ordinary_job_archive.enabled(config):
        ordinary_job_archive.validate(compute)
        records = {**compute[ordinary_job_archive.SECTION], **records}
    native_jobs.validate_snapshot(records, accounts, capital=omega_capital.FIELD in state,
                                  sponsor_bound=config.get(native_jobs.BOUND_FIELD) == native_jobs.BOUND_PROFILE,
                                  milestones=config["profile"] in ISOLATED_PROFILES or "frontier_institution" in state,
                                  usage_contracts=compute["contracts"] if omega_meter.enabled(config) else None)
    from . import economic_delegation
    enrolled = economic_delegation.FIELD in ledger._genesis
    for identity, grant in compute["grants"].items():
        if enrolled and identity.startswith(economic_delegation.PREFIX):
            economic_delegation.check_record(ledger.chain_id, identity, grant, accounts)
            continue
        _identifier(identity, "grant ID")
        _object(grant, {"agent", "contract", "code", "epoch", "operation", "args", "per_use", "limit",
                        "expires", "owner", "remaining", "revoked", "policy_version", "dependencies"}, "snapshot grant")
        identity = str(_integer(grant["contract"], 1, address_limit, "grant contract"))
        if (grant["agent"] not in accounts or grant["owner"] not in accounts or grant["agent"] == grant["owner"]
                or identity not in compute["contracts"] or type(grant["revoked"]) is not bool):
            raise LedgerError("snapshot grant has an invalid principal, contract, or revocation flag")
        _integer(grant["epoch"], 1, compute["contracts"][identity]["epoch"], "grant epoch")
        _integer(grant["policy_version"], 1, accounts[grant["owner"]]["policy"]["version"], "grant policy version")
        commitment(grant["code"])
        _integer(grant["expires"], 1, label="grant expiry")
        limit = _integer(grant["limit"], label="grant budget")
        for name in ("remaining", "per_use"):
            _integer(grant[name], 0, limit, f"grant {name}")
        _dependencies(grant["dependencies"], compute["contracts"], active=False, address_limit=address_limit)
        invocation({"operation": grant["operation"], "args": grant["args"], "fuel": 1})
    for txid, receipt in compute["receipts"].items():
        fields = {"height", "action", "status", "fee", "result", "fuel_used", "events"}
        receipt_height = _integer(receipt.get("height"), 1, height, "receipt height")
        max_fuel = MAX_FUEL
        if receipt.get("action") == wide_economy.ACTION:
            if wide_economy.FIELD not in config or receipt["status"] != "committed":
                raise LedgerError("economic receipt requires the enrolled fabric and a committed action")
            fields.add(wide_economy.FIELD)
            wide_economy.validate_receipt(receipt.get(wide_economy.FIELD))
        if receipt.get("action") in economic_delegation.ACTIONS:
            if not enrolled:
                raise LedgerError("economic receipt requires enrollment")
            if receipt["action"] == economic_delegation.ACT:
                fields.add(economic_delegation.FIELD)
                economic_delegation.check_receipt(compute, receipt)
        if omega_capital.FIELD in state:
            fields.update(omega_capital.validate_source(state, receipt))
        if receipt.get("action") == portable_runtime.ACTION:
            fields.add("runtime")
            portable_runtime.validate_receipt(state, receipt.get("runtime"))
        if receipt.get("action") in evm.ACTIONS and (not registered or (receipt.get("status") == "committed" and "evm" not in receipt)):
            raise LedgerError("Prague receipt lacks an authenticated runtime record or profile")
        capacity_receipt=(capacity_activation is not None and receipt_height>capacity_activation
                          and receipt.get("action") in capacity_v6_intent.ACTIONS)
        if capacity_receipt:
            fields.update({"capacity_meter","evm_profile"})
            if receipt.get("evm_profile")!=capacity_v6_intent.PROFILE:
                raise LedgerError("receipt lacks its admitted capacity profile")
            reservation=(capacity_v7_renewal.historical_reservation(state,receipt)
                         if renewal else config["capacity_v6"])
            capacity_v6_intent.validate_meter(receipt,reservation)
        slot_receipt = (storage_activation is not None and receipt_height > storage_activation
                        and receipt.get("action") in evm.ACTIONS and not capacity_receipt)
        if slot_receipt:
            fields.update({"evm_meter", "evm_profile"})
            if receipt.get("evm_profile") != prague_state_intent.PROFILE:
                raise LedgerError("receipt lacks the active authenticated-storage profile")
            _validate_prague_meter(config, receipt)
        if registered and receipt.get("action") in evm.ACTIONS and "evm" in receipt:
            fields.add("evm")
            marked = "evm_profile" in receipt
            marker = receipt.get("evm_profile")
            if not slot_receipt and not capacity_receipt:
                if temporal_activation is not None and receipt_height > temporal_activation:
                    if marker != prague_temporal_intent.PROFILE:
                        raise LedgerError("Prague receipt profile differs from its certified-time activation height")
                elif (marker in (prague_temporal_intent.PROFILE, prague_state_intent.PROFILE)
                      or (resource_activation is not None and marked != (receipt_height > resource_activation))):
                    raise LedgerError("Prague receipt profile differs from its certified-time activation height")
            if capacity_receipt:
                if marker!=capacity_v6_intent.PROFILE: raise LedgerError("wrong capacity receipt marker")
                max_fuel=receipt["capacity_meter"]["settlement"]["reserved"]["gas"]
            elif marked:
                if profile not in resource_profiles or marker not in resource_profiles or marker==capacity_v6_intent.PROFILE:
                    raise LedgerError("Prague resource receipt requires the certified profile")
                from . import prague_resource_execution

                fields.add("evm_profile")
                prague_resource_execution.validate_receipt(receipt["evm"], receipt["action"])
                max_fuel = (prague_resources.MAX_CREATE_GAS if receipt["action"] == "evm_create"
                            else prague_resources.MAX_CALL_GAS)
            else:
                evm.validate_output(receipt["evm"])
                max_fuel = evm.MAX_GAS + MAX_FUEL
            if (receipt["status"] == "committed") != (receipt["evm"]["outcome"] == "success"):
                raise LedgerError("native and EVM receipt outcomes differ")
        if config.get("fee_sponsorship") == FEE_SPONSORSHIP and "fee_sponsor" in receipt:
            fields.add("fee_sponsor")
            if _identifier(receipt["fee_sponsor"], "receipt fee payer") not in accounts:
                raise LedgerError("unknown receipt fee payer")
        _object(receipt, fields, "Compute receipt")
        if TXID.fullmatch(txid) is None or receipt["status"] not in {"committed", "reverted"}:
            raise LedgerError("invalid Compute receipt commitment or status")
        _integer(receipt["fee"], 1, label="receipt fee")
        if receipt["status"] == "reverted":
            if receipt["result"] != -1 or receipt["fuel_used"] is not None or receipt["events"] != []:
                raise LedgerError("reverted receipt contains effects")
        else:
            _integer(receipt["result"], label="receipt result")
            _integer(receipt["fuel_used"], 0, max_fuel, "receipt fuel")


def _validate_prague_meter(config, receipt):
    meter = _object(receipt.get("evm_meter"), {"reserved_fee", "gas_limit", "charged_gas", "settlement"},
                    "authenticated Prague fee meter")
    maximum = prague_resources.MAX_CREATE_GAS if receipt["action"] == "evm_create" else prague_resources.MAX_CALL_GAS
    gas = _integer(meter["gas_limit"], 1, maximum, "reserved Prague gas")
    used = _integer(meter["charged_gas"], 0, gas, "charged Prague gas")
    reserved = _integer(meter["reserved_fee"], config["base_fee"] + gas * config["fuel_price"],
                        label="reserved Prague fee")
    if receipt.get("fee") != reserved - (gas - used) * config["fuel_price"]:
        raise LedgerError("Prague fee differs from the metered settlement")
    kind = meter["settlement"]
    if "evm" in receipt:
        if (kind != "execution" or type(receipt["evm"]) is not dict or receipt["evm"].get("gas_used") != used):
            raise LedgerError("Prague meter differs from the EVM receipt")
    elif (kind not in ("storage-reservation", "operation-limit")
          or (kind == "operation-limit" and used != gas)):
        raise LedgerError("Prague incomplete execution must preserve its reserved gas charge")


def _word_key(value, minimum, maximum=MAX_INT):
    if not value.isascii() or not value.isdecimal() or len(value) > 19 or str(int(value)) != value:
        raise LedgerError("expected a canonical decimal word key")
    return _integer(int(value), minimum, maximum, "word key")


def query(ledger, identity, code, epoch, operation, args, fuel=MAX_FUEL, *, dependencies=None):
    """Read deterministic application output over the caller's verified ledger."""
    state = ledger.state
    if "compute" not in state:
        raise LedgerError("native Compute is disabled at this genesis")
    compute = state["compute"]
    _target(compute["contracts"], identity, code, epoch, address_limit=storage_contract_limit(compute))
    op, words, limit = invocation({"operation": operation, "args": args, "fuel": fuel})
    vm = {"account_ids": state["accounts"], "contracts": state["compute"]["contracts"]}
    executor = engine()
    config = ledger.compute_config(state)
    profile = config["profile"]
    with executor._lock:
        if profile in ISOLATED_PROFILES:
            dependencies = {} if dependencies is None else dependencies
            _dependencies(dependencies, vm["contracts"], address_limit=storage_contract_limit(compute))
            memory_profile = _call_memory_profile(ledger, state, vm["contracts"], identity, dependencies)
            effects = isolated_vm.execute(vm["contracts"], identity, 0, op, words, limit,
                                          "0" * len(state["accounts"]), dependencies, readonly=True,
                                          strict=profile in STRICT_PROFILES, memory_profile=memory_profile)
            result, used = effects["result"], effects["fuel"]
        else:
            if dependencies is not None:
                raise LedgerError("query dependency pins require the isolated profile")
            result, used = executor._execute(vm, identity, 0, op, words, limit, [], readonly=True)
    return {"height": ledger.height, "tip": ledger.tip, "state_root": ledger.state_commitment(),
            "contract": identity, "code": code, "epoch": epoch, "result": result, "fuel_used": used}
