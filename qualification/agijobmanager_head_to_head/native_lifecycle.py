"""Prepare, execute in a disposable lab, and keylessly verify the frozen native V5 workload."""

from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from fcntl import LOCK_EX, LOCK_NB, flock
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import resource
import time

from eth_abi import decode, encode
from eth_utils import keccak

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.evolution_registry import active
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.wallet_journey import SealingFixture
from sovereign_compute import evm, native_sdk, prague_state_execution, prague_state_intent


DIRECTORY = Path(__file__).resolve().parent
FREEZE_SHA = "030878abeee9623be15d10be35ab57e1361e4648355460b48076d6fdd4ce2e2e"
GETH_SHA = "8a8cfecc0477d869270835f922f70c5e4807a9ad5cb859c551f06f7e099c0b52"
USERS = ("employer", "agent", "reviewer1", "reviewer2", "reviewer3")
REVIEWERS = USERS[2:]
ROLES = ("governor", *USERS, "recipient30", "recipient10")
LIABILITIES = ("lockedEscrow", "lockedAgentBonds", "lockedValidatorBonds", "lockedDisputeBonds", "lockedClaims")
GAS_LIMIT = 2_000_000
ZERO = "00" * 20


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_json(path, expected):
    require(type(expected) is str and bool(re.fullmatch(r"[0-9a-f]{64}", expected)),
            "supply a separate lower-case SHA-256 commitment")
    with path.open("rb") as stream:
        raw = stream.read(8 * 1024 * 1024 + 1)
    require(len(raw) <= 8 * 1024 * 1024, "input exceeds the local qualification size limit")
    require(sha256(raw).hexdigest() == expected, f"input digest mismatch: {path.name}")
    return json.loads(raw)


def references():
    frozen = checked_json(DIRECTORY / "freeze.json", FREEZE_SHA)
    geth = checked_json(DIRECTORY / "evidence/geth-prague-execution.json", GETH_SHA)
    require(geth["status"] == "PASS_LOCAL_GETH_DEV", "the pinned Geth comparator has no passing lifecycle")
    return frozen, geth


def address(value):
    require(type(value) is str and bool(re.fullmatch(r"(?:0x)?[0-9a-fA-F]{40}", value)), "invalid EVM address")
    return value.removeprefix("0x").lower()


def selector(signature):
    return keccak(text=signature)[:4].hex()


def calldata(signature, arguments=()):
    signature_types = signature.removesuffix(")").split("(", 1)[1]
    return selector(signature) + encode(signature_types.split(",") if signature_types else [], arguments).hex()


@dataclass(frozen=True)
class Step:
    label: str
    actor: str
    target: str
    signature: str
    args: tuple
    refusal: str | None = None

    @property
    def data(self):
        return calldata(self.signature, self.args)


def steps(work, addresses, token, manager):
    """The sequence and position of controls match geth_lane.mjs exactly."""
    users = work["initial_micro_units"]
    accepted, refunded = work["accepted_job"], work["refund_job"]
    duration = work["assignment_timeout_seconds"]
    operation = []

    def add(actor, signature, *args, target=manager, refusal=None):
        label = actor + " " + signature.split("(", 1)[0]
        operation.append(Step(label, actor, target, signature, args, refusal))

    for role in USERS:
        add("governor", "mint(address,uint256)", addresses[role], users[role], target=token)
    for role in USERS:
        add(role, "approve(address,uint256)", manager, users[role], target=token)
    add("governor", "addAdditionalAgent(address)", addresses["agent"])
    for role in REVIEWERS:
        add("governor", "addAdditionalValidator(address)", addresses[role])
    add("governor", "unpauseIntake()")
    add("employer", "createJob(string,uint256,uint256,string)", accepted["spec"], accepted["payout_micro_units"],
        duration, accepted["details"])
    add("agent", "applyForJob(uint256,string,bytes32[])", 0, "", [])
    add("agent", "requestJobCompletion(uint256,string)", 0, accepted["delivery"])
    for role in REVIEWERS:
        add(role, "validateJob(uint256,string,bytes32[])", 0, "", [])
    add("reviewer1", "finalizeJob(uint256)", 0, refusal="InvalidState()")
    add("agent", "acceptJob(uint256)", 0, refusal="NotAuthorized()")
    add("employer", "acceptJob(uint256)", 0)
    add("employer", "acceptJob(uint256)", 0, refusal="InvalidState()")
    add("employer", "createJob(string,uint256,uint256,string)", refunded["spec"], refunded["payout_micro_units"],
        duration, refunded["details"])
    add("employer", "cancelJob(uint256)", 1)
    add("employer", "cancelJob(uint256)", 1, refusal="JobNotFound()")
    return operation


