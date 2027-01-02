"""TEST-only v6 capacity contract; v5 predecessor remains byte-identical.

The existing native governor quorum and independent execution reviewer authenticate
the descriptor. Laboratory measurement documents are not independent field proof.
This first profile changes admitted gas/reservations, not Ethereum envelope rules.
"""
from hashlib import sha256
from pathlib import Path
from cryptogenesis.codec import MAX_BYTES, canonical, digest
from cryptogenesis.ledger import LedgerError, _integer, _object
from . import evm, prague, prague_resources, prague_state_intent, prague_state_execution
from . import capacity_policy_v6 as policy

PROFILE = "eels-prague-authenticated-capacity-v6-test"
ACTIONS = ("evm_create", "evm_call")

def verify_reservation(reservation):
    _object(reservation, {"policy", "measurement", "overhead"}, "capacity-v6 reservation")
    p,e=reservation["policy"],reservation["measurement"]
    try:
        result=policy.verify_policy(p,e)
        if p["mode"] != policy.NATIVE:
            raise LedgerError("v6 TEST only admits native message gas; Ethereum transaction equivalence is separate")
        # These are explicitly inherited v5 implementation bounds, not new
        # universal capacity caps. A separately qualified successor can lift them.
        bounds={"wire_bytes":MAX_BYTES,"calldata_bytes":evm.MAX_INPUT,
                "account_reads":prague.MAX_ADDRESSES,"account_writes":prague.MAX_RECORDS,
                "slot_reads":prague_state_intent.MAX_SLOT_READS,
                "slot_writes":prague_state_intent.MAX_SLOT_WRITES,"state_reply_bytes":MAX_BYTES,
                "log_bytes":evm.MAX_LOG_BYTES,"return_bytes":evm.MAX_RETURN_BYTES,
                "runtime_code_bytes":evm.MAX_CODE_BYTES}
        if any(p["tx"][k]>v for k,v in bounds.items()):
            raise LedgerError("v6 exceeds an inherited v5 worker/codec limit")
        policy.reserve_block(p,height=p["activation_height"],active_commitment=result,
                             overhead=reservation["overhead"],reservations=[p["tx"]])
        return result
    except policy.CapacityError as error:
        raise LedgerError(str(error)) from error

def specification(reservation):
    identity=verify_reservation(reservation)
    base=Path(__file__).parent
    files=("capacity_v6_intent.py","capacity_v6_execution.py","capacity_v6_worker.py","capacity_policy_v6.py")
    return digest("native-capacity-v6-test",{"predecessor":prague_state_execution.specification(),
                   "policy":identity,"reservation":reservation,
                   "files":{f:sha256((base/f).read_bytes()).hexdigest() for f in files}})

def descriptor_matches(value):
    return bool(value and value.get("implementation")==PROFILE
        and type(value.get("reservation")) is dict
        and value.get("dependencies")==prague.dependencies()
        and value.get("specification")==specification(value["reservation"])
        and value.get("source")==value["reservation"]["policy"]["source_commit"]
        and value.get("evidence")==digest("capacity-v6-measurement",value["reservation"]["measurement"]))

def active(state):
    d=state.get("evolution_registry",{}).get("active",{}).get("evm")
    if d and d.get("implementation")==PROFILE:
        if not descriptor_matches(d):
            raise LedgerError("invalid authenticated capacity descriptor")
        return True
    return False

def validate_edge(previous,successor):
    if (previous.get("implementation")!=prague_state_intent.PROFILE
            or previous.get("specification")!=prague_state_execution.specification()
            or previous.get("dependencies")!=prague.dependencies()
            or not descriptor_matches(successor)):
        raise LedgerError("capacity v6 requires its exact authenticated-storage v5 predecessor")
    if successor["reservation"]["policy"]["predecessor"]!=policy.commitment(previous):
        raise LedgerError("capacity reservation does not bind exact outgoing descriptor")

