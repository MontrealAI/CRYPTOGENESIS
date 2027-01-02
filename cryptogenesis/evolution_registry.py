"""Certified capability admission under predecessor authority on a valueless native chain."""

from copy import deepcopy
import re

from . import evolution_constitution as constitution
from . import application_storage, evolution_archive as archive, finality_construction, native_accounts, peer_wire
from . import validator_compensation, upgrade_review
from .codec import digest
from .ledger import LedgerError, SUSTAINED_ROUND_PROFILE, _identifier, _integer, _object

FIELD = "evolution_registry"
KIND = "admit_capability"
MAX_TRANSITIONS = 48
DOMAINS = {upgrade_review.COMPONENT: "governance-implementation", application_storage.COMPONENT: "storage",
           "evm": "execution", "wasm": "execution", "consensus": "consensus", "storage": "storage",
           validator_compensation.COMPONENT: "economics-implementation",
           "verification": "verification", finality_construction.COMPONENT: "cryptography", peer_wire.COMPONENT: "networking"}
BASE = {"evm": "inactive-v1", "wasm": "strict-wasmtime-v4", "consensus": "sustained-dual-pq-v2",
        "storage": "json-round-seals-v1", "verification": "hosted-original-custody-v1"}
RUNTIME = {"evm": "eels-prague-native-message-v1", "wasm": "bounded-memory-wasmtime-v1"}
FIELDS = {"implementation", "source", "dependencies", "specification", "evidence"}
TRANSITION_FIELDS = {"component", "previous", "successor", "constitution", "parent", "state_root", "height"}


def _transition(value):
    _object(value, label="capability transition")
    fields = TRANSITION_FIELDS
    if value.get("component") == validator_compensation.COMPONENT:
        fields = fields | {validator_compensation.CONSENTS}
    if upgrade_review.BINDING in value:
        fields = fields | {upgrade_review.BINDING}
    return _object(value, fields, "capability transition")


def descriptor(implementation, source, dependencies, specification, evidence, interpreter=None, reservation=None):
    from sovereign_compute.native import commitment
    _identifier(implementation, "implementation")
    if type(source) is not str or not re.fullmatch("[0-9a-f]{40}", source):
        raise LedgerError("require an exact implementation commit")
    for value in (dependencies, specification, evidence):
        commitment(value)
    result = dict(implementation=implementation, source=source, dependencies=dependencies,
                  specification=specification, evidence=evidence)
    if interpreter is not None:
        from cryptogenesis.crypto import _decode_base64
        from sovereign_compute.portable_runtime import MAX_MODULE_BYTES

        _decode_base64(interpreter, MAX_MODULE_BYTES)
        result["interpreter"] = interpreter
    if reservation is not None:
        from sovereign_compute import capacity_v6_intent, capacity_v7_renewal
        specs = {application_storage.GOVERNED: application_storage.specification,
                 native_accounts.IMPLEMENTATION: native_accounts.specification,
                 capacity_v6_intent.PROFILE: capacity_v6_intent.specification,
                 capacity_v7_renewal.PROFILE: capacity_v7_renewal.specification}
        if interpreter is not None or implementation not in specs or specification != specs[implementation](reservation):
            raise LedgerError("invalid resource descriptor for qualified storage")
        result["reservation"] = deepcopy(reservation)
    return result


def validate_descriptor(value):
    fields = FIELDS | {"interpreter"} if type(value) is dict and "interpreter" in value else FIELDS
    if type(value) is dict and "reservation" in value:
        fields = fields | {"reservation"}
    checked = descriptor(**_object(value, fields, "capability descriptor"))
    if checked != value:
        raise LedgerError("noncanonical interpreter descriptor")
    return checked


def active(state, component):
    return deepcopy(state.get(FIELD, {}).get("active", {}).get(component))


def authority(component):
    from sovereign_compute.portable_runtime import PREFIX
    from sovereign_compute import erc1820_predeploy

    if component == erc1820_predeploy.COMPONENT:
        return "evm"
    if component == native_accounts.COMPONENT:
        return "storage"
    return "wasm" if component.startswith(PREFIX) else component


