"""Recover a valueless native issuer's spending policy and settle its existing funded Job."""

from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from copy import deepcopy
from pathlib import Path

from cryptogenesis import custody, ledger, sdk, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.node import Store
from cryptogenesis.submission import transaction_id
from sovereign_compute import economic_delegation as mandates, native_sdk
from . import mission_composition_gate as composition, public_commerce as stock
from .native_history import NativeHistory, restore, seal_reader
from .sovereign_contract_closeout import PAID, SOURCE, plan as closeout_plan
from .unified_network import StandardCrypto


ACTORS = (
    (stock.BUYER, mandates.GRANT), (stock.BUYER, mandates.GRANT), (stock.BUYER, "set_recovery"),
    (stock.PROCUREMENT, mandates.ACT), (stock.BUYER, mandates.REVOKE), (stock.PROVIDER, "job_submit"),
    (stock.CHECKER, "job_review"), (stock.BUYER, "recover"), (stock.BUYER, mandates.REVOKE),
    (stock.BUYER, "job_accept"), (stock.BUYER, "job_settle"),
)
REASONS = {
    "missing-recovery-family": "insufficient distinct active signature families",
    "missing-replacement-possession": "every new key",
    "old-envelope": "stale account nonce or policy version",
    "old-spending-keys": "invalid cryptographic signature",
    "consumed-recovery": "stale account nonce or policy version",
    "repeat-settlement": "Job escrow already resolved",
}


def plan():
    return {"source": SOURCE, "closeout_parent": "f3cc0f2fd923614f6eee998872929147099fb8a1",
            "job": closeout_plan()["job"], "issuer": stock.BUYER, "worker": stock.PROVIDER,
            "escrow_test": 10, "expected_policy_versions": [1, 2],
            "role_order": [list(step) for step in ACTORS], "refusals": REASONS, "financial_authority": False}


def offline(chain, kind, keys, possession):
    version = chain.state["accounts"][stock.BUYER]["policy"]["version"] + int(kind == "recover")
    request = custody.prepare_request(chain, kind, stock.BUYER, {"policy": ledger.make_policy(possession.values(), version=version)})
    approved = custody.inspect_request(chain, request)["request_id"]
    body = request["transaction"]
    fragments = []
    for purpose, material, message in (("authorize", keys, ledger.tx_message(body)),
                                       ("proof", possession, ledger.proof_message(body))):
        for algorithm, key in material.items():
            fragment = {"schema": custody.FRAGMENT_SCHEMA, "request_id": approved, "purpose": purpose,
                        "algorithm": algorithm, "signature": chain.crypto.sign(key, message)}
            fragment["receipt"] = chain.crypto.sign(key, custody._receipt_message(fragment))
            fragments.append(fragment)
    packet = {"request": request, "approved": approved, "fragments": fragments}
    return packet, reassemble(chain, packet)


def reassemble(chain, packet):
    return custody.combine_fragments(chain, packet["request"], packet["approved"], packet["fragments"])


def compute_envelope(chain, actor, keys, action, inputs):
    body = chain.transaction("compute", actor, {"action": action, "input": inputs})
    return ledger.envelope(body, wallet.sign_message(chain.crypto, keys, ledger.tx_message(body)))


def refuse(chain, action, reason):
    original = stock.pins(chain)
    try:
        action()
    except ledger.LedgerError as error:
        if reason not in str(error) or stock.pins(chain) != original:
            raise ValueError("refusal differs from the expected invariant or changed state") from error
    else:
        raise ValueError(f"expected refusal: {reason}")


def check_controls(chain, controls, stage):
    expected = {"funded": {"missing-recovery-family", "missing-replacement-possession"},
                "recovered": {"old-envelope", "old-spending-keys", "consumed-recovery"},
                "settled": {"repeat-settlement"}}[stage]
    if set(controls) != expected:
        raise ValueError("control roster differs from the frozen recovery plan")
    for name, packet in controls.items():
        refuse(chain, lambda: chain.prepare_block([packet]), REASONS[name])


def proofs(chain, grants):
    return {"job": native_sdk.record_proof(chain, "jobs", PAID), "balance": sdk.balance_proof(chain, stock.BUYER),
            "grants": {name: native_sdk.record_proof(chain, "grants", name) for name in grants}}


def write_seals(directory, seals, first=1):
    for number, seal in enumerate(seals, first):
        wallet.write_json(directory / "seals" / f"{number:08d}.json", seal)


