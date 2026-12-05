"""Independently authenticate the original Manager's bounded h57 refusal."""
from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path

from eth_hash.auto import keccak

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from qualification.native_history import NativeHistory, seal_reader
from qualification.public_commerce import pins
from sovereign_compute import evm, prague_temporal_execution

H57_PIN_SHA256 = "1ff1f5422f2a531735c0314f7339fb5a1de7a41462f33b4c383d5d76219bd7c9"
H92_PIN_SHA256 = "c16671e8756c8c0e348b3614f21943aed0e159a10a398a3179e9136f2b23962c"
OLD_MANAGER = "ff5bb544a4b8ae23d82f80611d948cfbff64b2b7"
FIXTURE_TOKEN = "84c549ca6b822c7f877a02b37d2763f7e1cfcb8f"
BUYER, WORKER = "sponsor-1", "worker-0"
OBLIGATIONS = ("lockedEscrow", "lockedAgentBonds", "lockedValidatorBonds", "lockedDisputeBonds")


def ensure(ok, why):
    if not ok:
        raise ValueError(why)


def digest_file(path):
    return sha256(path.read_bytes()).hexdigest()


def check_pin(path, digest, height):
    ensure(digest_file(path) == digest, f"h{height} pin differs from independently retained bytes")
    pin = wallet.read_json(path)
    ensure(pin["height"] == height, "checkpoint height does not match its scope")
    return pin


def address(ledger, actor):
    return evm.native_address(ledger.state["accounts"][actor]["compute_id"])


def data(selector, *inputs):
    encoded = ""
    for item in inputs:
        if type(item) is int:
            encoded += f"{item:064x}"
        else:
            bytes.fromhex(item)
            ensure(len(item) == 40, "expected an address word")
            encoded += item.rjust(64, "0")
    return keccak(selector.encode("ascii")).hex()[:8] + encoded


def query(ledger, target, method, *inputs, succeeds=True, adapter=prague_temporal_execution.query):
    code = evm.code_commitment(ledger.state["compute"]["evm"][target]["code"])
    result = adapter(ledger, BUYER, target, code, data(method, *inputs), gas=250_000)
    ensure((result["outcome"] == "success") == succeeds, f"query {method} returned {result['outcome']}")
    return result["output"]


def quantity(ledger, target, method, *inputs, adapter=prague_temporal_execution.query):
    raw = query(ledger, target, method, *inputs, adapter=adapter)
    ensure(len(raw) == 64, f"unexpected uint256 width for {method}")
    return int(raw, 16)


def typed_job(ledger, job, adapter=prague_temporal_execution.query):
    raw = query(ledger, OLD_MANAGER, "getJobCore(uint256)", job, adapter=adapter)
    words = [raw[i:i+64] for i in range(0, len(raw), 64)]
    ensure(len(words) == 9 and all(int(x, 16) in (0, 1) for x in words[5:8]), "unexpected original Manager Job ABI")
    return {"employer": words[0][-40:], "assigned_agent": words[1][-40:], "payout": int(words[2], 16),
            "duration": int(words[3], 16), "assigned_at": int(words[4], 16), "completed": bool(int(words[5], 16)),
            "disputed": bool(int(words[6], 16)), "expired": bool(int(words[7], 16)),
            "agent_pct": int(words[8], 16), "raw_core": raw}


def snapshot(ledger, open_job):
    world = ledger.state["compute"]["evm"]
    manager = world[OLD_MANAGER]
    code = manager["code"]
    return {"head": pins(ledger), "manager": OLD_MANAGER, "token": FIXTURE_TOKEN,
            "runtime_keccak256": keccak(bytes.fromhex(code)).hex(), "runtime_commitment": evm.code_commitment(code),
            "manager_slots": len(manager["storage"]), "world_sha256": sha256(canonical(world)).hexdigest(),
            "token_decimals": quantity(ledger, FIXTURE_TOKEN, "decimals()"),
            "manager_token_balance": quantity(ledger, FIXTURE_TOKEN, "balanceOf(address)", OLD_MANAGER),
            "buyer_token_balance": quantity(ledger, FIXTURE_TOKEN, "balanceOf(address)", address(ledger, BUYER)),
            "buyer_token_allowance": quantity(ledger, FIXTURE_TOKEN, "allowance(address,address)",
                                              address(ledger, BUYER), OLD_MANAGER),
            "worker_token_allowance": quantity(ledger, FIXTURE_TOKEN, "allowance(address,address)",
                                               address(ledger, WORKER), OLD_MANAGER),
            "obligations": {name: quantity(ledger, OLD_MANAGER, name + "()") for name in OBLIGATIONS},
            "job": typed_job(ledger, open_job) if open_job is not None else None}


