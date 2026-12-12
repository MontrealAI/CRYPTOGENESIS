"""Signer-free replay of managed-committee TEST seals with the installed shared-proof runtime."""
import hashlib
import json
import os
from collections import Counter, defaultdict
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(items):
    result = dict(items)
    require(len(result) == len(items), "duplicate JSON member")
    return result


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def pin(obj):
    from cryptogenesis.codec import canonical

    return hashlib.sha256(canonical(obj)).hexdigest()


def _signers(signatures, committee, quorum, phase):
    from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS

    require(len(signatures) == quorum and signatures.keys() <= committee.keys()
            and all(set(pair) == set(PQ_ONLY_ALGORITHMS) for pair in signatures.values()),
            f"incorrect {phase} quorum, signer roster or signature families")
    return sorted(signatures)


def verify_step(parent, seal):
    """Authenticate a child against the already verified parent. Only the parent elects."""
    from cryptogenesis import native_committee_handoff as election, validator_registry_governance as reg
    from cryptogenesis.ledger import SOV_DYNAMIC_ROSTER_OPERATION
    from qualification.unified_network import verify_certified

    require(parent.committee_test and reg.FIELD in parent._state, "requires a managed TEST committee")
    old = parent._state[election.FIELD]
    before = parent._state["validators"]
    child = verify_certified(parent, seal)
    after = child._state["validators"]
    new = child._state[election.FIELD]
    block = seal["native_block"]
    require(parent.quorum == 2 * len(before) // 3 + 1 and child.quorum == 2 * len(after) // 3 + 1,
            "unsupported committee quorum")
    require(len(block["body"]["transactions"]) == 1, "expected one native round intent")
    tx, = block["body"]["transactions"]
    operation = tx["body"]["kind"]
    role, handoff = None, []
    if operation == SOV_DYNAMIC_ROSTER_OPERATION:
        change = tx["body"]["payload"]["change"]
        operation, role = change["kind"], change.get("role")
        if tx["proof"]["handoff"]:
            handoff = _signers(tx["proof"]["handoff"], after, child.quorum, "incoming")
    if operation == election.ROTATE:
        pending = old["pending_entropy"]
        require(pending and handoff and new["selection_epoch"] == pending["selection_epoch"]
                == old["selection_epoch"] + 1 and len(after) == pending["committee_size"]
                and new["pending_entropy"] is None, "wrong handoff epoch or size")
    else:
        require(new["selection_epoch"] == old["selection_epoch"] and before.keys() == after.keys(),
                "committee changed outside election")
    if operation == reg.ROTATE_TEST_KEYS:
        require(role in before and handoff and
                set(before[role]["keys"].values()).isdisjoint(after[role]["keys"].values()),
                "missing successor keys or handoff")
    delta = int(operation == reg.REGISTER) - int(operation == reg.EXIT)
    require(new["registry"]["count"] == old["registry"]["count"] + delta, "registry count mismatch")
    if delta:
        reservation = child._state[reg.FIELD][role]
        require(role not in after and reservation["exited"] is (delta < 0), "wrong reservation status")
    signers = _signers(block["certificate"], before, parent.quorum, "application")
    return child, dict(height=child.height, epoch=old["selection_epoch"], next_epoch=new["selection_epoch"],
                       eligible=old["registry"]["count"], next_eligible=new["registry"]["count"],
                       committee=sorted(before), next_committee=sorted(after), quorum=parent.quorum,
                       committee_sha256=pin(before), next_committee_sha256=pin(after),
                       prevotes=_signers(seal["prevotes"]["signatures"], before, parent.quorum, "prevote"),
                       precommits=_signers(seal["precommits"]["signatures"], before, parent.quorum, "precommit"),
                       included=len(signers), signers=signers, operation=operation, role=role,
                       handoff_signers=handoff)