def run(directory):
    directory.mkdir(mode=0o700, parents=True)
    basis = plan()
    wallet.write_json(directory / "plan.json", basis)
    _, _, keys, net, leaves, requests = composition.material([
        (basis["job"]["spec"], digest("recovery-input", stock.sample_work()[0]), "stock-count"),
        (stock.successor_report()[0], digest("recovery-spare", stock.sample_work()[0]), "recount-queue"),
    ])
    grants = [leaf["grant"] for leaf in leaves]
    first = net.ledger
    genesis = first.genesis
    recovery = wallet.new_keys(first.crypto, ledger.PQ_ONLY_ALGORITHMS)
    successor = wallet.new_keys(first.crypto, ledger.PQ_ONLY_ALGORITHMS)
    pins = {"before_enrollment": stock.pins(first)}
    enrolled, credential = offline(first, "set_recovery", keys[stock.BUYER], recovery)
    net.include(credential)
    stock.include(net, keys, mandates.act(net.ledger, stock.PROCUREMENT, grants[0], requests[0]))
    stock.include(net, keys, mandates.revoke(net.ledger, stock.BUYER, grants[0]))
    reviewed = basis["job"]
    stock.include(net, keys, native_sdk.proposal(net.ledger, stock.PROVIDER, "job_submit",
                  {key: reviewed[key] for key in ("job", "spec", "evidence")}))
    stock.include(net, keys, native_sdk.proposal(net.ledger, stock.CHECKER, "job_review", {**reviewed, "approve": True}))

    funded = net.ledger
    pins["funded"] = stock.pins(funded)
    old_spending = keys[stock.BUYER]
    stale = compute_envelope(funded, stock.BUYER, old_spending, "job_accept", reviewed)
    funded.prepare_block([stale])
    mandates.act(funded, stock.ALTERNATE, grants[1], requests[1])
    recovery_request, replacement = offline(funded, "recover", recovery, successor)
    controls = {"funded": {}}
    for label, field in [("missing-recovery-family", "signatures"), ("missing-replacement-possession", "proof")]:
        incomplete = deepcopy(replacement)
        incomplete[field].pop(next(iter(incomplete[field])))
        controls["funded"][label] = incomplete
    check_controls(funded, controls["funded"], "funded")
    net.include(replacement)
    pins["recovered"] = stock.pins(net.ledger)
    write_seals(directory, net.seals)
    wallet.write_json(directory / "genesis.json", genesis)

    # Resume from independently replayed signed bytes with no producer ledger or journal state.
    with closing(NativeHistory(genesis, first.chain_id, seal_reader(directory / "seals"), retain_blocks=False)) as replay:
        net.ledger, _ = replay.advance(pins["recovered"]["height"], pins["recovered"]["tip"])
    ready = net.ledger
    controls["recovered"] = {"old-envelope": stale, "consumed-recovery": replacement,
                              "old-spending-keys": compute_envelope(ready, stock.BUYER, old_spending, "job_accept", reviewed)}
    check_controls(ready, controls["recovered"], "recovered")
    refuse(ready, lambda: mandates.act(ready, stock.ALTERNATE, grants[1], requests[1]), "authority expired after credential change")
    keys[stock.BUYER] = successor
    stock.include(net, keys, mandates.revoke(net.ledger, stock.BUYER, grants[1]))
    stock.include(net, keys, native_sdk.proposal(net.ledger, stock.BUYER, "job_accept", reviewed))
    stock.include(net, keys, native_sdk.proposal(net.ledger, stock.BUYER, "job_settle", {"job": PAID}))
    closed = net.ledger
    controls["settled"] = {"repeat-settlement": compute_envelope(closed, stock.BUYER, successor, "job_settle", {"job": PAID})}
    check_controls(closed, controls["settled"], "settled")
    pins["settled"] = stock.pins(closed)
    recovered_height = pins["recovered"]["height"]
    write_seals(directory, net.seals[recovered_height:], recovered_height + 1)
    wallet.write_json(directory / "authority.json", {"enrollment": enrolled, "recovery": recovery_request, "grants": grants,
                      "unused_quote": requests[1], "proofs": {stage: proofs(chain, grants) for stage, chain in
                         [("funded", funded), ("recovered", ready), ("settled", closed)]}, "controls": controls})
    return pins