def certify_readback(history, read, h57, geth):
    first_body = read(56)["native_block"]["body"]
    failure_body = read(57)["native_block"]["body"]
    first_packet, = first_body["transactions"]
    failed_packet, = failure_body["transactions"]
    actual = failed_packet["body"]
    work = actual["payload"]
    ensure(actual["actor"] == WORKER and work["action"] == "evm_call" and work["input"]["to"] == OLD_MANAGER,
           "wrong signed h57 actor or called contract")
    calldata = work["input"]["data"]
    ensure(calldata.startswith(data("applyForJob(uint256,string,bytes32[])")) and work["input"]["gas"] == 2_000_000,
           "wrong exact assignment ABI or reservation")
    job = int(calldata[8:72], 16)

    prior, _ = history.advance(56, failure_body["parent_hash"])
    previous = snapshot(prior, job)
    next_ledger, _ = history.advance(57, h57["tip"])
    observed = snapshot(next_ledger, job)
    receipt = next_ledger.state["compute"]["receipts"][transaction_id(failed_packet)]
    ensure(pins(next_ledger) == h57 and observed["runtime_keccak256"] == previous["runtime_keccak256"],
           "exact h57 checkpoint or runtime changed")
    ensure(observed["manager_slots"] == previous["manager_slots"] == 95 and
           previous["world_sha256"] == observed["world_sha256"] and previous["job"] == observed["job"],
           "resource refusal changed application state")
    ensure(observed["job"]["assigned_agent"] == "0" * 40 and observed["job"]["payout"] == 10_000_000 and
           observed["manager_token_balance"] == observed["obligations"]["lockedEscrow"] == 10_000_000,
           "open funded unassigned Job differs")
    ensure(receipt["status"] == "reverted" and "evm" not in receipt and receipt["fuel_used"] is None and
           receipt["events"] == [] and receipt["fee"] == work["fee"] == 2_000_003,
           "exact resource charge or typed failure record differs")
    old_accounts, new_accounts = (chain.state["accounts"] for chain in (prior, next_ledger))
    collector = prior.genesis["native_fees"]["collector"]
    delta = {name: new_accounts[name]["balance"] - row["balance"] for name, row in old_accounts.items()
             if new_accounts[name]["balance"] != row["balance"]}
    ensure(delta == {WORKER: -receipt["fee"], collector: receipt["fee"]}, "fee was not conserved exactly")
    ensure(new_accounts[WORKER]["nonce"] == old_accounts[WORKER]["nonce"] + 1 == actual["nonce"] + 1,
           "resource-refused certified transaction did not consume the exact nonce")
    ref = geth["receipts"]["supplement-assign-buyer-explicit-acceptance"]
    ensure(ref["native_state_sha256"] == observed["world_sha256"] and ref["contract_slots_before"] == 95 and
           ref["contract_slots_after_geth"] == 101 and ref["geth_message_gas"] == 216_363 and
           ref["geth_error"] is None, "independent Geth capacity control differs")
    return {"status": "PASS_KEYLESS_AUTHENTICATED_H57_RESOURCE_REFUSAL",
            "original_manager": OLD_MANAGER, "h56": previous, "h57": observed,
            "funding_transaction": transaction_id(first_packet), "resource_refused_transaction": transaction_id(failed_packet),
            "original_job_id": job, "h57_exact_input": work["input"], "h57_native_fee": receipt["fee"],
            "h57_native_balance_change": delta, "h57_receipt": receipt,
            "h57_sender_nonce_before": old_accounts[WORKER]["nonce"], "h57_sender_nonce_after": new_accounts[WORKER]["nonce"],
            "consensus_per_record_slot_limit": evm.MAX_SLOTS, "geth_control": ref}


def finalize_at_h92(history, h92, report):
    candidate, _ = history.advance(h92["height"], h92["tip"])
    postponed = snapshot(candidate, None)
    ensure(pins(candidate) == h92 and history.tip_at(57) == report["h57"]["head"]["tip"], "h57 is not exact h92 ancestor")
    ensure(postponed["runtime_commitment"] == report["h56"]["runtime_commitment"] and postponed["manager_slots"] == 87 and
           postponed["manager_token_balance"] == postponed["buyer_token_allowance"] == 0 and
           all(value == 0 for value in postponed["obligations"].values()), "original Manager or remaining custody differs")
    removed = query(candidate, OLD_MANAGER, "getJobCore(uint256)", report["original_job_id"], succeeds=False)
    postponed["prior_original_job_is_queryable"] = False
    postponed["prior_original_job_error"] = removed
    postponed["next_job_id"] = quantity(candidate, OLD_MANAGER, "nextJobId()")
    report["h92"] = postponed
    report["status"] = "PASS_KEYLESS_H57_REFUSAL_AND_EXACT_H92_CONTINUITY"


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("archive", "h57-pin", "geth-control", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--through-h92-pin", type=Path)
    args = parser.parse_args()
    h57 = check_pin(args.h57_pin, H57_PIN_SHA256, 57)
    h92 = check_pin(args.through_h92_pin, H92_PIN_SHA256, 92) if args.through_h92_pin else None
    read = seal_reader(args.archive / "seals")
    genesis = wallet.read_json(args.archive / "genesis.json")
    geth = json.loads(args.geth_control.read_bytes())
    with closing(NativeHistory(genesis, h57["chain_id"], read, retain_blocks=False)) as history:
        report = certify_readback(history, read, h57, geth)
        if h92:
            finalize_at_h92(history, h92, report)
    report["h57_pin_sha256"] = H57_PIN_SHA256
    report["geth_control_sha256"] = digest_file(args.geth_control)
    if h92:
        report["h92_pin_sha256"] = H92_PIN_SHA256
    wallet.write_json(args.output, report)


if __name__ == "__main__":
    main()