def geth_steps(work, report):
    """Check every exact input against its signed Geth receipt's retained calldata digest."""
    deploy = [index for index, row in enumerate(report["transactions"]) if row["label"] == "deploy AGIJobManager"]
    require(len(deploy) == 1, "comparator must contain one Manager creation")
    records = report["transactions"][deploy[0] + 1:]
    roles = {role: address(report["roles"][role]) for role in ROLES}
    expected = steps(work, roles, address(report["token"]), address(report["manager"]))
    require(len(records) == len(expected) == 28, "comparator workload census changed")
    for index, (step, row) in enumerate(zip(expected, records, strict=True)):
        require(step.label == row["label"] and address(row["from"]) == roles[step.actor]
                and address(row["to"]) == step.target and row["value"] == "0"
                and sha256(bytes.fromhex(step.data)).hexdigest() == row["inputSha256"]
                and row["status"] == int(step.refusal is None)
                and int(row["unix"]) == int(records[0]["unix"]) + index,
                f"frozen comparator step differs at {index + 1}: {step.label}")
    return records


class Reader:
    def __init__(self, chain, binding):
        self.chain = chain
        self.manager = address(binding["manager"])
        self.token = address(binding["token"])
        self.actors = binding["roles"]
        require(set(self.actors) == set(ROLES) and len(set(self.actors.values())) == len(ROLES),
                "each prescribed role needs a distinct authenticated native account")
        self.addresses = {role: evm.native_address(chain.state["accounts"][name]["compute_id"])
                          for role, name in self.actors.items()}
        require(self.manager != self.token and not {self.manager, self.token} & set(self.addresses.values()),
                "Manager and mock token must be distinct contract addresses")
        self.codes = {}
        for name, target in (("manager", self.manager), ("token", self.token)):
            code = chain.state["compute"]["evm"].get(target, {}).get("code")
            require(code and sha256(bytes.fromhex(code)).hexdigest() == binding["code_sha256"][name],
                    f"{name} bytecode differs from the independently approved runtime")
            self.codes[target] = evm.code_commitment(code)

    def read(self, signature, returns, args=(), *, target=None, refusal=None):
        target = self.manager if target is None else target
        result = prague_state_execution.query(self.chain, self.actors["governor"], target,
                                               self.codes[target], calldata(signature, args))
        if refusal:
            require(result["outcome"] == "reverted" and result["output"] == selector(refusal),
                    f"{signature} did not return {refusal}")
            return None
        require(result["outcome"] == "success", f"required read refused: {signature}")
        return decode(returns, bytes.fromhex(result["output"]))

    def one(self, signature, kind="uint256", args=(), *, target=None):
        return self.read(signature, [kind], args, target=target)[0]

    def liabilities(self):
        return {name: self.one(name + "()") for name in LIABILITIES}

    def balance(self, target):
        return self.one("balanceOf(address)", args=(target,), target=self.token)