def check_funding_proofs(chain, exported, grants):
    pin = stock.pins(chain)
    job = native_sdk.verify_record_proof(exported["job"], pin["root"], "jobs", PAID)
    records = [native_sdk.verify_record_proof(exported["grants"][name], pin["root"], "grants", name) for name in grants]
    balance = sdk.verify_balance_proof(exported["balance"], chain_id=pin["chain_id"], height=pin["height"],
                                      tip=pin["tip"], state_root=pin["root"], account=stock.BUYER)
    state = chain.state
    if (job != state["compute"]["jobs"][PAID] or int(balance) != state["accounts"][stock.BUYER]["balance"]
            or records != [state["compute"]["grants"][name] for name in grants]):
        raise ValueError("issuer or obligation proof differs from its certified state")
    return job, records


def account_transition(before, after):
    original, recovered = (chain.state["accounts"][stock.BUYER] for chain in (before, after))
    if (not original.get("recovery") or "recovery" in recovered
            or (original["policy"]["version"], recovered["policy"]["version"]) != (1, 2)
            or original["policy"]["threshold"] != recovered["policy"]["threshold"]
            or set(original["policy"]["keys"].values()) & set(recovered["policy"]["keys"].values())
            or recovered["nonce"] != original["nonce"] + 1
            or original["compute_id"] != recovered["compute_id"] or original["balance"] != recovered["balance"]):
        raise ValueError("recovery changed the issuer, reset the nonce, moved funds or kept previous spending authority")
    return {"issuer": stock.BUYER, "compute_id": original["compute_id"], "policy_versions": [1, 2],
            "nonce_before": original["nonce"], "nonce_after_recovery": recovered["nonce"], "recovery_consumed": True}


