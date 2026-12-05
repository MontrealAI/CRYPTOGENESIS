"""Verify the original physical-clock AGIJobManager approval without signing keys."""

from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from cryptogenesis import sdk, wallet
from cryptogenesis.ledger import LedgerError
from cryptogenesis.submission import transaction_id
from eth_hash.auto import keccak
from qualification import versioned_seals
from qualification.native_history import NativeHistory, seal_reader
from qualification.public_commerce import pins
from sovereign_compute import evm, prague_temporal_execution as temporal


START_PIN = "92dcac9cbfbd58def9f3bf444af97656c6456ad70d8cdb89744798b2da49cab5"
EXPIRY_PIN = "cd9d43aa9e33edf2ca4a3a5131a8a2c971a61968db9ad62ed6eb592180da80ae"
EXPIRY_FINISH = "30dedbe02f8ca79a3e7a58a5159e1ac1dcadc389f9843f0397911e516c58ed16"
EXPIRY_TRANSACTION = "3ec79d44fad71ef97ce73119fdd9d4b5b2ff4632e98b99cd997ad87039f0fe97"
ANCHORS = "d321e69472504f891772da9f9aa4fb421f0c74c76bd20300bea32583426abb63"
ORIGINAL_SCHEDULE = "08b23853ddfd3737d4fd12e659951f1f783007bc36ca1a597b306559684aa196"
SOURCE = "70c7108b7dffb8efdaac259c203223412c7e3829"
DAY = 86_400
SECOND = 10**9
PAYOUT = 100_000_000
MOCK_SUPPLY = 210_000_000
GAS_RESERVATION = 900_000
EMPLOYER = "sponsor-1"
AGENT = "worker-0"
RECIPIENT_30 = "sponsor-2"
RECIPIENT_10 = "sponsor-3"
REVIEWERS = tuple(f"reviewer-{index}" for index in range(4))
TOKEN_ROLES = (EMPLOYER, AGENT, RECIPIENT_30, RECIPIENT_10, *REVIEWERS)
DUAL = {"ml-dsa-65", "slh-dsa-sha2-128f"}
LIABILITIES = ("lockedEscrow", "lockedAgentBonds", "lockedValidatorBonds", "lockedDisputeBonds")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest_file(path):
    return sha256(path.read_bytes()).hexdigest()


def retained_json(path, expected):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == expected, f"retained digest differs for {path.name}")
    return json.loads(raw)


def topic(signature):
    return keccak(signature.encode("ascii")).hex()


def word(value):
    return f"{value:064x}"


def calldata(signature, *values):
    return topic(signature)[:8] + "".join(word(value) for value in values)


def words(hex_data):
    require(type(hex_data) is str and len(hex_data) % 64 == 0, "unexpected static ABI output")
    return tuple(int(hex_data[offset:offset + 64], 16) for offset in range(0, len(hex_data), 64))


def query(chain, target, signature, *values):
    code = chain.state["compute"]["evm"][target]["code"]
    result = temporal.query(chain, "sponsor-0", target, evm.code_commitment(code),
                            calldata(signature, *values), gas=250_000)
    require(result["outcome"] == "success", f"authenticated lookup failed for {signature}")
    return words(result["output"])


def amount(chain, target, signature, *values):
    (single,) = query(chain, target, signature, *values)
    return single


def role_address(chain, role):
    return int(evm.native_address(chain.state["accounts"][role]["compute_id"]), 16)


def economics(chain, manager, token, addresses, job, expiry_job):
    balances = {role: amount(chain, token, "balanceOf(address)", address) for role, address in addresses.items()}
    custody = amount(chain, token, "balanceOf(address)", int(manager, 16))
    supply = amount(chain, token, "totalSupply()")
    liabilities = {field: amount(chain, manager, field + "()") for field in LIABILITIES}
    require(sum(balances.values()) + custody == supply == MOCK_SUPPLY and sum(liabilities.values()) == custody,
            "application custody or accounted token supply differs")
    return {
        "balances": balances,
        "custody": custody,
        "supply": supply,
        "liabilities": liabilities,
        "job": query(chain, manager, "getJobCore(uint256)", job),
        "validation": query(chain, manager, "getJobValidation(uint256)", job),
        "expired_job": query(chain, manager, "getJobCore(uint256)", expiry_job),
        "next_nft": amount(chain, manager, "nextTokenId()"),
    }