def opening_checks(reader, frozen):
    chain = reader.chain
    require(chain.genesis.get("launch_profile") == ledger.PQ_ONLY_LAUNCH_PROFILE
            and "financial_authority" not in chain.genesis and len(chain.state["validators"]) == 4
            and chain.quorum == 3 and chain.requires_certified_time,
            "this qualifier requires the isolated valueless four-seat certified-time lane")
    descriptor = active(chain.state, "evm")
    require(prague_state_intent.active(chain.state) and descriptor["source"] == frozen["native"]["source"],
            "opening runtime is not the frozen native V5 implementation")
    require(address(reader.one("owner()", "address")) == reader.addresses["governor"]
            and address(reader.one("usdcToken()", "address")) == reader.token
            and address(reader.one("wallet30()", "address")) == reader.addresses["recipient30"]
            and address(reader.one("wallet10()", "address")) == reader.addresses["recipient10"],
            "opening owner, token, or settlement wallets differ")
    require(reader.one("paused()", "bool") and not reader.one("settlementPaused()", "bool")
            and reader.one("nextJobId()") == 0 and reader.one("nextTokenId()") == 0
            and reader.one("totalSupply()", target=reader.token) == 0
            and reader.one("decimals()", "uint8", target=reader.token) == frozen["workload"]["test_token_decimals"]
            and not any(reader.liabilities().values()), "opening must be initialized with empty valueless custody")
    work = frozen["workload"]
    require(reader.one("challengePeriodAfterApproval()") == work["post_approval_challenge_seconds"]
            and reader.one("completionReviewPeriod()") == work["completion_review_seconds"]
            and all(reader.one(name) == 3 for name in
                    ("requiredValidatorApprovals()", "requiredValidatorDisapprovals()", "voteQuorum()")),
            "original deadlines or validation defaults changed")


def unsigned_calls(reader, frozen, comparator):
    chain = reader.chain
    work = frozen["workload"]
    matched = geth_steps(work, comparator)
    local = steps(work, reader.addresses, reader.token, reader.manager)
    now = chain.state["certified_time"]["timestamp"]
    offsets = Counter()
    calls = []
    for index, (step, reference) in enumerate(zip(local, matched, strict=True), 1):
        actor = reader.actors[step.actor]
        payload = native_sdk.proposal(chain, actor, "evm_call", {"to": step.target,
            "code": reader.codes[step.target], "data": step.data, "gas": GAS_LIMIT, "value": 0})["payload"]
        body = chain.transaction("compute", actor, payload, valid_for=index)
        body["nonce"] += offsets[actor]
        offsets[actor] += 1
        calls.append({"index": index, "label": step.label, "role": step.actor,
                      "certified_unix": now + index, "body": body, "refusal": step.refusal,
                      "geth_transaction": reference["hash"], "geth_transaction_gas": int(reference["gasUsed"])})
    return calls


# Each shape lists indexed types first. Only events in the frozen workload are accepted.
EVENT_SHAPES = (
    ("Transfer", ("address", "address"), ("uint256",), "token"),
    ("Transfer", ("address", "address", "uint256"), (), "manager"),
    ("Approval", ("address", "address"), ("uint256",), "token"),
    ("Unpaused", (), ("address",), "manager"),
    ("JobCreated", ("uint256", "uint256", "uint256"), ("string", "string"), "manager"),
    ("JobApplied", ("uint256", "address"), (), "manager"),
    ("JobCompletionRequested", ("uint256", "address"), ("string",), "manager"),
    ("ValidatorCredentialUsed", ("uint256", "address", "bytes32"), ("address",), "manager"),
    ("JobValidated", ("uint256", "address"), (), "manager"),
    ("JobApprovalThresholdReached", ("uint256",), ("uint256",), "manager"),
    ("JobAccepted", ("uint256", "address"), (), "manager"),
    ("ReputationUpdated", (), ("address", "uint256"), "manager"),
    ("JobPayoutDistributed", ("uint256",), ("uint256",) * 4, "manager"),
    ("NFTIssued", ("uint256", "address"), ("string",), "manager"),
    ("JobCompleted", ("uint256", "address", "uint256"), (), "manager"),
    ("JobCancelled", ("uint256",), (), "manager"),
)
EVENTS = {(contract, keccak(text=name + "(" + ",".join(
    ("uint256", "string", "uint256", "uint256", "string") if name == "JobCreated"
    else indexed + fields) + ")").hex()): (name, indexed, fields)
    for name, indexed, fields, contract in EVENT_SHAPES}


