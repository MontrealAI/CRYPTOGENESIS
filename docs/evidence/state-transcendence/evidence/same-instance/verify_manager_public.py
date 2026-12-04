"""Public keyless verification of the same-Manager R13 application and fee history."""
from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from eth_hash.auto import keccak

from cryptogenesis import wallet
from cryptogenesis.ledger import block_id
from cryptogenesis.submission import transaction_id
from qualification.native_history import NativeHistory, seal_reader
from qualification.public_commerce import pins
from sovereign_compute import evm, prague_state_execution, prague_temporal_execution

H57 = "1ff1f5422f2a531735c0314f7339fb5a1de7a41462f33b4c383d5d76219bd7c9"
H92 = "c16671e8756c8c0e348b3614f21943aed0e159a10a398a3179e9136f2b23962c"
MANAGER = "ff5bb544a4b8ae23d82f80611d948cfbff64b2b7"
TOKEN = "84c549ca6b822c7f877a02b37d2763f7e1cfcb8f"
BUYER, WORKER = "sponsor-1", "worker-0"
LIABILITIES = ("lockedEscrow", "lockedAgentBonds", "lockedValidatorBonds", "lockedDisputeBonds")
OLD, NEW = prague_temporal_execution.PROFILE, prague_state_execution.PROFILE


def ensure(condition, problem):
    if not condition:
        raise ValueError(problem)


def pin_file(path, expected):
    ensure(sha256(path.read_bytes()).hexdigest() == expected, f"checkpoint checksum differs: {path.name}")
    return wallet.read_json(path)


def selector(signature):
    return keccak(signature.encode("ascii")).hex()[:8]


def native_address(chain, role):
    return evm.native_address(chain.state["accounts"][role]["compute_id"])


def eels_read(chain, target, method, *values):
    calldata = selector(method)
    for value in values:
        calldata += f"{value:064x}" if type(value) is int else value.rjust(64, "0")
    stored = chain.state["compute"]["evm"][target]["code"]
    active = chain.compute_config()["evm"]
    execute = {OLD: prague_temporal_execution.query, NEW: prague_state_execution.query}[active]
    result = execute(chain, BUYER, target, evm.code_commitment(stored), calldata, gas=250_000)
    ensure(result["outcome"] == "success" and len(result["output"]) % 64 == 0, f"{method} did not return Word ABI")
    return [result["output"][start:start+64] for start in range(0, len(result["output"]), 64)]


def numbers(chain, target, method, *values):
    return [int(word, 16) for word in eels_read(chain, target, method, *values)]


def scalar(chain, target, method, *values):
    value, = numbers(chain, target, method, *values)
    return value


def runtime(chain):
    record = chain.state["compute"]["evm"][MANAGER]
    return evm.code_commitment(record["code"]), len(record["storage"])


def token_account(chain):
    holders = {role: native_address(chain, role) for role in (BUYER, WORKER, *(f"reviewer-{i}" for i in range(4)))}
    holders.update({name: eels_read(chain, MANAGER, name + "()")[0][-40:] for name in ("wallet30", "wallet10")})
    balances = {name: scalar(chain, TOKEN, "balanceOf(address)", address) for name, address in holders.items()}
    return {"supply": scalar(chain, TOKEN, "totalSupply()"), "manager": scalar(chain, TOKEN, "balanceOf(address)", MANAGER),
            "balances": balances, "obligations": {name: scalar(chain, MANAGER, name + "()") for name in LIABILITIES}}


def job_core(chain, identifier):
    row = eels_read(chain, MANAGER, "getJobCore(uint256)", identifier)
    ensure(len(row) == 9, "unexpected core Job shape")
    return {"employer": row[0][-40:], "agent": row[1][-40:], "payout": int(row[2], 16),
            "duration": int(row[3], 16), "assigned_at": int(row[4], 16),
            "completed": int(row[5], 16), "disputed": int(row[6], 16), "expired": int(row[7], 16)}


def compare_storage(before, after):
    old, new = (chain.state["compute"]["evm"] for chain in (before, after))
    ensure(old.keys() == new.keys(), "activation changed account coordinates")
    count = 0
    for address, record in old.items():
        other = new[address]
        ensure(tuple(record[field] for field in ("code", "balance", "nonce")) ==
               tuple(other[field] for field in ("code", "balance", "nonce")), "activation changed an original account")
        prior, result = record["storage"], other["storage"]
        ensure(len(prior) == len(result), "activation changed storage count")
        for slot, value in prior.items():
            ensure(result.get(slot) == value, "activation changed an existing key/value")
            count += 1
    return count