def certificate_time(genesis, block, collector, height, tip):
    stamp = block["timestamp"]
    require(block["height"] == collector["height"] == height and collector["tip"] == tip and
            stamp == collector["timestamp"] and
            block["slot"] == collector["slot"] == stamp - genesis["certified_time"]["anchor"] and
            collector["collector_wall_ns"] >= stamp * SECOND, "collector evidence differs from signed time")
    return stamp


def peer_clocks(folder, summaries, seats, policy, stamp, attempt_monotonic):
    observations = {}
    require(set(seats) <= summaries.keys(), "missing certificate-seat clock observations")
    for role, summary in summaries.items():
        require(role in {f"validator-{index}" for index in range(4)}, "unexpected clock observer")
        path = folder / "clock-observations" / f"{role}.jsonl"
        require(path.stat().st_size <= 2**20, "one peer's clock evidence exceeds the replay envelope")
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        require(rows and all(
            row["policy_max_error_seconds"] == policy["max_clock_error"] and
            row["wall_ns_before"] // SECOND <= row["utc_seconds"] <= row["wall_ns_after"] // SECOND and
            0 < row["monotonic_ns_before"] <= row["monotonic_ns_after"] for row in rows
        ), "malformed peer clock evidence")
        brackets = [row["wall_ns_after"] - row["wall_ns_before"] for row in rows]
        require(summary == {"samples": len(rows), "first_wall_seconds": rows[0]["utc_seconds"],
                            "last_wall_seconds": rows[-1]["utc_seconds"],
                            "maximum_observation_bracket_ns": max(brackets)},
                "peer clock summary differs from its sample transcript")
        if role in seats:
            check = next((row for row in reversed(rows)
                          if row["monotonic_ns_before"] >= attempt_monotonic and
                          stamp + policy["max_clock_error"] <= row["utc_seconds"] <=
                          stamp + policy["max_staleness"] - policy["max_clock_error"]), None)
            require(check is not None, "finalizing seat has no eligible post-attempt clock observation")
            observations[role] = {"unix_seconds": check["utc_seconds"],
                                  "monotonic_ns": check["monotonic_ns_before"],
                                  "clock_sample_sha256": digest_file(path)}
    return observations


def check_payout_logs(logs, manager, token, addresses, job, prize, liabilities, token_id):
    validator_budget, amount_30, amount_10, agent_prize = prize
    require(sum(prize) == PAYOUT and validator_budget % len(REVIEWERS) == 0 and
            liabilities["lockedValidatorBonds"] % len(REVIEWERS) == 0, "unexpected original payout arithmetic")
    validator_bond = liabilities["lockedValidatorBonds"] // len(REVIEWERS)
    validator_prize = validator_budget // len(REVIEWERS)
    transfer = topic("Transfer(address,address,uint256)")
    token_credits = Counter()
    payout_events = []
    completed = []
    nft_mints = []
    issued = []
    for event in logs:
        emitter, topics, data = event["address"], event["topics"], event["data"]
        if not topics:
            continue
        if emitter == token and topics[0] == transfer:
            require(len(topics) == 3 and topics[1] == manager.rjust(64, "0"), "unexpected token transfer source")
            (credit,) = words(data)
            token_credits[int(topics[2], 16)] += credit
        elif emitter == manager and topics[0] == topic("JobPayoutDistributed(uint256,uint256,uint256,uint256,uint256)"):
            payout_events.append((topics[1:], words(data)))
        elif emitter == manager and topics[0] == topic("JobCompleted(uint256,address,uint256)"):
            completed.append((topics[1:], data))
        elif emitter == manager and topics[0] == transfer:
            nft_mints.append((topics[1:], data))
        elif emitter == manager and topics[0] == topic("NFTIssued(uint256,address,string)"):
            issued.append(topics[1:])

    credits = {addresses[RECIPIENT_30]: amount_30, addresses[RECIPIENT_10]: amount_10,
               addresses[AGENT]: agent_prize + liabilities["lockedAgentBonds"]}
    credits.update({addresses[role]: validator_prize + validator_bond for role in REVIEWERS})
    require(token_credits == credits and sum(credits.values()) == sum(liabilities.values()) and
            payout_events == [([word(job)], prize)], "certified payout events differ from the accepted distribution")
    require(len(completed) == 1 and len(completed[0][0]) == 3 and
            completed[0][0][:2] == [word(job), word(addresses[AGENT])] and
            int(completed[0][0][2], 16) > 0 and completed[0][1] == "",
            "certified completion event differs from the approved Job")
    require(nft_mints == [([word(0), word(addresses[EMPLOYER]), word(token_id)], "")] and
            issued == [[word(token_id), word(addresses[EMPLOYER])]], "completion NFT issuance differs")
    return {role: credits.get(address, 0) for role, address in addresses.items()}