def normalized_logs(logs, addresses, unix):
    """Preserve event order and validate chain-specific encodings before replacing roles."""
    points = {address(point): role for role, point in addresses.items()}
    points[ZERO] = "zero"
    result = []
    for log in logs:
        emitter = points[address(log["address"])]
        topic, *remaining = [value.removeprefix("0x") for value in log["topics"]]
        require((emitter, topic) in EVENTS, "unexpected log emitter or selector")
        name, indexed, fields = EVENTS[emitter, topic]
        require(len(remaining) == len(indexed), f"different indexed fields: {name}")
        indexed_values = [decode([kind], bytes.fromhex(word))[0]
                          for kind, word in zip(indexed, remaining, strict=True)]
        raw = bytes.fromhex(log["data"].removeprefix("0x"))
        field_values = list(decode(fields, raw))
        require(encode(fields, field_values) == raw, f"noncanonical ABI event: {name}")
        if name == "ValidatorCredentialUsed":
            who = indexed_values[1]
            expected = keccak(encode(["string", "address"], ["AGI.validator.address", who]))
            require(field_values[0] == who and indexed_values[2] == expected, "different reviewer credential")
            indexed_values[2] = "address-credential"
        if name == "JobApprovalThresholdReached":
            require(field_values[0] == unix, "approval event is not anchored to the certified timestamp")
            field_values[0] = "certified-unix"
        result.append({"contract": emitter, "event": name,
            "indexed": [points[address(value)] if kind == "address" else value
                        for kind, value in zip(indexed, indexed_values, strict=True)],
            "data": [points[address(value)] if kind == "address" else value
                     for kind, value in zip(fields, field_values, strict=True)]})
    return result


def job_deadlines(reader):
    return list(reader.read("getJobDeadlines(uint256)", ["uint256"] * 5, (0,)))


def pending_checks(reader, reference, native_base, geth_base):
    observed = reader.liabilities()
    expected = {"lockedEscrow": int(reference["escrow"]), "lockedAgentBonds": int(reference["agentBonds"]),
                "lockedValidatorBonds": int(reference["validatorBonds"]), "lockedDisputeBonds": 0, "lockedClaims": 0}
    require(observed == expected, "pending liabilities differ from Geth")
    deadlines = job_deadlines(reader)
    require(deadlines == shifted(reference["deadlines"], native_base, geth_base), "pending deadlines differ from Geth")
    votes = reader.read("getJobValidation(uint256)", ["bool", *("uint256",) * 4], (0,))
    require(votes[0] and votes[1:3] == (3, 0), "three authentic approvals must precede settlement")
    return {"liabilities": observed, "deadlines": deadlines}


def shifted(values, native_base, geth_base):
    return [int(value) + native_base - geth_base if int(value) else 0 for value in values]