def inspect_fee(before, after, packet, receipt):
    signed = packet["body"]
    actor = signed["actor"]
    payload = signed["payload"]
    reserved = payload["fee"]
    gas_limit = payload["input"]["gas"]
    config = before.compute_config()
    price = config["fuel_price"]
    ensure(reserved == config["base_fee"] + gas_limit * price, "signed gas budget and reservation differ")
    actual = receipt["fee"]
    meter = receipt.get("evm_meter")
    typed = receipt.get("evm")
    if meter is None:
        ensure(actual == reserved, "legacy reservation was partly released")
    else:
        charged = meter["charged_gas"]
        ensure(meter["reserved_fee"] == reserved and meter["gas_limit"] == gas_limit and 0 <= charged <= gas_limit and
               actual + (gas_limit - charged) * price == reserved, "receipt fee settlement arithmetic differs")
        if meter["settlement"] == "execution":
            ensure(typed and typed["gas_used"] == charged, "meter and exact typed gas disagree")
        elif meter["settlement"] == "storage-reservation":
            ensure(typed is None and receipt["status"] == "reverted", "storage refusal must remain effect-free")
        else:
            ensure(meter["settlement"] == "operation-limit" and charged == gas_limit and typed is None
                   and receipt["status"] == "reverted", "bounded operation refusal did not retain full reservation")
    old, new = (chain.state["accounts"] for chain in (before, after))
    collector = before.genesis["native_fees"]["collector"]
    ensure(old[actor]["nonce"] == signed["nonce"] and new[actor]["nonce"] == signed["nonce"] + 1,
           "one sender nonce was not consumed")
    delta = {role: new[role]["balance"] - entry["balance"] for role, entry in old.items()
             if new[role]["balance"] != entry["balance"]}
    ensure(delta == {actor: -actual, collector: actual}, "per-block native value failed fee conservation")
    return {"reserved_test": reserved, "fee_test": actual, "released_test": reserved - actual, "meter": meter}