def prepare(action,data,reservation,*,wire_bytes=1):
    if action not in ACTIONS:
        raise LedgerError("capacity v6 admits only standalone native create/call")
    fields={"runtime","policy","reservation","data","gas","value"}
    if action=="evm_call": fields|={"to","code"}
    _object(data,fields,"capacity v6 signed intent")
    p=reservation["policy"]
    identity=verify_reservation(reservation)
    if data["runtime"]!=PROFILE or data["policy"]!=identity:
        raise LedgerError("stale or wrong signed capacity policy")
    raw=evm.hex_bytes(data["data"],evm.MAX_INPUT,label="capacity input")
    if action=="evm_create" and not raw:
        raise LedgerError("capacity creation requires initcode")
    if action=="evm_call":
        from .native import commitment
        evm.hex_bytes(data["to"],20,exact=20,label="capacity target")
        commitment(data["code"])
    _integer(data["gas"],1,label="signed capacity gas")
    _integer(data["value"],label="capacity native value")
    try:
        vector=policy.vector(data["reservation"])
        if data["gas"]!=vector["gas"]:
            raise LedgerError("signed gas differs from resource vector")
        policy.validate_intent(p,active_commitment=identity,height=p["activation_height"],
                               action=action,calldata=raw,envelope_bytes=wire_bytes,reservation=vector)
        policy.reserve_block(p,height=p["activation_height"],active_commitment=identity,
                             overhead=reservation["overhead"],reservations=[vector])
    except policy.CapacityError as error:
        raise LedgerError(str(error)) from error
    return {k:v for k,v in data.items() if k not in ("runtime","policy","reservation")}

def required_fee(data,reservation):
    try: return policy.fee(reservation["policy"],data["reservation"])
    except policy.CapacityError as error: raise LedgerError(str(error)) from error

def review(payload,reservation):
    return {"evm_runtime":PROFILE,"evm_capacity_policy":verify_reservation(reservation),
            "evm_resource_reservation":payload["input"]["reservation"],
            "evm_fee_settlement":"declared wire reservation (signed bytes bounded); verified execution-resource counts; storage growth is conservative reserved footprint; max prefund/refund"}

def validate_receipt(receipt,action,gas):
    # Old validation intentionally remains unchanged; use its shape with zero
    # gas then independently validate against this action's signed reservation.
    _integer(receipt["gas_used"],0,gas,"capacity consumed gas")
    prague_resources_gas_shape={**receipt,"gas_used":0}
    from .prague_resource_execution import validate_receipt as v5_shape
    v5_shape(prague_resources_gas_shape,action)

def validate_meter(receipt,reservation):
    p=reservation["policy"]
    m=_object(receipt.get("capacity_meter"),{"actual","settlement"},"capacity meter")
    s=m["settlement"]
    if type(s) is not dict or s.get("policy")!=policy.commitment(p):
        raise LedgerError("wrong receipt capacity policy")
    actual=m["actual"]
    outcome=s.get("outcome")
    gas=actual.get("gas") if type(actual) is dict else None
    try:
        want=policy.settle(p,reservation=s["reserved"],actual=actual,outcome=outcome,
                           worker_gas_used=gas)
        policy.reserve_block(p,height=p["activation_height"],active_commitment=policy.commitment(p),
                             overhead=reservation["overhead"],reservations=[s["reserved"]])
        if actual["wire_bytes"] != s["reserved"]["wire_bytes"]:
            raise LedgerError("signed ingress reservation differs")
    except (policy.CapacityError,KeyError,TypeError) as error:
        raise LedgerError("invalid capacity settlement") from error
    if (s!=want or receipt["fee"]!=s["charged_fee"]
            or (receipt["status"]=="committed")!=s["commit_effects"]
            or (receipt["status"]=="committed" and receipt.get("fuel_used")!=gas)):
        raise LedgerError("capacity receipt settlement mismatch")
    if "evm" in receipt:
        validate_receipt(receipt["evm"],receipt["action"],s["reserved"]["gas"])
        if outcome == "resource-exhausted" or receipt["evm"]["outcome"] != outcome:
            raise LedgerError("capacity receipt outcome differs from authenticated resource meter")
        if receipt["evm"]["gas_used"]!=gas:
            raise LedgerError("capacity receipt gas differs from authenticated resource meter")
    elif outcome=="success":
        raise LedgerError("successful capacity execution requires authenticated EVM receipt")