def terminal_checks(reader, frozen, reference, native_base, geth_base):
    work = frozen["workload"]
    core = list(reader.read("getJobCore(uint256)", ["address", "address", *("uint256",) * 3,
                                                   *("bool",) * 3, "uint8"], (0,)))
    expected_core = reference["acceptedJob"]
    require([address(value) for value in core[:2]] == [reader.addresses[role] for role in ("employer", "agent")]
            and core[2:] == [int(expected_core[2]), int(expected_core[3]),
                            shifted(expected_core[4:5], native_base, geth_base)[0], *expected_core[5:8],
                            int(expected_core[8])], "accepted Job fields differ from Geth")
    require(address(reader.one("ownerOf(uint256)", "address", (0,))) == reader.addresses["employer"]
            and reader.one("tokenURI(uint256)", "string", (0,)) == reference["tokenURI0"]
            and reader.one("nextTokenId()") == 1 and reader.one("nextJobId()") == 2,
            "expected one completion NFT and two Job identities")
    reader.read("getJobCore(uint256)", [], (1,), refusal="JobNotFound()")
    require(address(reader.one("owner()", "address")) == reader.addresses["governor"]
            and address(reader.one("usdcToken()", "address")) == reader.token,
            "governor or token commitment changed during the workload")
    validation = list(reader.read("getJobValidation(uint256)", ["bool", *("uint256",) * 4], (0,)))
    require(validation == [reference["validation"][0], int(reference["validation"][1]),
            int(reference["validation"][2]), *shifted(reference["validation"][3:], native_base, geth_base)],
            "terminal validation differs from Geth")
    bonds = list(reader.read("getJobBonds(uint256)", ["uint256", "uint256", "bool", "uint256"], (0,)))
    require(bonds == [int(reference["acceptedJobBonds"][0]), int(reference["acceptedJobBonds"][1]),
                      reference["acceptedJobBonds"][2], int(reference["acceptedJobBonds"][3])],
            "bond restoration differs from Geth")
    liabilities = reader.liabilities()
    require(not any(liabilities.values()), "terminal application liabilities are nonzero")
    balances = {role: reader.balance(actor) for role, actor in (reader.addresses | {"manager": reader.manager}).items()}
    require(balances == {name: int(value) for name, value in reference["balances"].items()},
            "role-normalized terminal balances differ from Geth")
    for role, delta in work["accepted_job"]["terminal_delta_micro_units"].items():
        require(balances[role] - work["initial_micro_units"].get(role, 0) == delta,
                f"unexpected productive payout to {role}")
    supply = reader.one("totalSupply()", target=reader.token)
    require(supply == int(reference["totalSupply"]) == sum(balances.values())
            == sum(work["initial_micro_units"].values()), "test token supply did not reconcile")
    deadlines = job_deadlines(reader)
    require(deadlines == shifted(reference["deadlines"]["accepted"], native_base, geth_base)
            and deadlines[0] - core[4] == work["assignment_timeout_seconds"], "terminal deadlines differ from Geth")
    return {"accepted_job": core, "validation": validation, "accepted_job_bonds": bonds,
            "refunded_job": {"id": 1, "state": "deleted"}, "completion_nft_owner": "employer",
            "balances_micro_units": balances, "liabilities_micro_units": liabilities, "supply_micro_units": supply,
            "deadlines": deadlines, "native_supply": sdk.native_supply(reader.chain)}


def verify_call(before, after, block, call, native_points, geth_points, geth):
    """Compare one already certified call and account for the actual native fee."""
    body = block["body"]
    require(body["timestamp"] == call["certified_unix"] and body["slot"] == before.state["certified_time"]["slot"] + 1
            and len(body["transactions"]) == 1,
            "call does not occupy its frozen certified time and sole block position")
    packet, = body["transactions"]
    expected = call["body"]
    require(packet["body"] == expected and set(packet["signatures"]) == set(ledger.PQ_ONLY_ALGORITHMS)
            and not packet["approvals"] and not packet["proof"], "certified authorization differs from the frozen call")
    txid = transaction_id(packet)
    receipt = after.state["compute"]["receipts"][txid]
    result = receipt["evm"]
    wanted = call["refusal"]
    require(receipt["evm_profile"] == prague_state_intent.PROFILE
            and receipt["status"] == ("reverted" if wanted else "committed")
            and result["outcome"] == ("reverted" if wanted else "success")
            and result["address"] == expected["payload"]["input"]["to"], "native V5 outcome differs from the frozen case")
    if wanted:
        require(result["output"] == selector(wanted) and not result["logs"]
                and before.state["compute"]["evm"] == after.state["compute"]["evm"],
                "refused message produced different error data or left application effects")
    else:
        output = encode(["bool"], [True]).hex() if call["label"].endswith(" approve") else ""
        require(result["output"] == output, "successful message produced unexpected return data")
    events = normalized_logs(result["logs"], native_points, body["timestamp"])
    require(events == normalized_logs(geth["logs"], geth_points, int(geth["unix"])),
            "certified native logs differ from frozen role-normalized Geth logs")

    config = before.compute_config()
    reserved = expected["payload"]["fee"]
    fee = receipt["fee"]
    meter = receipt["evm_meter"]
    require(meter == {"reserved_fee": reserved, "gas_limit": GAS_LIMIT, "charged_gas": result["gas_used"],
                     "settlement": "execution"} and 0 <= result["gas_used"] <= GAS_LIMIT
            and reserved == config["base_fee"] + GAS_LIMIT * config["fuel_price"]
            and fee == config["base_fee"] + result["gas_used"] * config["fuel_price"],
            "native V5 gas reservation or fee does not reconcile")
    actor = expected["actor"]
    distribution = before.split_fee(before.state, fee)
    distribution[actor] = distribution.get(actor, 0) - fee
    old, new = before.state["accounts"], after.state["accounts"]
    require(old.keys() == new.keys() and all(new[name]["balance"] == old[name]["balance"] + distribution.get(name, 0)
            and new[name]["nonce"] == old[name]["nonce"] + int(name == actor) for name in old)
            and sdk.native_supply(before)["total"] == sdk.native_supply(after)["total"],
            "native fee redistribution, nonce, or supply mismatch")
    return {"height": after.height, "block_id": after.tip, "slot": body["slot"], "label": call["label"],
            "role": call["role"], "transaction": txid, "authorization": sorted(packet["signatures"]),
            "nonce_before": old[actor]["nonce"], "nonce_after": new[actor]["nonce"],
            "certified_unix": body["timestamp"], "native_message_gas": result["gas_used"],
            "geth_transaction_gas": call["geth_transaction_gas"], "fee_test_atomic": fee,
            "released_reservation_test_atomic": reserved - fee, "output": result["output"],
            "native_fee_credits_and_debits_test_atomic": distribution, "outcome": result["outcome"],
            "normalized_logs": events}


