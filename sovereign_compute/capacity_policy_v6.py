"""Prospective capacity policy candidate; pure accounting, NOT an execution adapter.
Call only after the native governance/evidence verifier has authenticated the
descriptor and exact active policy at the predecessor checkpoint.
"""
from hashlib import sha256
import json
import re

PROFILE = "sovereign-capacity-policy-v1"
OSAKA = "osaka-transaction-equivalent"
NATIVE = "sovereign-native-message"
EIP7825 = 1 << 24
EIP170 = 24_576
EIP3860 = 49_152
# Existing native signed-integer representation, not a chosen resource quota.
MAX_INT = (1 << 63) - 1
DIMS = ("gas", "wire_bytes", "calldata_bytes", "account_reads", "account_writes",
        "slot_reads", "slot_writes", "state_reply_bytes", "log_bytes", "return_bytes",
        "storage_growth_bytes", "runtime_code_bytes")


class CapacityError(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise CapacityError(message)


def integer(value, minimum=0):
    require(type(value) is int and minimum <= value <= MAX_INT, "invalid native integer")
    return value


def vector(value):
    require(type(value) is dict and set(value) == set(DIMS), "invalid resource vector")
    return {k: integer(value[k]) for k in DIMS}


def fields(obj, expected):
    require(type(obj) is dict and set(obj) == set(expected), "noncanonical fields")


def statement(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def commitment(obj):
    return sha256(b"sovereign-capacity-policy-v1\0" + statement(obj)).hexdigest()


def digest(value, n=64):
    require(type(value) is str and re.fullmatch(f"[0-9a-f]{{{n}}}", value) is not None,
            "invalid exact source or evidence digest")
    return value


def fits(actual, limit):
    return all(actual[k] <= limit[k] for k in DIMS)


def add(a, b):
    return {k: integer(a[k] + b[k]) for k in DIMS}


def zeros():
    return dict.fromkeys(DIMS, 0)


def verify_policy(policy, evidence):
    fields(policy, ("schema", "mode", "source_commit", "predecessor", "activation_height",
                    "evidence", "tx", "block", "rates", "base_fee"))
    require(policy["schema"] == PROFILE and policy["mode"] in (OSAKA, NATIVE), "unsupported policy")
    digest(policy["source_commit"], 40)
    digest(policy["predecessor"])
    digest(policy["evidence"])
    integer(policy["activation_height"], 1)
    tx, block, rates = map(vector, (policy["tx"], policy["block"], policy["rates"]))
    require(tx["gas"] > 0 and tx["wire_bytes"] > 0 and fits(tx, block),
            "transaction reservation exceeds block or is zero")
    if policy["mode"] == OSAKA:
        require(tx["gas"] <= EIP7825, "EIP-7825 transaction gas ceiling")
    # Evidence is an authenticated benchmark artifact, not an operator assertion.
    # Caller MUST verify its independent signatures/constitution; this function
    # verifies integrity and exact capacity relationship, not their trustworthiness.
    fields(evidence, ("schema", "mode", "source_commit", "measurement_sha256",
                      "tx_qualified", "block_qualified"))
    require(evidence["schema"] == "capacity-measurement-v1", "wrong evidence schema")
    digest(evidence["measurement_sha256"])
    require(evidence["mode"] == policy["mode"] and evidence["source_commit"] == policy["source_commit"]
            and commitment(evidence) == policy["evidence"], "evidence binding mismatch")
    require(fits(tx, vector(evidence["tx_qualified"])) and fits(block, vector(evidence["block_qualified"])),
            "capacity exceeds qualified evidence")
    integer(policy["base_fee"], 1)
    require(all(rates[k] > 0 for k in ("gas", "wire_bytes", "storage_growth_bytes")),
            "unpriced gas, ingress or durable growth")
    fee(policy, tx)
    return commitment(policy)


def admit_transition(previous, policy, evidence, *, next_height, outgoing_policy_commitment):
    """Call INSIDE existing authenticated governance/review transaction application."""
    require(policy["predecessor"] == outgoing_policy_commitment, "wrong outgoing capacity commitment")
    if previous is not None:
        require(commitment(previous) == outgoing_policy_commitment, "stale outgoing capacity policy")
        require(policy["activation_height"] > previous["activation_height"], "nonprospective policy")
        require(previous["mode"] == policy["mode"], "different execution semantics require a separate profile edge")
    require(integer(next_height, 1) == policy["activation_height"], "wrong activation height")
    return verify_policy(policy, evidence)


def limits(policy, *, height, active_commitment):
    require(integer(height, 1) >= policy["activation_height"]
            and commitment(policy) == active_commitment, "unadmitted or stale capacity policy")
    return vector(policy["tx"]), vector(policy["block"])


def intrinsic_and_floor(calldata, *, creation):
    """Supported Osaka legacy/no-access-list/no-blob intrinsic and EIP-7623 floor.
    Do not use to attest full Ethereum transaction equivalence unless the worker
    reports exact post-refund gas and the other transaction rules are qualified.
    """
    require(type(calldata) is bytes and type(creation) is bool, "invalid calldata/action")
    if creation:
        require(len(calldata) <= EIP3860, "EIP-3860 initcode ceiling")
    tokens = sum(1 if b == 0 else 4 for b in calldata)
    intrinsic = 21_000 + 4 * tokens
    if creation:
        intrinsic += 32_000 + 2 * ((len(calldata) + 31) // 32)
    return integer(intrinsic), integer(21_000 + 10 * tokens)


def validate_intent(policy, *, active_commitment, height, action, calldata, envelope_bytes, reservation):
    tx, _ = limits(policy, height=height, active_commitment=active_commitment)
    require(action in ("evm_create", "evm_call"), "unsupported EVM action")
    require(type(calldata) is bytes, "invalid EVM bytes")
    declared = vector(reservation)
    require(fits(declared, tx), "transaction exceeds admitted capacity")
    # Wire bytes count exact signed envelope, supplied by native codec.
    require(declared["calldata_bytes"] >= len(calldata)
            and declared["wire_bytes"] >= integer(envelope_bytes, 1)
            and declared["wire_bytes"] >= len(calldata), "underdeclared input or wire")
    gas = declared["gas"]
    require(gas > 0, "missing gas reservation")
    if policy["mode"] == OSAKA:
        require(gas <= EIP7825, "EIP-7825 transaction gas ceiling")
        intrinsic, floor = intrinsic_and_floor(calldata, creation=action == "evm_create")
        require(gas >= max(intrinsic, floor), "transaction gas below intrinsic/floor")
        return gas - intrinsic, intrinsic, floor
    return gas, 0, 0


def validate_creation_runtime(policy, runtime, reservation):
    require(type(runtime) is bytes, "invalid deployed runtime")
    if policy["mode"] == OSAKA:
        require(len(runtime) <= EIP170, "EIP-170 runtime size")
    length = integer(len(runtime))
    declared = vector(reservation)
    require(length <= declared["runtime_code_bytes"] <= policy["tx"]["runtime_code_bytes"]
            and length <= declared["storage_growth_bytes"], "runtime exceeds signed code/storage reservation")
    return length


def reserve_block(policy, *, height, active_commitment, overhead, reservations):
    tx, block = limits(policy, height=height, active_commitment=active_commitment)
    total = vector(overhead)  # native PQ signatures, seals, framing etc., measured not invented
    require(fits(total, block), "block overhead exceeds admitted resources")
    for reservation in reservations:
        reservation = vector(reservation)
        require(fits(reservation, tx), "block contains unadmitted transaction")
        total = add(total, reservation)
        require(fits(total, block), "aggregate block resource reservation exceeded")
    return total


def fee(policy, resources):
    resources, rates = vector(resources), vector(policy["rates"])
    result = integer(policy["base_fee"], 1)
    for k in DIMS:
        result = integer(result + integer(resources[k] * rates[k]))
    return result


def settle(policy, *, reservation, actual, outcome, intrinsic=0, floor=0, worker_gas_used=None):
    """Deterministic settlement only after validated operation/result.
    Worker unavailability must be an exception with NO receipt/fee settlement.
    For resource exhaustion charge reserved resources and roll back state.
    """
    reserved, metered = vector(reservation), vector(actual)
    require(fits(reserved, vector(policy["tx"])), "settlement reservation exceeds policy")
    require(outcome in ("success", "reverted", "resource-exhausted"), "not a deterministic outcome")
    if outcome == "resource-exhausted":
        require(not fits(metered, reserved), "no authenticated resource overrun")
        charged = reserved
    else:
        require(fits(metered, reserved), "actual resources exceed reservation")
        require(outcome == "success" or metered["storage_growth_bytes"] == 0,
                "revert must not persist state growth")
        require(worker_gas_used is not None, "missing authenticated worker gas")
        post_refund = integer(worker_gas_used)
        intrinsic, floor = integer(intrinsic), integer(floor)
        # worker_gas_used excludes intrinsic, after refund (if the mode
        # claims Ethereum tx semantics). Exact opcode/refund checks are adapter work.
        require(intrinsic <= reserved["gas"] and post_refund <= reserved["gas"] - intrinsic,
                "execution exceeds signed gas")
        metered_gas = max(integer(intrinsic + post_refund), floor)
        if policy["mode"] == NATIVE:
            require(intrinsic == floor == 0, "native message gas context mismatch")
        require(metered["gas"] == metered_gas and metered_gas <= reserved["gas"],
                "fee meter differs from authenticated gas")
        charged = metered
    prefund, total = fee(policy, reserved), fee(policy, charged)
    require(total <= prefund, "overcharged reservation")
    return {"policy": commitment(policy), "outcome": outcome, "reserved": reserved,
            "charged": charged, "reserved_fee": prefund, "charged_fee": total,
            "refund": prefund - total, "commit_effects": outcome == "success"}