def main():
    parser = ArgumentParser(description=__doc__)
    for field in ("archive", "h57-pin", "h92-pin", "terminal-pin", "output"):
        parser.add_argument("--" + field, type=Path, required=True)
    parser.add_argument("--terminal-sha256", required=True)
    args = parser.parse_args()
    retained57 = pin_file(args.h57_pin, H57)
    retained92 = pin_file(args.h92_pin, H92)
    trusted = pin_file(args.terminal_pin, args.terminal_sha256)
    ensure(trusted["height"] >= 107 and retained57["height"] == 57 and retained92["height"] == 92,
           "wrong component checkpoints")
    read = seal_reader(args.archive / "seals")
    genesis = wallet.read_json(args.archive / "genesis.json")
    fees, released, phases = Counter(), Counter(), []
    payouts, expiry_status, dispute_status = [], [], []
    with closing(NativeHistory(genesis, retained92["chain_id"], read, retain_blocks=False)) as history:
        at_h57, _ = history.advance(57, retained57["tip"])
        ensure(pins(at_h57) == retained57, "retained h57 checkpoint differs")
        historical_packet, = read(57)["native_block"]["body"]["transactions"]
        historical_receipt = at_h57.state["compute"]["receipts"][transaction_id(historical_packet)]
        historical_payload = historical_packet["body"]["payload"]
        ensure(historical_packet["body"]["actor"] == WORKER and historical_payload["input"]["to"] == MANAGER
               and historical_receipt["status"] == "reverted" and "evm" not in historical_receipt
               and historical_receipt["fee"] == 2_000_003, "retained original h57 receipt differs")
        initial, _ = history.advance(92, retained92["tip"])
        ensure(pins(initial) == retained92 and history.tip_at(57) == retained57["tip"], "retained chain ancestry differs")
        asset_before = token_account(initial)
        source_code, source_slots = runtime(initial)
        expected_addresses = set(initial.state["compute"]["evm"])
        ensure(source_slots == 87 and asset_before["manager"] == 0 and not any(asset_before["obligations"].values()),
               "original Manager was not at its certified recovered baseline")
        matched_input = None
        funded = None
        same_job_id = None
        for height in range(93, trusted["height"] + 1):
            body = read(height)["native_block"]["body"]
            (packet,) = body["transactions"]
            predecessor = history.ledger
            current, _ = history.advance(height, block_id(body))
            signed = packet["body"]
            action = signed["payload"]["action"] if signed["kind"] == "compute" else signed["kind"]
            ensure(set(current.state["compute"]["evm"]) == expected_addresses and runtime(current)[0] == source_code,
                   f"application coordinate or bytecode changed h{height}")
            if height == 96:
                ensure(action == "admit_capability" and current.compute_config()["evm"] == NEW,
                       "h96 did not govern the exact authenticated storage successor")
                ensure(job_core(current, same_job_id) == funded and scalar(current, MANAGER, "lockedEscrow()") == 10_000_000,
                       "governed activation changed the same funded Job")
                phases.append({"height": height, "migrated_words_verified": compare_storage(predecessor, current),
                               "slots": runtime(current)[1], "tip": current.tip})
                continue
            ensure(action == "evm_call", f"unexpected forward action {action} at h{height}")
            intent = signed["payload"]["input"]
            calldata = intent["data"]
            receipt = current.state["compute"]["receipts"][transaction_id(packet)]
            fee = inspect_fee(predecessor, current, packet, receipt)
            fees[signed["actor"]] += fee["fee_test"]
            released[signed["actor"]] += fee["released_test"]
            phases.append({"height": height, "tip": current.tip, "timestamp": body["timestamp"], "status": receipt["status"],
                           "runtime": intent["runtime"], "call": calldata[:8], "same_manager_slots": runtime(current)[1], **fee})
            if height == 95:
                ensure(signed["actor"] == WORKER and intent["runtime"] == OLD and intent["to"] == MANAGER and
                       calldata.startswith(selector("applyForJob(uint256,string,bytes32[])")) and
                       receipt["status"] == "reverted" and "evm" not in receipt and
                       predecessor.state["compute"]["evm"] == current.state["compute"]["evm"], "h95 resource-state control differs")
                same_job_id = int(calldata[8:72], 16)
                funded = job_core(current, same_job_id)
                matched_input = {key: value for key, value in intent.items() if key != "runtime"}
                ensure(runtime(current)[1] == 95 and funded["agent"] == "0" * 40 and funded["payout"] == 10_000_000 and
                       scalar(current, MANAGER, "lockedEscrow()") == 10_000_000, "h95 same funded Job was changed")
            if height == 97:
                ensure(signed["actor"] == WORKER and intent["runtime"] == NEW and
                       {key: value for key, value in intent.items() if key != "runtime"} == matched_input and
                       receipt["status"] == "committed" and runtime(current)[1] == 101 and
                       job_core(current, same_job_id)["agent"] == native_address(current, WORKER),
                       "h97 did not assign the exact same funded Job across the profile transition")
            for event in receipt.get("evm", {}).get("logs", []):
                topic = keccak(b"JobPayoutDistributed(uint256,uint256,uint256,uint256,uint256)").hex()
                if not event["topics"] or event["topics"][0] != topic:
                    continue
                amounts = [int(event["data"][i:i+64], 16) for i in range(0, len(event["data"]), 64)]
                ensure(event["address"] == MANAGER and amounts == [0, 3_000_000, 1_000_000, 6_000_000],
                       "same Manager's accounted buyer-acceptance distribution differs")
                payouts.append({"height": height, "job": int(event["topics"][1], 16), "amounts": amounts})
            if calldata.startswith(selector("expireJob(uint256)")):
                job_id = int(calldata[8:72], 16)
                job = job_core(predecessor, job_id)
                offset = body["timestamp"] - job["assigned_at"] - job["duration"]
                ensure(job["duration"] == 3600, "original assignment duration changed")
                expiry_status.append([offset, receipt["status"]])
            if calldata.startswith(selector("resolveStaleDispute(uint256,bool)")):
                job_id = int(calldata[8:72], 16)
                deadline = numbers(predecessor, MANAGER, "getJobDeadlines(uint256)", job_id)[3]
                ensure(scalar(predecessor, MANAGER, "disputeReviewPeriod()") == 1_209_600, "original dispute period changed")
                dispute_status.append([body["timestamp"] - deadline, receipt["status"]])
        terminal = history.ledger
        ensure(pins(terminal) == trusted, "independent terminal state root or authenticated tip differs")
        assets_after = token_account(terminal)
        ensure(assets_after["supply"] == asset_before["supply"] == 242_000_000 and assets_after["manager"] == 0 and
               not any(assets_after["obligations"].values()) and len(payouts) >= 3, "token supply, obligations or repeat delivery differ")
        boundary = [[-1, "reverted"], [0, "reverted"], [1, "committed"]]
        ensure(not expiry_status or expiry_status == boundary,
               "actual assigned-expiry boundary differs")
        ensure(not dispute_status or dispute_status == boundary,
               "actual stale-dispute boundary differs")
        ensure(sum(assets_after["balances"].values()) == assets_after["supply"], "complete mock-token reconciliation differs")
    wallet.write_json(args.output, {"status": "PASS_INDEPENDENT_PUBLIC_SAME_MANAGER", "trusted": trusted,
         "funded_job": same_job_id, "prior_bound": 96, "first_after_governed_assignment": 101,
         "native_fee_actor_test": dict(fees), "native_fee_total_test": sum(fees.values()),
         "unused_reservation_released_test": sum(released.values()), "ordinary_payouts": payouts,
         "resource_bound_original_h57_receipt": historical_receipt, "resource_bound_repeat_h95": True,
         "expiry_predicates": expiry_status, "stale_dispute_predicates": dispute_status,
         "token_opening": asset_before, "token_terminal": assets_after, "exact_forward": phases})


if __name__ == "__main__":
    main()