def predecessor(installed, component):
    if component == native_accounts.COMPONENT:
        return installed.get(component) or installed.get("storage")
    if authority(component) != component and component in installed:
        raise LedgerError("guest runtime versions are immutable; enroll a new versioned slot")
    return installed.get(authority(component))


def configure(ledger, genesis, state, seen_keys, admitted):
    fields = {"constitution", "reviewers", "active"}
    if "history" in genesis[FIELD]:
        fields.add("history")
        if not archive.enrollment(genesis):
            raise LedgerError("unsupported authenticated evolution archive")
    config = _object(genesis[FIELD], fields, "evolution genesis")
    if ("financial_authority" in genesis or genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
            or config["constitution"] != constitution.pin()):
        raise LedgerError("evolution requires explicit valueless sustained rounds and the original constitution")
    installed = dict(BASE)
    if finality_construction.COMPONENT in _object(config["active"], label="initial implemented capabilities"):
        installed[finality_construction.COMPONENT] = finality_construction.ORIGINAL
    if upgrade_review.COMPONENT in config["active"]:
        if genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0} or "governors" not in genesis:
            raise LedgerError("governance succession needs distinct governors and valueless TEST")
        installed[upgrade_review.COMPONENT] = upgrade_review.ORIGINAL
    if peer_wire.COMPONENT in config["active"]:
        installed[peer_wire.COMPONENT] = peer_wire.HTTP
    if application_storage.COMPONENT in config["active"]:
        enrollment = genesis.get("native_compute", {}).get("storage")
        if enrollment is None:
            raise LedgerError("application storage governance needs an enrolled physical reservation")
        installed[application_storage.COMPONENT] = application_storage.GENESIS
    if validator_compensation.COMPONENT in config["active"]:
        validator_compensation.validate_genesis(genesis)
        installed[validator_compensation.COMPONENT] = validator_compensation.BASELINE
    baseline = _object(config["active"], set(installed), "initial implemented capabilities")
    policies = _object(config["reviewers"], set(installed), "independent capability reviewer policies")
    for component, expected in installed.items():
        value = validate_descriptor(baseline[component])
        if value["implementation"] != expected or "interpreter" in value or "reservation" in value:
            raise LedgerError("unsupported baseline implementation")
        if component == upgrade_review.COMPONENT:
            upgrade_review.validate(value, expected)
        if component == validator_compensation.COMPONENT:
            validator_compensation.validate_descriptor(value, expected)
        ledger._policy(policies[component], state["retired_families"], expected_version=1, admitted=admitted)
        ledger._unique_genesis_keys(policies[component], seen_keys)
    state[FIELD] = {"active": deepcopy(baseline), "transitions": []}
    if archive.enrollment(genesis):
        state[FIELD]["archive"] = archive.origin(baseline, config["constitution"])