def process_resources():
    parent = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"python_cpu_ns": time.process_time_ns(),
            "child_cpu_ns": int((children.ru_utime + children.ru_stime) * 1_000_000_000),
            "python_peak_rss_kib": parent.ru_maxrss, "child_peak_rss_kib": children.ru_maxrss}


def elapsed_resources(tick, start):
    measured = process_resources()
    return {**measured, "elapsed_ns": time.perf_counter_ns() - tick,
            "python_cpu_ns": measured["python_cpu_ns"] - start["python_cpu_ns"],
            "child_cpu_ns": measured["child_cpu_ns"] - start["child_cpu_ns"]}


def prepare(history, opening, binding, frozen, geth):
    history.advance(opening["height"], opening["block_id"])
    require(state_head(history.ledger) == opening, "independent opening checkpoint differs from replay")
    reader = Reader(history.ledger, binding)
    opening_checks(reader, frozen)
    calls = unsigned_calls(reader, frozen, geth)
    # Check conservative capacity prospectively. Preparing this document does not
    # authorize execution, load a key, sign or contact any network.
    maximum = Counter()
    for call in calls:
        maximum[call["body"]["actor"]] += call["body"]["payload"]["fee"]
    require(all(history.ledger.state["accounts"][actor]["balance"] >= fee for actor, fee in maximum.items()),
            "opening native balance does not cover the frozen worst-case fee reservations")
    return {"schema": "sovereign.agijobmanager-native-v5-unsigned-workload/v1", "source": frozen["native"]["source"],
            "scope": "read-only pinned plan; disposable native TEST fixture; separate adapted lane",
            "freeze_sha256": FREEZE_SHA, "geth_reference_sha256": GETH_SHA,
            "opening": opening, "binding": binding, "maximum_reserved_test_atomic": dict(maximum), "calls": calls}


