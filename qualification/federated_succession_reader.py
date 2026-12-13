"""Replay both enrolled TEST domains with separately retained pre-cut and terminal pins."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cryptogenesis import archive, certified_time, crypto, delayed_settlement as delayed, history, history_renewal
from cryptogenesis import native_federation as federation, upgrade_review as review, wallet
from cryptogenesis.codec import canonical, digest
from qualification import checkpoint_sync, native_history, versioned_seals
from qualification.federated_succession import (
    CHECKPOINTS, CURRENT, EDGES, ORIGINAL, SUITES, check, pins, proposal,
)
from qualification.unified_network import StandardCrypto, SUSTAINED_SEAL_FORMAT, verify_certified
from qualification.round_transcript import DOMAIN
from qualification.unified_rules import Routes, StandardNativeLedger
from sovereign_compute import batch_campaign as jobs, wasm_memory

ORDER = [0] * 14 + [1] * 3 + [0] * 3 + [1, 0, 0]
ACTIONS = (
    (*jobs.PHASES[:-1], "job_commission", "deploy", "domain_reserve", "admit_capability",
     "replace_governor", "admit_capability", "admit_capability", "job_settle", "transfer", "job_cancel",
     "domain_settle", "domain_refund", "domain_reserve", "domain_settle", "deploy"),
    ("admit_capability", "domain_claim", "domain_cancel", "domain_claim"),
)
# Expected net movements include fees. An absent account must have zero movement.
DELTAS = (
    {1: {"sponsor-0": -18, "collector": 3}, 2: {"worker-0": -3, "collector": 3},
     3: {"reviewer-0": -3, "collector": 3}, 4: {"sponsor-0": -3, "collector": 3},
     5: {"sponsor-1": -18, "collector": 3}, 6: {"sponsor-3": -62, "collector": 62},
     7: {"sponsor-3": -28}, 12: {"worker-0": 12, "collector": 3},
     13: {"sponsor-2": -19, "worker-2": 17, "collector": 2},
     14: {"worker-1": -3, "sponsor-1": 15, "collector": 3}, 16: {"sponsor-3": 11},
     17: {"sponsor-3": -7}, 19: {"sponsor-3": -68, "collector": 68}},
    {2: {"worker-3": 17}, 4: {"worker-3": 7}},
)
REFUSALS = {
    "wrong_reviewer", "minority", "wrong_parent", "retired_governor", "early_review",
    "changed_constitution", "premature_runtime", "obsolete_review", "different_quorum", "wrong_domain",
    "stale_8", "stale_10", "stale_11", "duplicate_payout", "duplicate_transfer", "duplicate_refund",
    "fresh_payout", "fresh_refund", "repeat_2", "repeat_3", "repeat_4", "claim_as_refund",
    "cancel_as_claim", "repeat_domain_settle", "repeat_domain_refund",
}


def refused(fn):
    try:
        fn()
    except ValueError as error:
        return str(error)
    raise ValueError("negative case unexpectedly accepted")


def check_cut(event, parent, current, block):
    h = current.height
    pair = set(event["minority"])
    check(event["height"] == h and event["parent"] == pins(parent) and event["quorum"] == 3
          and event["checks"] > 0 and event["minority_ns"] >= 2_000_000_000
          and len(pair) == 2 and pair <= parent.genesis["validators"].keys(), "missing minority halt")
    votes = event["retained_vote_hashes"]
    check(set(votes) == pair and all(row and all(len(x) == 64 for x in row) for row in votes.values())
          and event["minority_restarted_with_same_votes"] is True, "missing restart evidence")
    rules = Routes(parent, [block["body"], parent.prepare_block([])], prepared_timeouts=True)
    first, other = rules.proposals
    check(set(event["fences"]) == pair, "missing durable signer challenge")
    for seat, proof in event["fences"].items():
        check(proof["refused"] == other and proof["reason"] == "the phase already has a durable vote"
              and sha256(canonical(proof["prevote"])).hexdigest() in votes[seat], "unbound signer challenge")
        packet = rules.vote_packet(seat, 0, "prevote", first)
        rules.authorize_packet(dict(packet, signatures=proof["prevote"]),
                               DOMAIN + canonical(rules.body(0, "prevote", first)))
    check(event["cut"] == dict(certified_height=h, before_apply=h-1, tip=current.tip)
          and event["recovered"] == h and event["new_process"] is True, "missing post-certificate recovery")


def verify(folder, before_pin, terminal_pin, revision, root):
    def read(name):
        return wallet.read_json(folder / (name + ".json"))

    def checksum(name):
        return sha256((folder / (name + ".json")).read_bytes()).hexdigest()

    check(checksum("pins") == terminal_pin, "wrong terminal pin")
    end, before = read("pins"), read("before")
    check(end["before"] == before_pin == sha256(canonical(before)).hexdigest()
          and before["source"] == revision, "wrong campaign or source")
    check(checksum("checkpoint-5") == before["original_checkpoint"], "original wallet checkpoint differs")
    check(end["observations"] == checksum("observations") and end["refusals"] == checksum("refusals"),
          "changed observations")
    observers, negatives = read("observations"), read("refusals")
    check(set(negatives) == REFUSALS and len(observers["states"]) == len(ORDER)
          and [x["height"] for x in observers["faults"]] == [8, 10], "incomplete evidence")
    cases = {}
    for key, signature in negatives.items():
        case = read("refused/" + key)
        check(sha256(canonical(case)).hexdigest() == signature, "altered refusal")
        cases[key] = case
    geneses = [read("genesis-0"), read("genesis-1")]
    allocation, enrolled = federation.partition([{k: v for k, v in g.items() if k != federation.FIELD}
                                                 for g in geneses])
    check(enrolled == geneses and allocation == before["allocation"] and allocation["supply"] == 260000
          and allocation["profile"] == federation.EVOLVING, "wrong allocation")
    backend = StandardCrypto()
    initial = [StandardNativeLedger(g, backend) for g in geneses]
    chains = initial.copy()
    witness, policy = read("witness"), before["witness"]
    keys = history.validate_policy(witness, policy, backend)
    readers = [native_history.seal_reader(folder / d) for d in ("seals", "remote")]
    check(sorted(versioned_seals.heights(folder / "seals")) == list(range(9, 20)), "storage cut")
    payment, payout = read("payment"), read("payout")
    history_rows, anchors, rejected, routes, decisions, blocks = [], [], {}, [], [], []
    trust = root / "wallet"
    for i, index in enumerate(ORDER):
        parent = chains[index]
        h = parent.height + 1
        seal = readers[index](h)
        block = seal["native_block"]
        tx, = block["body"]["transactions"]
        body = tx["body"]
        data = body["payload"]
        action = data["action"] if body["kind"] == "compute" else body["kind"]
        check(action == ACTIONS[index][h - 1] and seal["format"] == SUSTAINED_SEAL_FORMAT, "wrong action")
        if body["kind"] in ("admit_capability", "replace_governor"):
            people = ORIGINAL if h < 10 else CURRENT
            check(set(tx["approvals"]) == set(people), "wrong governor quorum")
            if body["kind"] == "admit_capability":
                wanted = proposal(parent, review.COMPONENT if index else EDGES[h], revision)
                if h == 11:
                    wanted = review.bind(parent, wanted, CURRENT)
                    alternative = cases["different_quorum"]["item"]
                    check(alternative["body"] == body and set(alternative["approvals"]) != set(CURRENT)
                          and rejected["different_quorum"] == "actual approvals differ from the reviewed governor set"
                          and rejected["obsolete_review"] == "approval-set review requires named governors",
                          "unproven successor enforcement")
                check(data == wanted, "wrong successor")
                for algorithm in SUITES:
                    broken = deepcopy(seal)
                    cert = broken["native_block"]["certificate"]
                    del cert[sorted(cert)[0]][algorithm]
                    rejected[f"{index}-{h}-missing-{algorithm}"] = refused(lambda: verify_certified(parent, broken))
        current = verify_certified(parent, seal, witness_keys=() if index else keys)
        chains[index] = current
        state = current.state
        checkpoint_sync._validate_state(initial[index], state, h)
        accounts = state["accounts"]
        prior = parent.state["accounts"]
        check(set(accounts) == set(prior) and all(a["policy"] == prior[k]["policy"]
              and a["compute_id"] == prior[k]["compute_id"] for k, a in accounts.items()), "lost ownership")
        movements = {k: a["balance"] - prior[k]["balance"] for k, a in accounts.items()
                     if a["balance"] != prior[k]["balance"]}
        check(movements == DELTAS[index].get(h, {}), f"wrong net movement at {index}/{h}")
        for key, case in cases.items():
            if case["index"] == index and case["before"] == pins(current):
                error = refused(lambda: certified_time.preview_at_head(current, [case["item"]]))
                check(case["reason"] == error, "different refusal " + key)
                rejected[key] = error
        amounts = federation.reconcile(chains, allocation)
        obs = observers["states"][i]
        check(obs["domain"] == index and obs["heads"] == list(map(pins, chains)) and obs["amounts"] == amounts
              and set(obs["sources"]) == set(geneses[index]["validators"])
              and "local-quorum" in obs["sources"].values(), "inconsistent observations")
        check(amounts["in_transit"] == ([0]*6 + [28]*9 + [11]*3 + [0, 7, 0, 0, 0])[i], "transit mismatch")
        history_rows.append(dict(domain=index, height=h, tip=current.tip, action=action, balances=movements, **amounts))
        if index:
            if h > 1:
                route = routes[h-2]
                check(data == route, "decision on a different source history")
                decisions.append(dict(entitlement=route["entitlement"], receipt=federation.receipt(current, block)))
            continue
        blocks.append(block)
        if h in (7, 17):
            for j in range(2 if h == 7 else 1):
                routes.append(dict(entitlement=federation.entitlement(body, j), output=j,
                                   receipt=federation.receipt(current, block)))
            if h == 7:
                check(before["heads"] == list(map(pins, chains)) and before["intents"] ==
                      [digest("held-intent", x) for x in (payout, payment["packet"], *routes)], "changed intentions")
                held = state[federation.FIELD]
        if h in (8, 10):
            check_cut(observers["faults"][(h-8)//2], parent, current, block)
        if 8 <= h <= 14:
            check(state[federation.FIELD] == held, "changed open reservations")
        if h >= 9:
            check(state["retired_governors"] == ["governor-0"] and "governor-4" in state["governors"],
                  "governor fence")
        if h in (15, 16, 18):
            check(data == decisions[{15: 0, 16: 1, 18: 2}[h]], "closure on a different destination history")
        rights = state["compute"]["jobs"]
        if h == 6:
            installed_contract = state["compute"]["contracts"]["1"]
        if h >= 7:
            check(state["compute"]["contracts"]["1"] == installed_contract, "existing contract changed")
        if h == 5:
            original = current
            check(amounts["application_escrow"] == 30 and rights["verification-0"]["status"] == "accepted"
                  and rights["verification-1"]["status"] == "open", "missing Job rights")
        if 5 <= h <= 11:
            check(rights == original.state["compute"]["jobs"], "changed Job terms")
            certified_time.preview_at_head(current, [payout])
            check(delayed.reconcile(original, current, payment, ancestor_tip=original.tip)["status"]
                  == "eligible-to-forward", "changed payment")
        if h == 12:
            check(tx == payout, "substituted payout")
        if h == 13:
            check(tx == payment["packet"], "substituted payment")
            inclusion = (current, block, current.tip)
        if h == 19:
            check(cases["premature_runtime"]["item"]["body"]["payload"] == data and
                  rejected["premature_runtime"] == "Wasm execution requires its active governed implementation" and
                  data["input"]["runtime"] == wasm_memory.COMPONENT and
                  state["compute"]["receipts"][sha256(canonical(tx)).hexdigest()]["status"] == "committed",
                  "new runtime unavailable")
        if h in CHECKPOINTS:
            path = root / f"verified-{h}.jsonl"
            archive.write_archive(path, geneses[0], blocks, crypto=backend)
            statement = read(f"checkpoint-{h}")
            now = statement["statement"]["issued_at"]
            if h == 5:
                anchor = history_renewal.bootstrap(trust, path, witness, policy, statement, at_unix=now, minimum_height=h)
            else:
                anchor = history_renewal.advance(trust, path, statement, at_unix=now, minimum_height=h)
            check(anchor["anchor"]["block_id"] == current.tip
                  and anchor["anchor"]["state_root"] == current.state_commitment(), "wallet mismatch")
            anchors.append(anchor["anchor"])
    check(end["heads"] == list(map(pins, chains)) and REFUSALS <= rejected.keys(), "terminal mismatch")
    check(amounts["application_escrow"] == 0 and amounts["entitlements"] ==
          dict(settled=2, refunded=1, cancelled=0, claimed=0, pending=0) and
          rights["verification-0"]["status"] == "settled" and rights["verification-1"]["status"] == "refunded",
          "unresolved obligations")
    check(history_renewal.audit(trust, path, policy, required_anchors=anchors)["verified"], "wallet history")
    returning = root / "returning"
    history_renewal.bootstrap(returning, root / "verified-5.jsonl", witness, policy, read("checkpoint-5"),
                              at_unix=read("checkpoint-5")["statement"]["issued_at"], minimum_height=5)
    result = history_renewal.advance(returning, path, read("checkpoint-19"), at_unix=now, minimum_height=19)
    check(result["anchor"] == anchors[-1] and history_renewal.audit(
        returning, path, policy, required_anchors=[anchors[0], anchors[-1]])["verified"], "offline wallet mismatch")
    rejected["rollback"] = refused(lambda: history_renewal.advance(
        returning, root / "verified-5.jsonl", read("checkpoint-5"), at_unix=now))
    for i, chain in enumerate(chains):
        cold = native_history.NativeHistory(geneses[i], chain.chain_id, readers[i], witness_keys=() if i else keys)
        native_history.restore(cold, chain.height, chain.tip, root / f"cold-{i}")
    confirmed = delayed.reconcile(original, chains[0], payment, ancestor_tip=original.tip, inclusion=inclusion)
    return dict(source=revision, heads=end["heads"], history=history_rows, refusals=rejected,
                returning_wallet=[5, 19], payment=confirmed, live_witness=False, independent_acceptance=False,
                scope="Single-host TEST. Process observations require independent witnessing.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("before")
    parser.add_argument("terminal")
    parser.add_argument("revision")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp, patch.object(crypto.OpenSSLCrypto, "sign", side_effect=AssertionError):
        print(json.dumps(verify(args.folder, args.before, args.terminal, args.revision, Path(tmp)),
                         sort_keys=True, indent=2))