def _edge(component, previous, successor):
    from sovereign_compute import erc1820_predeploy
    if component == erc1820_predeploy.COMPONENT:
        erc1820_predeploy.validate_edge(previous,successor)
        return
    if successor.get("implementation")==erc1820_predeploy.IMPLEMENTATION:
        raise LedgerError("canonical ERC1820 descriptor belongs only to its exact execution slot")
    if component == upgrade_review.COMPONENT:
        upgrade_review.validate(previous, upgrade_review.ORIGINAL)
        upgrade_review.validate(successor, upgrade_review.BOUND)
        return
    if component == application_storage.COMPONENT:
        application_storage.validate_edge(previous, successor)
        return
    if component == native_accounts.COMPONENT:
        native_accounts.validate_edge(previous, successor)
        return
    if "reservation" in successor:
        from sovereign_compute import capacity_v7_renewal

        # The new EVM-native capacity reservation is a distinct, exact EVM
        # descriptor bound by the execution-domain governor/reviewer edge below.
        # It cannot be used to authorize application storage or other domains.
        if component != "evm" or successor["implementation"] not in capacity_v7_renewal.PROFILES:
            raise LedgerError("only an authorized resource-bearing domain may change its reservation")
    if authority(component) != component:
        from sovereign_compute import portable_runtime
        portable_runtime.validate(component, previous, successor)
        return
    if "interpreter" in successor:
        raise LedgerError("only a named guest runtime slot may carry an interpreter")
    if previous == successor:
        raise LedgerError("successor repeats active descriptor")
    if component == validator_compensation.COMPONENT:
        validator_compensation.validate_descriptor(previous, validator_compensation.BASELINE)
        validator_compensation.validate_descriptor(successor, validator_compensation.SUCCESSOR)
    if component == peer_wire.COMPONENT:
        peer_wire.validate(previous, successor)
    if component == finality_construction.COMPONENT:
        finality_construction.validate(previous, successor)
    if component in ("consensus", "storage"):
        from .evolution_transitions import validate_admission
        validate_admission(component, previous, successor)
    if component == "wasm" and (previous["implementation"], successor["implementation"]) != (BASE[component], RUNTIME[component]):
        raise LedgerError("execution binary does not support the requested edge")
    if component == "wasm":
        from sovereign_compute.wasm_memory import validate_descriptor as validate_wasm
        validate_wasm(successor)
    if component == "evm":
        from sovereign_compute import evm, forks, prague, prague_resources, prague_state_intent, prague_temporal_intent

        from sovereign_compute import capacity_v6_intent, capacity_v7_renewal
        edge = (previous["implementation"], successor["implementation"])
        if successor["implementation"] == capacity_v7_renewal.PROFILE:
            capacity_v7_renewal.validate_edge(previous,successor)
            return
        if successor["implementation"] == capacity_v6_intent.PROFILE:
            capacity_v6_intent.validate_edge(previous,successor)
            return
        if successor["implementation"] in forks.PROFILES:
            forks.validate_edge(previous, successor)
            return
        if edge == (BASE["evm"], evm.PROFILE):
            specification = evm.specification()
        elif edge == (evm.PROFILE, prague.PROFILE):
            specification = prague.specification()
        elif edge == (prague.PROFILE, prague_resources.PROFILE):
            from sovereign_compute import prague_resource_execution

            if previous["specification"] != prague.specification() or previous["dependencies"] != prague.dependencies():
                raise LedgerError("Prague resource admission requires the exact active sparse predecessor")
            specification = prague_resource_execution.specification()
        elif edge == (prague_resources.PROFILE, prague_temporal_intent.PROFILE):
            from sovereign_compute import prague_resource_execution, prague_temporal_execution

            if (previous["specification"] != prague_resource_execution.specification()
                    or previous["dependencies"] != prague.dependencies()):
                raise LedgerError("certified-time Prague requires the exact active resource predecessor")
            specification = prague_temporal_execution.specification()
        elif edge == (prague_temporal_intent.PROFILE, prague_state_intent.PROFILE):
            from sovereign_compute import prague_state_execution, prague_temporal_execution

            if (previous["specification"] != prague_temporal_execution.specification()
                    or previous["dependencies"] != prague.dependencies()):
                raise LedgerError("authenticated storage requires the exact certified-time predecessor")
            specification = prague_state_execution.specification()
        else:
            raise LedgerError("execution binary does not support the requested Prague edge")
        if successor["specification"] != specification or successor["dependencies"] != prague.dependencies():
            raise LedgerError("Prague descriptor differs from the reviewed adapter or dependency lock")
    # Verification candidates run outside finality. An unfamiliar evaluator has no
    # production privilege; each relying client independently enrolls exact code.


