"""Certify the economic closeout of a scoped native mission with two delegated orders."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from sovereign_compute import agent, economic_delegation as mandates, mission_tree as missions, native_sdk
from . import mission_composition_gate as composition, public_commerce as stock
from .native_history import NativeHistory, restore, seal_reader


SOURCE = "055de3aea48d240a2f9cda152abfc3b7a31acbed"
PAID, RETURNED = "delivery-0", "delivery-1"
ORDER = [(stock.BUYER, mandates.GRANT)] * 2 + [
    (stock.PROCUREMENT, mandates.ACT), (stock.ALTERNATE, mandates.ACT), (stock.BUYER, mandates.REVOKE),
    (stock.PROVIDER, mandates.GRANT), (stock.OPERATOR, mandates.ACT), (stock.CHECKER, "job_review"),
    (stock.BUYER, "job_accept"), (stock.PROVIDER, "job_settle"), (stock.PROVIDER, "job_cancel"),
]


def plan():
    rows, observed = stock.sample_work()
    evidence = digest("sovereign-closeout-stock-count-v1", observed)
    expected = {"job": PAID, "spec": digest("sovereign-closeout-stock-spec-v1", rows), "evidence": evidence,
                "verdict": digest("sovereign-closeout-stock-verdict-v1", [rows, observed])}
    return {"source": SOURCE, "unit": "TEST", "job": expected, "results": observed,
            "acceptance": {"paid": 10, "refunded": 11, "zero_escrow": True, "phase_order": [list(row) for row in ORDER]},
            "controls": ["invalid cryptographic signature", "named reviewer"],
            "financial_authority": False, "external_commercial_receipts": 0}


def refusal(chain, envelope, reason):
    before = stock.pins(chain)
    try:
        chain.prepare_block([envelope])
    except ledger.LedgerError as error:
        if reason not in str(error) or stock.pins(chain) != before:
            raise ValueError("refusal differs from the frozen authority or certified predecessor") from error
    else:
        raise ValueError("ineligible reviewer passed the native admission control")


def run(directory):
    directory.mkdir(mode=0o700, parents=True)
    basis = plan()
    wallet.write_json(directory / "plan.json", basis)
    rows, _ = stock.sample_work()
    returned_spec, _, _ = stock.successor_report()
    specifications = [(basis["job"]["spec"], digest("closeout-stock-input", rows), "stock-count"),
                      (returned_spec, digest("closeout-recount-input", rows), "recount-queue")]
    genesis, _, keys, net, leaves, requests = composition.material(specifications)
    history = NativeHistory(genesis, net.ledger.chain_id, lambda h: net.seals[h - 1], retain_blocks=False)
    pins = {"enrolled": stock.pins(net.ledger)}
    history.advance(net.ledger.height, net.ledger.tip)
    subgoal = composition.branch("recount", [leaves[1]])
    root = composition.branch("closeout", [leaves[0], subgoal])
    charter = missions.prepare(net.ledger, stock.BUYER, "closeout", root["purpose"], root, root["budget"], 60)
    signatures = wallet.sign_message(net.ledger.crypto, keys[stock.BUYER], missions.message(charter))
    packet = {"statement": charter, "signatures": signatures, "root_node": root, "subgoal": subgoal,
              "leaves": leaves, "requests": requests}
    with TemporaryDirectory() as tmp, agent.Journal(tmp, net.ledger.chain_id) as journal:
        identity = missions.enroll(journal, history, charter, signatures, root)["mission"]
        for leaf, request in zip(leaves, requests, strict=True):
            composition.observe_all(journal, history, identity, packet)
            stock.include(net, keys, missions.advance(journal, history, identity, missions.node_id(leaf), request))
            history.advance(net.ledger.height, net.ledger.tip)
    history.close()
    pins["commissioned"] = stock.pins(net.ledger)
    stock.include(net, keys, mandates.revoke(net.ledger, stock.BUYER, leaves[0]["grant"]))
    submit_grant = stock.grant(net, keys, stock.PROVIDER, stock.OPERATOR, "closeout-submission",
                               {"kind": "submit", "jobs": [PAID], "spec": basis["job"]["spec"]}, 3, 9, 50, max_uses=1)
    stock.include(net, keys, mandates.act(net.ledger, stock.OPERATOR, submit_grant,
                                          {"job": PAID, "evidence": basis["job"]["evidence"]}))
    pins["submitted"] = stock.pins(net.ledger)
    review = {**basis["job"], "approve": True}
    controls = []
    for actor, signer, reason in [(stock.CHECKER, stock.PROCUREMENT, basis["controls"][0]),
                                  (stock.PROCUREMENT, stock.PROCUREMENT, basis["controls"][1])]:
        chain = net.ledger
        proposal = native_sdk.proposal(chain, actor, "job_review", review)
        body = chain.transaction("compute", actor, proposal["payload"])
        envelope = ledger.envelope(body, wallet.sign_message(chain.crypto, keys[signer], ledger.tx_message(body)))
        refusal(chain, envelope, reason)
        controls.append(envelope)

    for actor, action, inputs in [(stock.CHECKER, "job_review", review), (stock.BUYER, "job_accept", basis["job"]),
                                  (stock.PROVIDER, "job_settle", {"job": PAID}),
                                  (stock.PROVIDER, "job_cancel", {"job": RETURNED})]:
        stock.include(net, keys, native_sdk.proposal(net.ledger, actor, action, inputs))
    pins["closed"] = stock.pins(net.ledger)
    wallet.write_json(directory / "genesis.json", genesis)
    wallet.write_json(directory / "mission.json", packet)
    wallet.write_json(directory / "controls.json", controls)
    for height, seal in enumerate(net.seals, 1):
        wallet.write_json(directory / "seals" / f"{height:08d}.json", seal)
    return pins


def closeout(chain, basis):
    jobs = chain.state["compute"]["jobs"]
    paid, refunded = jobs[PAID], jobs[RETURNED]
    expected = basis["job"]
    if (paid["status"] != "settled" or paid["reason"] != "accepted" or refunded["status"] != "refunded"
            or refunded["reason"] != "worker-cancelled" or paid["escrow"] or refunded["escrow"]
            or any(paid[key] != expected[key] for key in ("spec", "evidence", "verdict"))
            or any(job["sponsor"] != stock.BUYER or job["worker"] != stock.PROVIDER or job["reviewer"] != stock.CHECKER
                   or job["arbiter"] != stock.ARBITER for job in (paid, refunded))
            or (paid["amount"], refunded["amount"]) != (basis["acceptance"]["paid"], basis["acceptance"]["refunded"])):
        raise ValueError("native Jobs lack the exact payable and refunded terminal outcomes")
    return {"paid_test": paid["amount"], "refunded_test": refunded["amount"], "terminal_escrow_test": 0}


def verify(directory, pins):
    basis = plan()
    if wallet.read_json(directory / "plan.json") != basis:
        raise ValueError("retained plan differs from the frozen workload")
    genesis = wallet.read_json(directory / "genesis.json")
    packet = wallet.read_json(directory / "mission.json")
    read = seal_reader(directory / "seals")
    history = NativeHistory(genesis, pins["closed"]["chain_id"], read, retain_blocks=False)

    def at(stage):
        pin = pins[stage]
        chain, _ = history.advance(pin["height"], pin["tip"])
        if stock.pins(chain) != pin:
            raise ValueError("restoration differs from the independently retained checkpoint")
        return chain

    balances = {identity: info["balance"] for identity, info in genesis["accounts"].items()}
    supply = sdk.native_supply(history.ledger)["total"]
    try:
        at("enrolled")
        with TemporaryDirectory() as tmp, agent.Journal(tmp, history.ledger.chain_id) as journal:
            identity = missions.enroll(journal, history, packet["statement"], packet["signatures"], packet["root_node"])["mission"]
            for offset, (leaf, request) in enumerate(zip(packet["leaves"], packet["requests"], strict=True), 1):
                composition.observe_all(journal, history, identity, packet)
                proposal = missions.advance(journal, history, identity, missions.node_id(leaf), request)
                expected_height = pins["enrolled"]["height"] + offset
                block = read(expected_height)["native_block"]
                actual, = block["body"]["transactions"]
                if any(actual["body"][field] != proposal[field] for field in ("actor", "payload")):
                    raise ValueError("certified procurement differs from the authorized leaf")
                history.advance(expected_height, ledger.block_id(block["body"]))
            committed = at("commissioned")
            evaluated = composition.observe_all(journal, history, identity, packet)
        open_principal = sum(committed.state["compute"]["jobs"][job]["escrow"] for job in (PAID, RETURNED))
        if evaluated["status"] != "complete" or evaluated["uses"] != 2 or open_principal != 21:
            raise ValueError("procurement completion must bind two committed but still funded Jobs")
        try:
            closeout(committed, basis)
        except ValueError:
            pass
        else:
            raise ValueError("the closeout gate accepted a completed procurement with open escrow")
        submitted = at("submitted")
        submitted_compute = submitted.state["compute"]
        if (not submitted_compute["grants"][packet["leaves"][0]["grant"]]["revoked"]
                or submitted_compute["jobs"][PAID]["status"] != "submitted"
                or submitted_compute["jobs"][PAID]["escrow"] != basis["acceptance"]["paid"]):
            raise ValueError("revocation changed an existing escrow or its authorized delivery")
        controls = wallet.read_json(directory / "controls.json")
        for envelope, reason in zip(controls, basis["controls"], strict=True):
            refusal(submitted, envelope, reason)
        final = at("closed")
        economic = closeout(final, basis)
        final_state = final.state
        collector = genesis["native_fees"]["collector"]
        fees = Counter()
        transactions = []
        for block, (actor, action) in zip(history.blocks, ORDER, strict=True):
            envelope, = block["body"]["transactions"]
            body, identity = envelope["body"], transaction_id(envelope)
            receipt = final_state["compute"]["receipts"][identity]
            if (body["actor"], receipt["action"], receipt["status"], receipt["height"]) != (
                    actor, action, "committed", block["body"]["height"]) or set(envelope["signatures"]) != set(ledger.PQ_ONLY_ALGORITHMS):
                raise ValueError("certified actor, action or signature suite differs from the frozen role separation")
            fees[actor] += receipt["fee"]
            transactions.append({"id": identity, "height": receipt["height"], "actor": actor, "action": action, "fee": receipt["fee"]})
        for payer, atoms in fees.items():
            balances[payer] -= atoms
            balances[collector] += atoms
        balances[stock.BUYER] -= economic["paid_test"]
        balances[stock.PROVIDER] += economic["paid_test"]
        if ({name: info["balance"] for name, info in final_state["accounts"].items()} != balances
                or sdk.native_supply(final)["total"] != supply):
            raise ValueError("actor-paid fees, refund, payout or supply fail exact reconciliation")
    finally:
        history.close()
    return {"decision": "PASS", "source": SOURCE, "pins": pins, "procurement": evaluated,
            "procurement_open_principal_test": open_principal, "economic_closeout": economic,
            "fees_test": dict(fees), "certified_transactions": transactions,
            "terminal_supply_test": int(supply), "authority_controls_refused": len(controls),
            "premature_closeout_refused": True, "procurement_revocation_preserved_funded_job": True,
            "distinct_roles": sorted({actor for actor, _ in ORDER}), "external_commercial_receipts": 0}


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
        if args.command == "restore":
            pin = pins["closed"]
            read = seal_reader(args.history / "seals")
            if read(pin["height"])["native_block"]["body"]["state_root"] != pin["root"]:
                raise ValueError("restoration differs from the independently retained checkpoint")
            history = NativeHistory(wallet.read_json(args.history / "genesis.json"), pin["chain_id"], read,
                                    retain_blocks=False)
            try:
                restore(history, pin["height"], pin["tip"], args.output)
            finally:
                history.close()
        else:
            wallet.write_json(args.output, verify(args.history, pins))


if __name__ == "__main__":
    main()