def check_duty(parent, child, seal, duty_row):
    """After verify_step, credit certified votes and separately validated additional outbox votes."""
    from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS

    block = seal["native_block"]
    included = block["certificate"]
    before = parent._state["validators"].keys()
    outbox = duty_row["performed_outbox"]
    require(duty_row["height"] == child.height == parent.height + 1 and duty_row["parent"] == parent.tip
            and duty_row["proposal"] == child.tip and duty_row["scheduled"] == sorted(before)
            and duty_row["included"] == sorted(included), "duty position, roster or certificate mismatch")
    unreadable = duty_row["outbox_unreadable"]
    require(duty_row["without_matching_application_duty"] == [] and before == included.keys() | outbox.keys()
            and len(unreadable) == len(set(unreadable)) and set(unreadable) <= included.keys() - outbox.keys(),
            "missing, unreadable or unscheduled duty")
    for role, signatures in outbox.items():
        require(set(signatures) == set(PQ_ONLY_ALGORITHMS), "missing duty signature family")
        if included.get(role) != signatures:
            parent.validate_vote(block["body"], dict(validator=role, block_id=child.tip, signatures=signatures))
    return {r: dict(assigned=1, performed=1, included=int(r in included)) for r in before}


def _observe(sample, eligible, step, tip, previous):
    workers = sample["runtimes"]
    require(workers.keys() == eligible, "observed worker roster differs from authenticated roster")
    pids = {r: worker["pid"] for r, worker in workers.items()}
    require(all(type(pid) is int and pid > 0 for pid in pids.values())
            and len(set(pids.values())) == len(eligible) and (previous is None or previous == pids),
            "worker PID missing, duplicated or replaced")
    active = set(step["next_committee"])
    require(all(w["height"] == step["height"] and w["tip"] == tip and w["active"] is (r in active)
                for r, w in workers.items()), "worker outside certified position")
    return pids


def _eligible(chain):
    from cryptogenesis import native_committee_handoff as election, validator_registry_governance as reg

    reg.verify_reservations(chain._state, chain._state[election.FIELD])
    return {role for role, reservation in chain._state[reg.FIELD].items() if not reservation["exited"]}