def check_native(before, after, packet, receipt, timestamp):
    signed = packet["body"]
    exact_fee = before.compute_config()["base_fee"] + GAS_RESERVATION * before.compute_config()["fuel_price"]
    require(signed["payload"]["fee"] == receipt["fee"] == exact_fee == 900_003 and
            0 < receipt["evm"]["gas_used"] <= GAS_RESERVATION and
            receipt["fuel_used"] == receipt["evm"]["gas_used"] and sdk.native_supply(before) == sdk.native_supply(after),
            "actual native fee, certified gas or native supply differs")
    old, new = before.state["accounts"], after.state["accounts"]
    expected_delta = before.split_fee(before.state, exact_fee)
    expected_delta[EMPLOYER] = expected_delta.get(EMPLOYER, 0) - exact_fee
    expected_delta = {name: value for name, value in expected_delta.items() if value}
    deltas = {name: new[name]["balance"] - previous["balance"] for name, previous in old.items()
              if new[name]["balance"] != previous["balance"]}
    require(old.keys() == new.keys() and deltas == expected_delta and
            signed["nonce"] == old[EMPLOYER]["nonce"] and
            all(new[name]["nonce"] == record["nonce"] + int(name == EMPLOYER) for name, record in old.items()),
            "signed employer nonce or native fee credits differ")
    try:
        after.prepare_block([packet], timestamp=timestamp)
    except LedgerError as error:
        require(str(error) in {"transaction has expired", "stale account nonce or policy version"},
                f"unexpected offline replay disposition: {error}")
        duplicate_refusal = str(error)
    else:
        raise ValueError("already certified approval could be prepared a second time")
    unsigned = deepcopy(packet)
    unsigned["body"].update(nonce=new[EMPLOYER]["nonce"], valid_until=after.height + 1)
    unsigned["signatures"] = {}
    try:
        after.prepare_block([unsigned], timestamp=timestamp)
    except LedgerError as error:
        require(str(error) == "insufficient distinct active signature families",
                f"unexpected offline authorization disposition: {error}")
        unsigned_refusal = str(error)
    else:
        raise ValueError("unsigned approval could be prepared")
    return {"fee_test": exact_fee, "charged_execution_gas": receipt["evm"]["gas_used"],
            "fee_deltas_test": deltas, "total_native_test": sdk.native_supply(after)["total"],
            "nonce_before": old[EMPLOYER]["nonce"], "nonce_after": new[EMPLOYER]["nonce"],
            "offline_duplicate_refusal": duplicate_refusal,
            "offline_unsigned_refusal": unsigned_refusal}