def verify(history, plan, terminal, frozen, geth):
    opening, binding, calls = plan["opening"], plan["binding"], plan["calls"]
    require(terminal["chain_id"] == opening["chain_id"] and terminal["height"] == opening["height"] + len(calls),
            "terminal checkpoint must cover exactly the authorized workload")
    reader = Reader(history.ledger, binding)
    records = geth_steps(frozen["workload"], geth)
    native_points = reader.addresses | {"manager": reader.manager, "token": reader.token}
    geth_points = geth["roles"] | {"manager": geth["manager"], "token": geth["token"]}
    native_base, geth_base = calls[0]["certified_unix"], int(records[0]["unix"])
    results, pending, before_refund = [], None, None
    for call, comparison in zip(calls, records, strict=True):
        before = history.ledger
        height = before.height + 1
        block = history.read_seal(height)["native_block"]
        after, _ = history.advance(height, ledger.block_id(block["body"]))
        try:
            results.append(verify_call(before, after, block, call, native_points, geth_points, comparison))
            if call["index"] == 21:
                pending = pending_checks(Reader(after, binding), geth["pending"], native_base, geth_base)
            if call["index"] == 22:
                require(pending is not None and block["body"]["timestamp"] < pending["deadlines"][2],
                        "autonomous finalization control was not actually premature")
            if call["index"] in (26, 27):
                now = Reader(after, binding)
                snapshot = (now.balance(now.addresses["employer"]), now.balance(now.manager), now.one("lockedEscrow()"))
                if call["index"] == 26:
                    before_refund = snapshot
                    require(snapshot[1:] == (1, 1), "one micro-unit was not actually escrowed before cancellation")
                else:
                    require(snapshot == (before_refund[0] + 1, 0, 0), "cancellation did not refund exactly one micro-unit")
        except (KeyError, ValueError) as error:
            raise ValueError(f"native workload h{height}: {call['label']}: {error}") from error
    require(state_head(history.ledger) == terminal, "keyless terminal checkpoint differs from separately retained native pin")
    readback = terminal_checks(Reader(history.ledger, binding), frozen, geth["terminal"], native_base, geth_base)
    return {"status": "PASS_NATIVE_V5_MATCHED_LIFECYCLE_KEYLESS", "scope":
            "Adapted application, disposable valueless history under common administration. Employer acceptance only.",
            "plan_sha256": sha256(canonical(plan) + b"\n").hexdigest(), "opening": opening,
            "terminal_checkpoint": terminal, "pending": pending, "terminal": readback, "calls": results,
            "native_fee_test_atomic": sum(item["fee_test_atomic"] for item in results),
            "native_gas_semantics": "Native message gas and Geth transaction gas are separately metered."}