def requirements(ledger, state, payload):
    record = state.get(FIELD)
    if record is None:
        raise LedgerError("capability admission was not opted into at genesis")
    _transition(payload)
    upgrade_review.validate_review(record["active"], payload, state.get("governors"))
    component = _identifier(payload["component"], "capability slot")
    if "test_federation" in ledger._genesis:
        from .native_federation import check_component
        check_component(component)
    role = authority(component)
    if role not in DOMAINS or role not in record["active"]:
        raise LedgerError("unknown capability authority domain")
    _integer(payload["height"], 1, label="activation height")
    if (payload["height"] != ledger.height + 1 or payload["parent"] != ledger.tip
            or payload["state_root"] != ledger.state_commitment(state) or ("archive" not in record and len(record["transitions"]) >= MAX_TRANSITIONS)):
        raise LedgerError("transition requires the exact outgoing checkpoint and available journal capacity")
    if "archive" in record and component not in record["active"] and len(record["active"]) >= archive.MAX_ACTIVE_SLOTS:
        raise LedgerError("active capability slot budget is exhausted")
    previous = predecessor(record["active"], component)
    if payload["previous"] != digest("evolution-capability-v1", previous):
        raise LedgerError("predecessor descriptor differs")
    constitution.review(ledger._genesis[FIELD]["constitution"], payload["constitution"],
                        changes=[DOMAINS[role]], action="ordinary")
    _edge(component, previous, validate_descriptor(payload["successor"]))
    from sovereign_compute import erc1820_predeploy
    if component == erc1820_predeploy.COMPONENT:
        erc1820_predeploy.requirements(ledger,state)
    if component == validator_compensation.COMPONENT:
        validator_compensation.require_activation(state, payload)
    if component == "evm":
        from sovereign_compute import forks, prague_state_intent, prague_temporal_intent

        from sovereign_compute import capacity_v7_renewal
        implementation = payload["successor"]["implementation"]
        if implementation in capacity_v7_renewal.PROFILES:
            if ("financial_authority" in ledger._genesis or not ledger.requires_certified_time
                    or payload["height"] != payload["successor"]["reservation"]["policy"]["activation_height"]):
                raise LedgerError("capacity v6 requires exact prospective valueless certified-time authority")
        if implementation in forks.PROFILES and "financial_authority" in ledger._genesis:
            raise LedgerError("execution fork restricted to TEST")
        if implementation == forks.OSAKA and forks.P256 in state.get("compute", {}).get("evm", {}):
            raise LedgerError("Osaka would shadow an existing account")
        if implementation in (prague_temporal_intent.PROFILE, prague_state_intent.PROFILE):
            if "certified_time" not in ledger._genesis:
                raise LedgerError("certified-time execution requires its immutable genesis policy")
        if implementation == prague_temporal_intent.PROFILE:
            if state.get("compute", {}).get("evm"):
                raise LedgerError("certified-time admission requires empty legacy EVM state")
        elif implementation == prague_state_intent.PROFILE:
            from . import state_pages

            if not ledger.requires_certified_time:
                raise LedgerError("authenticated storage cannot change a legacy contract clock")
            state_pages.check_application_reservation(state["compute"], migrating_slots=True)
    if component == application_storage.COMPONENT:
        application_storage.validate_growth(state.get("compute", {}).get("storage"), payload["successor"]["reservation"])
    if component == native_accounts.COMPONENT and payload["successor"]["reservation"]["accounts"] < len(state["accounts"]):
        raise LedgerError("the native account reservation cannot exclude existing accounts")
    return ledger._genesis[FIELD]["reviewers"][role]


def _validate_approved_code(component, successor):
    from sovereign_compute import erc1820_predeploy
    if component == erc1820_predeploy.COMPONENT:
        erc1820_predeploy.validate_descriptor(successor)
        return
    if component != native_accounts.COMPONENT and authority(component) != component:
        from sovereign_compute.portable_runtime import validate_code
        validate_code(successor)


def activate(ledger, state, payload):
    # The ledger has authenticated the governor quorum and domain reviewer before compilation.
    _validate_approved_code(payload["component"], payload["successor"])
    record = state[FIELD]
    from sovereign_compute import erc1820_predeploy
    if payload["component"] == erc1820_predeploy.COMPONENT:
        erc1820_predeploy.activate(ledger,state)
    if payload["component"] == validator_compensation.COMPONENT:
        validator_compensation.authorize_activation(ledger, state, payload)
    if payload["component"] == application_storage.COMPONENT:
        state["compute"]["storage"] = deepcopy(payload["successor"]["reservation"])
    if payload["component"] == "evm":
        from sovereign_compute import prague_state_intent, prague_temporal_intent

        from sovereign_compute import capacity_v7_renewal
        implementation = payload["successor"]["implementation"]
        if implementation == capacity_v7_renewal.PROFILE:
            capacity_v7_renewal.remember(state,record["active"]["evm"],payload["successor"],payload["height"])
        if implementation == prague_temporal_intent.PROFILE:
            state["certified_time"]["activation_height"] = payload["height"]
        elif implementation == prague_state_intent.PROFILE:
            from . import evm_storage

            evm_storage.migrate(state["compute"], payload["height"])
    if "archive" in record and len(record["transitions"]) == archive.WINDOW:
        record["archive"] = archive.fold(record["archive"], record["transitions"])
        record["transitions"] = []
    record["active"][payload["component"]] = deepcopy(payload["successor"])
    record["transitions"].append(deepcopy(payload))