def pending(folder, next_height):
    retained = folder / "seals"
    return (
        not (folder / "HOLD-FINISH-APPROVAL.json").exists()
        and not any(height >= next_height for height in versioned_seals.heights(retained))
        and not any(int(path.stem) >= next_height for part in ("seals", "attempts", "steps", "live-rounds")
                    for path in (folder / part).glob("*.json") if path.stem.isdecimal())
    )


def replay(folder, start_pin, expiry_pin, *, terminal_pin=None, terminal_sha256=None, boundary=None):
    initial, predecessor = retained_json(start_pin, START_PIN), retained_json(expiry_pin, EXPIRY_PIN)
    genesis = wallet.read_json(folder / "genesis.json")
    original = wallet.read_json(folder / "HOLD-START.json")
    anchors = retained_json(folder / "HOLD-COLLECTION-ANCHORS.json", ANCHORS)
    schedule = wallet.read_json(folder / "HOLD-SCHEDULE.json")
    expiry = retained_json(folder / "HOLD-FINISH-EXPIRY.json", EXPIRY_FINISH)
    require(initial == original["head"] == anchors["head"] == schedule["launch_pin"] and
            predecessor == expiry["head"] and initial["height"] == 45 and predecessor["height"] == 46 and
            original["source"] == schedule["source"] == SOURCE and
            genesis["native_asset"]["symbol"] == "TEST" and "financial_authority" not in genesis and
            original["external_receipts"] == schedule["external_receipts"] == 0,
            "original physical campaign identity or valueless policy differs")
    prior_stage, stage = schedule["stages"]
    require(prior_stage["hold"] == "expiry" and prior_stage["status"] == "certificate_retained" and
            EXPIRY_FINISH == prior_stage["receipt_sha256"], "original expiry evidence differs")
    window = original["holds"]
    approval_anchor = anchors["approval"]
    manager, token = (original["addresses"][name] for name in ("AGIJobManager", "MockERC20"))
    job, expiry_job = window["approval_job"], window["expiry_job"]
    cutoff = window["approval_cutoff"]
    clock_error = genesis["certified_time"]["max_clock_error"]
    require(job == 1 and expiry_job == 0 and approval_anchor["height"] == window["approval_height"] == 42 and
            window["original_challenge_seconds"] == stage["required_same_boot_elapsed_seconds"] == DAY and
            approval_anchor["timestamp"] == window["approval_timestamp"] == cutoff - DAY and
            anchors["boot_identity_sha256"] == approval_anchor["boot_identity_sha256"] ==
            stage["collection_boot_identity_sha256"] and
            stage["hold"] == "approval" and stage["exclusive_cutoff_unix_seconds"] == cutoff == 1_796_506_814 and
            stage["eligible_attempt_unix_seconds"] == cutoff + clock_error + 2 and
            stage["eligible_attempt_monotonic_ns"] == approval_anchor["observed_after_collection_monotonic_ns"] + DAY * SECOND and
            stage["projected_earliest_wall_unix_ns"] ==
            max(stage["eligible_attempt_unix_seconds"] * SECOND,
                approval_anchor["observed_after_collection_wall_ns"] + DAY * SECOND) and
            stage["collection_tip"] == approval_anchor["tip"] and stage["collection_height"] == 42,
            "approval stage does not preserve the exact physical anchor and original interval")
    reader = seal_reader(folder / "seals")
    collector42 = retained_json(folder / "live-rounds" / "00000042.json", approval_anchor["clock_record_sha256"])
    require(approval_anchor["observed_after_collection_wall_ns"] >=
            approval_anchor["observed_certified_collector_wall_ns"] == collector42["collector_wall_ns"],
            "approval anchor predates the observed certificate collection")
    with closing(NativeHistory(genesis, initial["chain_id"], reader, retain_blocks=False)) as audit:
        threshold, _ = audit.advance(42, approval_anchor["tip"])
        block42 = audit.blocks[41]["body"]
        require(certificate_time(genesis, block42, collector42, 42, threshold.tip) == cutoff - DAY,
                "replayed threshold approval timestamp differs")
        (approval_packet,) = block42["transactions"]
        approval_action = approval_packet["body"]["payload"]
        validations = query(threshold, manager, "getJobValidation(uint256)", job)
        approval_receipt = threshold.state["compute"]["receipts"][transaction_id(approval_packet)]
        require(approval_packet["body"]["actor"] == REVIEWERS[2] and set(approval_packet["signatures"]) == DUAL and
                approval_action["action"] == "evm_call" and approval_action["input"]["to"] == manager and
                approval_action["input"]["data"].startswith(calldata("validateJob(uint256,string,bytes32[])", job)) and
                approval_receipt["status"] == "committed" and validations[:3] == (1, 3, 0) and
                amount(threshold, manager, "requiredValidatorApprovals()") == 3 and
                amount(threshold, manager, "challengePeriodAfterApproval()") == DAY,
                "signature, exact third approval, or untouched original contract period differs")
        launch, _ = audit.advance(45, initial["tip"])
        require(pins(launch) == initial, "independent h45 launch root differs")
        early = window["premature"]["approval"]
        (early_packet,) = audit.blocks[44]["body"]["transactions"]
        early_receipt = launch.state["compute"]["receipts"][transaction_id(early_packet)]
        require(early["height"] == 45 and early["timestamp"] == audit.blocks[44]["body"]["timestamp"] < cutoff and
                early_packet["body"]["actor"] == EMPLOYER and
                early_packet["body"]["payload"]["input"]["data"] == calldata("finalizeJob(uint256)", job) and
                early_receipt["status"] == "reverted" and early_receipt["evm"]["outcome"] == "reverted" and
                early_receipt["evm"]["output"] == early["reason"] == topic("InvalidState()")[:8],
                "original early payment refusal differs")
        before, _ = audit.advance(46, predecessor["tip"])
        require(pins(before) == predecessor and before.compute_config()["evm"] == temporal.PROFILE,
                "independent h46 expiry root or execution profile differs")
        expiry_block = audit.blocks[45]["body"]
        (expiry_packet,) = expiry_block["transactions"]
        expiry_txid = transaction_id(expiry_packet)
        expiry_signed = expiry_packet["body"]
        expiry_execution = expiry_signed["payload"]["input"]
        expiry_receipt = before.state["compute"]["receipts"][expiry_txid]
        require(expiry_txid == EXPIRY_TRANSACTION and set(expiry_packet["signatures"]) == DUAL and
                expiry_signed["actor"] == EMPLOYER and expiry_execution["to"] == manager and
                expiry_execution["data"] == calldata("expireJob(uint256)", expiry_job) and
                expiry["original_duration_seconds"] == 3_600 and
                expiry["same_boot_observed_elapsed_ns_before_submission"] >= 3_600 * SECOND and
                expiry["timestamp"] == expiry_block["timestamp"] > window["expiry_cutoff"] and
                expiry_receipt["status"] == "committed" and expiry_receipt["evm"]["outcome"] == "success",
                "recovered expiry is not the original successful qualifying transaction")
        expiry_native = check_native(launch, before, expiry_packet, expiry_receipt, expiry_block["timestamp"])
        addresses = {role: role_address(before, role) for role in TOKEN_ROLES}
        funded = economics(before, manager, token, addresses, job, expiry_job)
        core = funded["job"]
        require(core[:3] == (addresses[EMPLOYER], addresses[AGENT], PAYOUT) and core[5:8] == (0, 0, 0) and
                funded["validation"][:3] == (1, 4, 0) and funded["expired_job"][7] == 1 and
                funded["liabilities"] == expiry["liabilities_micro_units"] == {
                    "lockedEscrow": PAYOUT, "lockedAgentBonds": 5_001_800,
                    "lockedValidatorBonds": 60_000_000, "lockedDisputeBonds": 0},
                "original approval Job, expiry or funding differs on authenticated h46")
        common = {"launch": initial, "expiry": predecessor, "expiry_transaction": expiry_txid,
                  "expiry_native": expiry_native, "approval_start_height": 42,
                  "approval_start_unix_seconds": block42["timestamp"], "unchanged_period_seconds": DAY,
                  "exclusive_cutoff_unix_seconds": cutoff, "original_eligible_monotonic_ns": stage["eligible_attempt_monotonic_ns"],
                  "projected_earliest_wall_unix_ns": stage["projected_earliest_wall_unix_ns"],
                  "before": funded, "receipts_external_cash": 0,
                  "timing_scope": "signed native history with retained same-host kernel observations"}
        if terminal_pin is None:
            require(stage["status"] == "scheduled" and not any(field.startswith("attempted_") for field in stage) and
                    pending(folder, 47) and wallet.read_json(folder / "pins.json") == predecessor,
                    "approval has submission or disposition evidence requiring reconciliation")
            return common | {"status": "PENDING_NO_CERTIFIED_APPROVAL", "terminal": None}

        finish = retained_json(terminal_pin, terminal_sha256)
        require(finish["height"] == 47 and finish["chain_id"] == predecessor["chain_id"] and
                wallet.read_json(folder / "pins.json") == finish, "terminal pin is not the exact h46 continuation")
        observed = wallet.read_json(folder / "HOLD-FINISH-APPROVAL.json")
        collector = wallet.read_json(folder / "live-rounds" / "00000047.json")
        permit = wallet.read_json(boundary)
        require(permit == {"schema": "sovereign.r13.original-approval-permit.v1", "chain_id": predecessor["chain_id"],
                           "parent": predecessor["tip"], "source": SOURCE, "schedule_sha256": ORIGINAL_SCHEDULE,
                           "job": job, "action": "finalizeJob", "exclusive_cutoff_unix_seconds": cutoff,
                           "eligible_attempt_monotonic_ns": stage["eligible_attempt_monotonic_ns"],
                           "profile": "valueless-only", "head": predecessor},
                "public attempt boundary does not describe the exact retained authorization")
        after, _ = audit.advance(47, finish["tip"])
        require(pins(after) == finish, "independently held terminal mismatch")
        native47 = audit.blocks[46]
        body = native47["body"]
        stamp = certificate_time(genesis, body, collector, 47, finish["tip"])
        elapsed = observed["same_boot_observed_elapsed_ns_before_submission"]
        require(stage["status"] == "certificate_retained" and stage["exit_code"] == 0 and
                stage["receipt_sha256"] == digest_file(folder / "HOLD-FINISH-APPROVAL.json") and
                stage["attempted_at_monotonic_ns"] >= approval_anchor["observed_after_collection_monotonic_ns"] + elapsed and
                stage["eligible_attempt_unix_seconds"] <= stage["attempted_at_unix_seconds"] <=
                collector["collector_wall_ns"] // SECOND <= stage["finished_at_unix_seconds"] and
                stamp >= stage["attempted_at_unix_seconds"] - clock_error and elapsed >= DAY * SECOND and
                observed["status"] == "CERTIFIED_AFTER_LIVE_ELAPSE" and observed["head"] == finish and
                observed["outcome"] == "success" and observed["hold"] == "approval" and
                observed["original_duration_seconds"] == DAY and observed["collection_anchor"] == approval_anchor and
                observed["timestamp"] == stamp == after.state["certified_time"]["timestamp"] and
                stamp - cutoff == observed["seconds_after_cutoff"] > 0,
                "terminal clock, observed full day or attempt journal differs")
        (packet,) = body["transactions"]
        signed = packet["body"]
        payload = signed["payload"]
        execution = payload["input"]
        families = native47["certificate"]
        require(body["parent_hash"] == predecessor["tip"] and len(families) >= 3 and
                all(set(pair) == DUAL for pair in families.values()) and set(packet["signatures"]) == DUAL and
                signed["actor"] == EMPLOYER and signed["kind"] == "compute" and signed["valid_until"] == 47 and
                set(payload) == {"action", "fee", "input"} and payload["action"] == "evm_call" and
                execution == {"to": manager, "code": evm.code_commitment(before.state["compute"]["evm"][manager]["code"]),
                              "data": calldata("finalizeJob(uint256)", job), "gas": GAS_RESERVATION,
                              "value": 0, "runtime": temporal.PROFILE},
                "terminal transaction differs from the original dual-PQ deadline-bound approval")
        clock_witnesses = peer_clocks(folder, observed["peers"], set(families), genesis["certified_time"], stamp,
                                     stage["attempted_at_monotonic_ns"])
        txid = transaction_id(packet)
        receipt = after.state["compute"]["receipts"][txid]
        step = wallet.read_json(folder / "steps" / "00000047.json")
        attempt = wallet.read_json(folder / "attempts" / "00000047.json")
        require(step["transaction"] == txid and step["receipt"] == receipt and step["tip"] == finish["tip"] and
                attempt == {key: step[key] for key in
                            ("name", "actor", "evm_actor", "signed_input", "expected_outcome", "transaction")} and
                attempt["actor"] == EMPLOYER and attempt["signed_input"] == payload and
                receipt["status"] == "committed" and receipt["evm_profile"] == temporal.PROFILE and
                receipt["evm"]["outcome"] == "success" and receipt["evm"]["address"] == manager and
                receipt["evm"]["output"] == "", "certified terminal receipt differs")
        settled = economics(after, manager, token, addresses, job, expiry_job)
        nft_id = funded["next_nft"]
        distribution = (8_000_000, 30_000_000, 10_000_000, 52_000_000)
        credits = check_payout_logs(receipt["evm"]["logs"], manager, token, addresses, job, distribution,
                                    funded["liabilities"], nft_id)
        observed_credits = {role: settled["balances"][role] - balance for role, balance in funded["balances"].items()}
        require(observed_credits == credits and settled["job"][:5] == core[:5] and
                settled["job"][5:8] == (1, 0, 0) and settled["expired_job"] == funded["expired_job"] and
                settled["next_nft"] == nft_id + 1 and amount(after, manager, "ownerOf(uint256)", nft_id) == addresses[EMPLOYER] and
                settled["custody"] == 0 and settled["liabilities"] == observed["liabilities_micro_units"] and
                not any(settled["liabilities"].values()), "terminal token balances, NFT or zero liabilities differ")
        net = check_native(before, after, packet, receipt, stamp)
        require(pins(after) == finish, "offline rejection controls changed the authenticated terminal")
        return common | {"status": "PASS_KEYLESS_LIVE_APPROVAL_REPLAY", "terminal": finish,
                         "terminal_pin_sha256": terminal_sha256, "certified_transaction": txid,
                         "certified_unix_seconds": stamp, "certified_slot": body["slot"],
                         "certified_seconds_after_cutoff": stamp - cutoff, "observed_elapsed_ns": elapsed,
                         "validator_seats": sorted(families), "exact_transactions_in_terminal_block": 1,
                         "finalizing_seat_clock_observations": clock_witnesses,
                         "payout_micro_units": dict(zip(("validators", "wallet30", "wallet10", "agent"), distribution)),
                         "credit_with_released_bond_micro_units": credits, "completion_nft_id": nft_id,
                         "native": net, "after": settled}


def main():
    cli = ArgumentParser(description=__doc__)
    for flag in ("history", "start-pin", "expiry-pin"):
        cli.add_argument("--" + flag, type=Path, required=True)
    cli.add_argument("--terminal-pin", type=Path)
    cli.add_argument("--terminal-sha256")
    cli.add_argument("--boundary", type=Path, help="public APPROVAL-ATTEMPT-BOUNDARY.json")
    args = cli.parse_args()
    if sum(value is not None for value in (args.terminal_pin, args.terminal_sha256, args.boundary)) not in (0, 3):
        cli.error("supply all three terminal proofs, or omit all three to verify the pending hold")
    print(json.dumps(replay(args.history, args.start_pin, args.expiry_pin, terminal_pin=args.terminal_pin,
                            terminal_sha256=args.terminal_sha256, boundary=args.boundary), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