def execute(history, plan, directory, custody, journal, terminal, approved_sha, frozen, geth):
    """Operate the one pre-authorized offline disposable fixture."""
    plan_sha = sha256(canonical(plan) + b"\n").hexdigest()
    require(plan_sha == approved_sha, "prepared workload differs from the approved packet digest")
    scope = wallet.read_json(directory / "scope.json")
    chain = history.ledger
    require(scope.get("environment") == "isolated-valueless" and scope["native_chain_id"] == chain.chain_id
            and scope["genesis_state_root"] == history.ledger.__class__(chain.genesis, chain.crypto).state_commitment()
            and chain.genesis["name"] == "SOVEREIGN Native V5 isolated constructor reference lab",
            "only the authorized disposable constructor fixture is supported")
    require(custody.is_absolute() and custody.resolve() == custody and custody.is_relative_to(Path("/tmp"))
            and custody.is_dir() and custody.stat().st_uid == os.getuid() and not custody.stat().st_mode & 0o077,
            "the test keys must be in their private authorized /tmp custody directory")
    lock_path = custody.parent / "operator.lock"
    descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "r+b") as lock:
        flock(lock, LOCK_EX | LOCK_NB)
        require(not journal.exists() and not terminal.exists()
                and not (directory / "seals" / f"{chain.height + 1:08d}.json").exists(),
                "existing or uncertain execution requires separate certification reconciliation")
        roles = sorted(chain.state["validators"])
        actors = set(plan["binding"]["roles"].values())
        keys = {name: wallet.load_wallet(custody / f"{name}.wallet.json", chain.crypto)
                for name in sorted(actors | set(roles))}
        require(all(set(pair) == set(ledger.PQ_ONLY_ALGORITHMS) for pair in keys.values()),
                "the lab operator needs the two required PQ families for every role")
        journal.mkdir(mode=0o700)
        wallet.write_json(journal / "opening.json", {"checkpoint": plan["opening"], "plan_sha256": plan_sha})
        fixture = SealingFixture(chain, roles, keys)
        records = geth_steps(frozen["workload"], geth)
        reader = Reader(chain, plan["binding"])
        native_points = reader.addresses | {"manager": reader.manager, "token": reader.token}
        geth_points = geth["roles"] | {"manager": geth["manager"], "token": geth["token"]}
        calls, elapsed_at, resources_at = [], time.perf_counter_ns(), process_resources()
        for call, comparison in zip(plan["calls"], records, strict=True):
            parent = fixture.ledger
            body = call["body"]
            require(parent.transaction("compute", body["actor"], body["payload"], valid_for=1) == body,
                    f"frozen envelope differs from current parent at operation {call['index']}")
            height = parent.height + 1
            intended = {"index": call["index"], "height": height, "parent": parent.tip,
                        "body_sha256": sha256(canonical(body)).hexdigest(), "certified_unix": call["certified_unix"]}
            wallet.write_json(journal / f"{height:08d}-intent.json", intended)
            tick, start = time.perf_counter_ns(), process_resources()
            auth = wallet.sign_message(chain.crypto, keys[body["actor"]], ledger.tx_message(body))
            packet = ledger.envelope(body, auth)
            wallet.write_json(journal / f"{height:08d}-signed.json", {"transaction": transaction_id(packet)})
            fixture.include(packet, timestamp=call["certified_unix"])
            seal_path = directory / "seals" / f"{height:08d}.json"
            seal = fixture.seals.pop()
            wallet.write_json(seal_path, seal)
            receipt = fixture.ledger.state["compute"]["receipts"][transaction_id(packet)]
            record = {**intended, "label": call["label"], "checkpoint": state_head(fixture.ledger),
                      "transaction": transaction_id(packet), "native_receipt": receipt,
                      **elapsed_resources(tick, start), "public_seal_bytes": seal_path.stat().st_size}
            wallet.write_json(journal / f"{height:08d}-certified.json", record)
            calls.append(record)
            try:
                verify_call(parent, fixture.ledger, seal["native_block"], call, native_points, geth_points, comparison)
            except (KeyError, ValueError) as error:
                raise ValueError(f"native receipt differs at h{height}: {call['label']}; certified result retained: {error}") from error
        result = state_head(fixture.ledger)
        wallet.write_json(terminal, result)
        return {"status": "EXECUTED_OFFLINE_VALUELESS_UNDER_COMMON_ADMINISTRATION",
                "plan_sha256": plan_sha, "opening": plan["opening"], "terminal_checkpoint": result, "calls": calls,
                **elapsed_resources(elapsed_at, resources_at),
                "public_seal_bytes": sum(call["public_seal_bytes"] for call in calls),
                "scope": "Role-simulated administration, native cryptography and certificates. No independent custody."}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "execute", "verify"))
    for name in ("history", "opening", "binding", "output", "terminal"):
        parser.add_argument("--" + name, type=Path, required=name != "terminal")
    for name in ("opening", "binding", "terminal"):
        parser.add_argument("--" + name + "-sha256", required=name != "terminal")
    parser.add_argument("--custody", type=Path)
    parser.add_argument("--journal", type=Path)
    parser.add_argument("--approved-plan-sha256")
    args = parser.parse_args()
    if args.mode == "verify" and (args.terminal is None or args.terminal_sha256 is None):
        parser.error("verify requires a separately retained --terminal and --terminal-sha256")
    if args.mode == "execute" and None in (args.terminal, args.custody, args.journal, args.approved_plan_sha256):
        parser.error("execute requires --terminal, --custody, --journal and --approved-plan-sha256")
    opening = checked_json(args.opening, args.opening_sha256)
    binding = checked_json(args.binding, args.binding_sha256)
    frozen, geth = references()
    genesis = wallet.read_json(args.history / "genesis.json")
    tick, start = time.perf_counter_ns(), process_resources()
    with closing(NativeHistory(genesis, opening["chain_id"], seal_reader(args.history / "seals"),
                               retain_blocks=False)) as history:
        plan = prepare(history, opening, binding, frozen, geth)
        if args.mode == "prepare":
            output = plan
        elif args.mode == "execute":
            output = execute(history, plan, args.history, args.custody, args.journal, args.terminal,
                             args.approved_plan_sha256, frozen, geth)
        else:
            output = verify(history, plan, checked_json(args.terminal, args.terminal_sha256), frozen, geth)
            output["cold_keyless_replay"] = elapsed_resources(tick, start)
    wallet.write_json(args.output, output)
    print(json.dumps({"mode": args.mode, "calls": len(plan["calls"]),
                      "output_sha256": sha256(args.output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