def validate_snapshot(genesis, state, height):
    if FIELD not in genesis:
        if FIELD in state:
            raise LedgerError("unapproved evolution state")
        return
    fields = {"active", "transitions"} | ({"archive"} if archive.enrollment(genesis) else set())
    from sovereign_compute import capacity_v7_renewal
    if state.get(FIELD,{}).get("active",{}).get("evm",{}).get("implementation")==capacity_v7_renewal.PROFILE:
        fields.add(capacity_v7_renewal.HISTORY)
    record = _object(state.get(FIELD), fields, "capability snapshot")
    journal = record["transitions"]
    if type(journal) is not list or len(journal) > (archive.WINDOW if "archive" in record else MAX_TRANSITIONS):
        raise LedgerError("invalid capability lineage")
    expected = deepcopy(genesis[FIELD]["active"])
    previous_height = 0
    if "archive" in record:
        checkpoint = record["archive"]
        archive.validate_anchor(genesis, checkpoint, height)
        expected = deepcopy(checkpoint["active"])
        previous_height = checkpoint["height"]
        if checkpoint["count"] and not journal:
            raise LedgerError("archived journal requires its successor transition")
    from sovereign_compute.native import commitment
    for row in journal:
        _transition(row)
        upgrade_review.validate_review(expected, row)
        if upgrade_review.BINDING in row:
            members = set(row[upgrade_review.BINDING])
            authorities = set(genesis["governors"])
            if type(state.get("retired_governors")) is not list:
                raise LedgerError("missing retired governor identities")
            known = set(_object(state.get("governors"), label="current governors"))
            known.update(_identifier(name, "retired governor") for name in state["retired_governors"])
            if len(members) < 2 * len(authorities) // 3 + 1 or len(members) > len(authorities) or members - known:
                raise LedgerError("snapshot review does not name a historical governor quorum")
        key = _identifier(row["component"], "capability slot")
        prior = predecessor(expected, key)
        if prior is None or row["constitution"] != constitution.pin() or row["previous"] != digest("evolution-capability-v1", prior):
            raise LedgerError("capability lineage differs from its predecessor")
        commitment(row["parent"])
        commitment(row["state_root"])
        previous_height = _integer(row["height"], previous_height+1, height, "transition height")
        successor = validate_descriptor(row["successor"])
        _edge(key, prior, successor)
        if (key == "evm" and successor["implementation"] in capacity_v7_renewal.PROFILES
                and ("financial_authority" in genesis or "certified_time" not in genesis
                     or successor["reservation"]["policy"]["activation_height"] != row["height"])):
            raise LedgerError("snapshot capacity activation differs from prospective TEST authority")
        if key == application_storage.COMPONENT:
            before = prior.get("reservation", genesis["native_compute"]["storage"])
            application_storage.validate_growth(before, successor["reservation"])
        _validate_approved_code(key, successor)
        expected[key] = successor
    if "archive" in record and len(expected) > archive.MAX_ACTIVE_SLOTS:
        raise LedgerError("active capability slot budget is exhausted")
    if record["active"] != expected:
        raise LedgerError("active registry differs from its lineage")
    from sovereign_compute import erc1820_predeploy
    erc1820_predeploy.validate_snapshot(genesis,state)
    if validator_compensation.implementation(state) == validator_compensation.SUCCESSOR and state["fee_fraction"]:
        raise LedgerError("the certified compensation cutover cannot retain unpaid legacy fee carry")
    from sovereign_compute import prague_state_intent, prague_temporal_intent

    if expected["evm"]["implementation"]==capacity_v7_renewal.PROFILE:
        capacity_v7_renewal.validate_history(state,height)
    if (expected["evm"]["implementation"] in (prague_temporal_intent.PROFILE, prague_state_intent.PROFILE, *capacity_v7_renewal.PROFILES)
            and "certified_time" not in genesis):
        raise LedgerError("certified-time execution requires its immutable genesis policy")