def verify(directory, pins):
    basis = plan()
    if wallet.read_json(directory / "plan.json") != basis:
        raise ValueError("the archived request differs from the frozen recovery plan")
    exported = wallet.read_json(directory / "authority.json")
    genesis = wallet.read_json(directory / "genesis.json")
    read = seal_reader(directory / "seals")
    with closing(NativeHistory(genesis, pins["settled"]["chain_id"], read, retain_blocks=False)) as history:
        def at(stage):
            pin = pins[stage]
            chain, _ = history.advance(pin["height"], pin["tip"])
            if stock.pins(chain) != pin:
                raise ValueError("certified history differs from the pinned checkpoint")
            return chain

        def verify_request(chain, phase):
            envelope, = read(chain.height + 1)["native_block"]["body"]["transactions"]
            if reassemble(chain, exported[phase]) != envelope:
                raise ValueError("certified credential operation differs from the reviewed fragment assembly")

        supply = sdk.native_supply(history.ledger)["total"]
        verify_request(at("before_enrollment"), "enrollment")
        funded = at("funded")
        verify_request(funded, "recovery")
        check_controls(funded, exported["controls"]["funded"], "funded")
        funded.prepare_block([exported["controls"]["recovered"]["old-envelope"]])
        grants = exported["grants"]
        mandates.act(funded, stock.ALTERNATE, grants[1], exported["unused_quote"])
        original, previous = check_funding_proofs(funded, exported["proofs"]["funded"], grants)
        recovered = at("recovered")
        certified_recovery, = history.blocks[funded.height]["body"]["transactions"]
        recovered_controls = exported["controls"]["recovered"]
        if canonical(recovered_controls.get("consumed-recovery")) != canonical(certified_recovery):
            raise ValueError("recovery replay control differs from the authenticated recovery envelope")
        check_controls(recovered, recovered_controls, "recovered")
        refuse(recovered, lambda: mandates.act(recovered, stock.ALTERNATE, grants[1], exported["unused_quote"]),
               "authority expired after credential change")
        refuse(recovered, lambda: native_sdk.verify_record_proof(exported["proofs"]["funded"]["job"],
               pins["recovered"]["root"], "jobs", PAID), "does not match the verified state root")
        preserved, current = check_funding_proofs(recovered, exported["proofs"]["recovered"], grants)
        if (preserved != original or current != previous or preserved["status"] != "approved"
                or preserved["escrow"] != basis["escrow_test"] or preserved["sponsor"] != stock.BUYER
                or preserved["worker"] != stock.PROVIDER or preserved["reviewer"] != stock.CHECKER
                or not current[0]["revoked"] or current[1]["revoked"] or current[1]["uses"]):
            raise ValueError("recovery changed funded terms, issuance, revocation or unused delegation")
        issuer = account_transition(funded, recovered)
        terminal = at("settled")
        check_controls(terminal, exported["controls"]["settled"], "settled")
        settled, final_grants = check_funding_proofs(terminal, exported["proofs"]["settled"], grants)
        terms = {key: basis["job"][key] for key in ("spec", "evidence", "verdict")}
        if (settled != {**original, **terms, "status": "settled", "escrow": 0, "reason": "accepted"}
                or final_grants[0] != previous[0] or not final_grants[1]["revoked"] or final_grants[1]["uses"]):
            raise ValueError("new holder failed to release the exact escrow and revoke the remaining stale authority")
        state = terminal.state
        fees = Counter()
        nonce = genesis["accounts"][stock.BUYER].get("nonce", 0)
        for block, (actor, action) in zip(history.blocks, ACTORS, strict=True):
            envelope, = block["body"]["transactions"]
            body = envelope["body"]
            actual = body["payload"]["action"] if body["kind"] == "compute" else body["kind"]
            if (body["actor"], actual) != (actor, action) or set(envelope["signatures"]) != set(ledger.PQ_ONLY_ALGORITHMS):
                raise ValueError("certified actor or authorization suite differs from the frozen roles")
            if actor == stock.BUYER:
                if body["nonce"] != nonce or body["policy_version"] != (2 if block["body"]["height"] > recovered.height else 1):
                    raise ValueError("issuer nonce sequence or signature policy changed unexpectedly")
                nonce += 1
            if body["kind"] == "compute":
                receipt = state["compute"]["receipts"][transaction_id(envelope)]
                if (receipt["action"], receipt["status"], receipt["height"]) != (action, "committed", block["body"]["height"]):
                    raise ValueError("certified application receipt differs from the committed operation")
                fees[actor] += receipt["fee"]
        balances = {name: record["balance"] - fees[name] for name, record in genesis["accounts"].items()}
        balances[stock.BUYER] -= basis["escrow_test"]
        balances[stock.PROVIDER] += basis["escrow_test"]
        balances[genesis["native_fees"]["collector"]] += fees.total()
        terminal_supply = sdk.native_supply(terminal)
        if (balances != {name: record["balance"] for name, record in state["accounts"].items()}
                or terminal_supply["total"] != supply or terminal_supply["job_escrow"] != "0"
                or state["accounts"][stock.BUYER]["nonce"] != nonce):
            raise ValueError("exact settlement, fee or sovereign supply reconciliation failed")
    return {"decision": "PASS", "source": SOURCE, "pins": pins, "issuer": {**issuer, "terminal_nonce": nonce},
            "paid_test": basis["escrow_test"], "escrow_test": settled["escrow"], "fees_test": dict(fees),
            "supply_test": int(supply), "scope_revocations": grants, "frozen_native_transactions": len(ACTORS),
            "signed_refusals": len(REASONS), "historical_state_proof_reverified": True,
            "old_state_proof_refused_at_new_root": True, "unused_scope_refused_after_policy_recovery": True}


def restore_observer(directory, pins, destination):
    pin = pins["settled"]
    genesis = wallet.read_json(directory / "genesis.json")
    read = seal_reader(directory / "seals")
    if read(pin["height"])["native_block"]["body"]["state_root"] != pin["root"]:
        raise ValueError("restoration differs from the independently retained checkpoint")
    with closing(NativeHistory(genesis, pin["chain_id"], read, retain_blocks=False)) as history:
        restore(history, pin["height"], pin["tip"], destination)
    with closing(Store(destination, genesis, crypto=StandardCrypto())) as observer:
        if stock.pins(observer.ledger) != pin or observer._pinned_validator is not None:
            raise ValueError("reopened observer differs from the required keyless checkpoint")
    wallet.write_json(destination.parent / f"{destination.name}-receipt.json", {"decision": "PASS", "checkpoint": pin, "keyless": True})


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "verify", "restore"))
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.command == "run":
        wallet.write_json(args.pins, run(args.history))
    else:
        if args.output is None:
            parser.error("verify and restore require --output")
        pins = wallet.read_json(args.pins)
        if args.command == "verify":
            wallet.write_json(args.output, verify(args.history, pins))
        else:
            restore_observer(args.history, pins, args.output)


if __name__ == "__main__":
    main()