def _chain(native, genesis_sha256):
    from qualification.unified_rules import StandardNativeLedger

    raw = (native / "genesis.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == genesis_sha256, "unexpected genesis SHA-256")
    genesis = json.loads(raw, object_pairs_hook=unique)
    require(genesis["native_asset"]["symbol"] == "TEST" and genesis["launch_profile"] == "pq-only-valueless-v1"
            and "financial_authority" not in genesis, "requires private valueless TEST")
    if provider := os.environ.get("CRYPTOGENESIS_BUNDLED_LIBCRYPTO"):
        from qualification.component_consensus import ComponentCrypto

        return StandardNativeLedger(genesis, ComponentCrypto(Path(provider)))
    return StandardNativeLedger(genesis)


def _account(parent, child, body, policy, balances, fees):
    """Independent payment and sponsorship oracle for this archive's fee route."""
    if body["kind"] not in ("transfer", "sponsor_account"):
        return
    payload = body["payload"]
    payment = body["kind"] == "transfer"
    fee = policy["native_fees"]["transfer" if payment else "registration"]
    require(fee == payload["fee"], "fee differs from genesis")
    recipient = payload["to" if payment else "account"]
    actor = body["actor"]
    balances[actor] -= payload["amount"] + fee
    balances[recipient] += payload["amount"]
    basis = policy["validator_economics"]["share_bps"]
    pool, fraction = divmod(parent._state["fee_fraction"] + basis * fee, 10_000)
    collector = policy["native_fees"]["collector"]
    balances[collector] += fee - pool
    payees = parent._state["validator_payees"]
    seats = sorted(payees)
    share, extra = divmod(pool, len(seats))
    cursor = parent._state["reward_cursor"]
    for offset in range(len(seats)):
        role = seats[(cursor + offset) % len(seats)]
        amount = share + int(offset < extra)
        balances[payees[role]] += amount
        fees[role] += amount
    require(child._state["fee_fraction"] == fraction
            and child._state["reward_cursor"] == (cursor + extra) % len(seats)
            and all(child._state["accounts"][name]["balance"] == balances[name]
                    for name in (actor, recipient, collector, *payees.values())), "payment or fee split mismatch")


def replay_archive(native_dir: Path, genesis_sha256: str, expected_n: int) -> dict:
    """Replay the existing single-pool component export, without signing or opening any network endpoint."""
    from qualification import proof_components as components
    from qualification.consensus_scale_ramp import checkpoint
    from cryptogenesis import native_committee_handoff as election, validator_registry_governance as reg
    from cryptogenesis.codec import canonical

    native = Path(native_dir)
    chain = _chain(native, genesis_sha256)
    report = read(native / "report.json")
    plan = read(native / "rotation-preflight.json")
    window = read(native / "duty-coverage.json")
    terminal = read(native / "terminal-checkpoint.json")
    cold = read(native / "cold-proof-recovery.json")
    parked = read(native / "parked-restart.json")
    reconstruction = read(native / "keyless-reconstruction.json")
    last = window["end_height"]
    first = window["start_after_height"] + 1
    require(0 < first <= last <= terminal["height"] == len(report["blocks"])
            and window == report["duty_coverage"] and plan["chain_id"] == chain.chain_id
            and plan["generated_at_ms"] <= window["start_utc_ms"] < window["end_utc_ms"]
            and not plan["missing"], "inconsistent duty window")
    require(sorted(p.name for p in (native / "duties").iterdir()) ==
            sorted(f"{h:08d}.json" for h in range(first, last + 1)), "incomplete duty export")
    require({p.name for p in (native / "seals").iterdir()} ==
            {f"{h:08d}" for h in range(1, terminal["height"] + 1)}, "incomplete seal directory")
    require(0 < cold["checkpoint"]["height"] <= terminal["height"] and 0 < parked["height"] <= terminal["height"],
            "recovery outside replay")
    policy = chain.genesis
    balances = Counter({name: row["balance"] for name, row in chain._state["accounts"].items()})
    initial_supply, fees = sum(balances.values()), Counter()
    require(len(plan["proposal_tips"]) == terminal["height"], "incomplete preflight forecast")
    totals = defaultdict(Counter)
    operations, sizes = Counter(), Counter()
    wire, rotations, events = [], [], []
    observed, pids = window["start_utc_ms"], None
    eligible, all_signers, open_keys = None, set(), {}
    transcript = hashlib.sha256()
    with (native / "local-runtime-samples.jsonl").open("rb") as samples:
        for h, (raw_sample, logged) in enumerate(zip(samples, report["blocks"], strict=True), 1):
            folder = native / "seals" / f"{h:08d}"
            anchor = components.anchor(chain)
            evidence = components.load(folder, "seal", anchor)
            seal = evidence["seal"]
            child, step = verify_step(chain, seal)
            prepared = components.prepare({"source": "peer-sync", "seal": seal}, "seal", anchor)
            require((folder / "manifest.json").read_bytes() == canonical(prepared.manifest) + b"\n",
                    f"noncanonical proof at {h}")
            wire.append(prepared.wire_bytes)
            transcript.update(canonical(dict(step, tip=child.tip, manifest_root=prepared.manifest["root"])) + b"\n")
            sample = json.loads(raw_sample, object_pairs_hook=unique)
            head = checkpoint(child)
            require(logged["height"] == h == sample["height"] and sample["tip"] == child.tip
                    and plan["proposal_tips"][h - 1] == child.tip and logged["checkpoint"] == head
                    and logged["eligible"] == step["next_eligible"]
                    and logged["outgoing"] == step["committee"] and logged["resulting"] == step["next_committee"]
                    and logged["election_epoch"] == step["next_epoch"] and logged["proof_wire_bytes"] == wire[-1]
                    and logged["application_signers"] == step["signers"] and logged["prevote_signers"] == step["prevotes"]
                    and logged["precommit_signers"] == step["precommits"], f"substituted block evidence at {h}")
            all_signers.update(step["signers"])
            for signer in set(step["signers"]).intersection(open_keys):
                open_keys.pop(signer)["successor_signed_at"] = h
            op, role = step["operation"], step["role"]
            operations[op] += 1
            body = seal["native_block"]["body"]["transactions"][0]["body"]
            _account(chain, child, body, policy, balances, fees)
            if op == election.ROTATE:
                rotations.append(dict(height=h, epoch=step["next_epoch"], outgoing=step["committee"],
                                      incoming=step["next_committee"], tip=child.tip))
            if op in (reg.REGISTER, reg.EXIT, reg.ROTATE_TEST_KEYS):
                event = dict(height=h, role=role, operation=op)
                if op == reg.EXIT:
                    payee = child._state[reg.FIELD][role]["payee"]
                    event["retained"] = child._state["accounts"][payee]["balance"]
                    require(event["retained"] == chain._state["accounts"][payee]["balance"],
                            "retired payee balance changed")
                if op == reg.ROTATE_TEST_KEYS:
                    require(role not in open_keys, "no evidence of use of previous successor")
                    open_keys[role] = event
                events.append(event)
            if h == cold["checkpoint"]["height"]:
                require(cold["checkpoint"] == head, "cold recovery checkpoint mismatch")
            if h == parked["height"]:
                require(parked["tip"] == child.tip and parked["role"] in _eligible(child) - set(step["next_committee"])
                        and parked["active"] is False and parked["signing_keys_loaded"] is False
                        and parked["wallet_calls"] == 0 and parked["store_reused"] is True
                        and parked["indexed_verified"] == parked["proof_count"] == h, "parked restart mismatch")
            if first <= h <= last:
                if eligible is None:
                    eligible = _eligible(chain)
                    require(sorted(eligible) == plan["eligible"] == window["common_synchronized"],
                            "registered roster differs from certified reservations")
                require(op not in (reg.REGISTER, reg.EXIT), "membership changes within this common duty window")
                require(observed <= sample["observed_at_ms"] <= window["end_utc_ms"], "sample outside duty window")
                observed = sample["observed_at_ms"]
                pids = _observe(sample, eligible, step, child.tip, pids)
                sizes[f'{step["quorum"]}/{len(step["committee"])}'] += 1
                duty = read(native / "duties" / f"{h:08d}.json")
                for r, counts in check_duty(chain, child, seal, duty).items():
                    totals[r].update(counts)
                if h == last:
                    require(step["next_epoch"] == plan["last_epoch"] == window["last_selection_epoch"]
                            == window["selection_epoch_limit"], "wrong final duty epoch")
            chain = child
    require(checkpoint(chain) == terminal == report["checkpoint"] == reconstruction["checkpoint"]
            and reconstruction["native_signer"] is False, "terminal or keyless reconstruction mismatch")
    require(rotations == plan["rotations"] and not open_keys, "election or successor evidence missing")
    if "permanently_exited" in report:
        require(any(event["operation"] == reg.EXIT and event["role"] == report["permanently_exited"]
                    and event["retained"] == report["retirement_retained_paid_reward"] for event in events),
                "retirement or retained payout mismatch")
    if "rotated_active_role" in report:
        require(any(event["operation"] == reg.ROTATE_TEST_KEYS and event["role"] == report["rotated_active_role"]
                    for event in events), "key rotation mismatch")
    require(type(expected_n) is int and len(eligible) == expected_n, "eligible population differs from expected count")
    require(eligible == totals.keys() and window["scheduled"] == window["performed"] == sorted(totals)
            and window["certificate_included"] == sorted(r for r in totals if totals[r]["included"])
            and window["without_verified_duty"] == [], "missing identity duties or inconsistent coverage")
    require(report["peer_instances"] == len(pids) and report["shared_public_proofs"] is True
            and report["distinct_certified_application_signers"] == len(all_signers), "reported participation mismatch")
    actual = {name: row["balance"] for name, row in chain._state["accounts"].items()}
    require(actual == dict(balances) == plan["terminal_balances"], "payment ledger mismatch or unsupported workload")
    require(initial_supply == report["test_supply"] == sum(actual.values()),
            "single-pool TEST balance conservation failed")
    return dict(format="u3-component-history-v1", scored=False, genesis_sha256=genesis_sha256,
                transcript_sha256=transcript.hexdigest(), terminal=terminal, operations=dict(operations),
                supply=initial_supply, validator_fee_credits=dict(fees),
                eligible_in_window=len(eligible), eligible_at_tip=len(_eligible(chain)),
                workers_sampled=len(pids), scheduled_and_performed=len(totals),
                application_signers_in_window=sum(bool(row["included"]) for row in totals.values()),
                duty_window=[first, last], duties=dict(totals), quorum_over_seats=dict(sizes),
                elections=[[r["height"], r["epoch"], len(r["incoming"])] for r in rotations],
                registry_events=events, proof_wire_bytes=wire, total_proof_wire_bytes=sum(wire),
                recovery_observations=dict(cold_height=cold["checkpoint"]["height"], parked_height=parked["height"]))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native_dir", type=Path)
    parser.add_argument("genesis_sha256")
    parser.add_argument("expected_n", type=int)
    print(json.dumps(replay_archive(**vars(parser.parse_args())), sort_keys=True, indent=2))
