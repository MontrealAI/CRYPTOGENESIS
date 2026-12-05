"""Sign and independently reconstruct a two-delegate, two-level procurement mission using valueless units."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import sdk, wallet
from cryptogenesis.codec import digest
from cryptogenesis.ledger import block_id
from . import public_commerce as stock
from .native_history import NativeHistory, seal_reader
from .unified_rules import StandardNativeLedger
from .wallet_journey import SealingFixture
from sovereign_compute import agent, economic_delegation as mandates, mission_tree as missions, service_order


def material(specifications=None):
    crypto, seats, keys, genesis = stock.genesis_material()
    net = SealingFixture(StandardNativeLedger(genesis, crypto), seats, keys)
    leaves, requests = [], []
    for i, delegate in enumerate((stock.PROCUREMENT, stock.ALTERNATE)):
        job = "delivery-" + str(i)
        spec, inputs, service = ((digest("tree-spec", i), digest("inputs", i), "inspect")
                                 if specifications is None else specifications[i])
        scope = {"kind": "hire", "jobs": [job], "spec": spec, "input_commitment": inputs,
                 "service": service, "providers": [stock.PROVIDER], "reviewer": stock.CHECKER,
                 "arbiter": stock.ARBITER, "until": 65}
        grant = stock.grant(net, keys, stock.BUYER, delegate, job, scope, 40, 80, 60,
                            max_uses=1, stage_size=1, stage_limit=40)
        leaves.append({"purpose": digest("deliverable", i), "budget": 80, "grant": grant,
                           "scope": missions.scope_id(scope)})
        offer = {"schema": service_order.OFFER, "chain": net.ledger.chain_id, "provider": stock.PROVIDER,
                 "buyer": stock.BUYER, "job": job, "service": service, "spec": scope["spec"],
                 "input_commitment": scope["input_commitment"], "amount": 10+i, "expires": 45}
        signatures = wallet.sign_message(crypto, keys[stock.PROVIDER], service_order.message("offer-v1", offer))
        requests.append({"quote": {"offer": offer, "signatures": signatures}})
    return genesis, seats, keys, net, leaves, requests



def branch(name, children):
    return {"purpose": digest("objective", name), "budget": sum(c["budget"] for c in children),
            "children": [{"node": missions.node_id(c), "budget": c["budget"]} for c in children]}


def observe_all(journal, history, identity, packet):
    for node in (packet["subgoal"], *packet["leaves"], packet["subgoal"], packet["root_node"]):
        result = missions.observe(journal, history, identity, node)
    return result


def run(directory):
    directory.mkdir(mode=0o700, parents=True)
    genesis, _, keys, net, leaves, requests = material()
    history = NativeHistory(genesis, net.ledger.chain_id, lambda h: net.seals[h-1], retain_blocks=False)
    prior = stock.pins(net.ledger)
    history.advance(prior["height"], prior["tip"])
    subgoal = branch("sub", [leaves[1]])
    root = branch("root", [leaves[0], subgoal])
    charter = missions.prepare(net.ledger, stock.BUYER, "measurements", root["purpose"], root, root["budget"], 60)
    signatures = wallet.sign_message(net.ledger.crypto, keys[stock.BUYER], missions.message(charter))
    packet = {"statement": charter, "signatures": signatures, "root_node": root, "subgoal": subgoal,
              "leaves": leaves, "requests": requests}
    with TemporaryDirectory() as tmp, agent.Journal(tmp, net.ledger.chain_id) as journal:
        identity = missions.enroll(journal, history, charter, signatures, root)["mission"]
        for leaf, request in zip(leaves, requests, strict=True):
            status = observe_all(journal, history, identity, packet)
            if status["status"] != "active":
                raise ValueError("authorized procurement did not open")
            proposal = missions.advance(journal, history, identity, missions.node_id(leaf), request)
            stock.include(net, keys, proposal)
            history.advance(net.ledger.height, net.ledger.tip)
        complete = stock.pins(net.ledger)
        stock.include(net, keys, mandates.revoke(net.ledger, stock.BUYER, leaves[0]["grant"]))
    for i, seal in enumerate(net.seals, 1):
        wallet.write_json(directory/"seals"/f"{i:08d}.json", seal)
    wallet.write_json(directory/"genesis.json", genesis)
    wallet.write_json(directory/"mission.json", packet)
    return {"enrolled": prior, "completed": complete, "revoked": stock.pins(net.ledger)}


def verify(directory, pins):
    packet = wallet.read_json(directory/"mission.json")
    history = NativeHistory(wallet.read_json(directory/"genesis.json"), pins["enrolled"]["chain_id"],
                            seal_reader(directory/"seals"), retain_blocks=False)
    def at(pin):
        chain, _ = history.advance(pin["height"], pin["tip"])
        if stock.pins(chain) != pin:
            raise ValueError("native replay differs from the separately retained mission pins")
        return chain
    chain = at(pins["enrolled"])
    opening_supply = sdk.native_supply(chain)["total"]
    with TemporaryDirectory() as tmp:
        with agent.Journal(tmp, chain.chain_id) as journal:
            identity = missions.enroll(journal, history, packet["statement"], packet["signatures"],
                                       packet["root_node"])["mission"]
            opening = observe_all(journal, history, identity, packet)
        for leaf, request in zip(packet["leaves"], packet["requests"], strict=True):
            with agent.Journal(tmp, chain.chain_id) as journal:
                observe_all(journal, history, identity, packet)
                proposal = missions.advance(journal, history, identity, missions.node_id(leaf), request)
            next_height = chain.height + 1
            block = history.read_seal(next_height)["native_block"]
            chain, _ = history.advance(next_height, block_id(block["body"]))
            transactions = block["body"]["transactions"]
            if len(transactions) != 1 or any(transactions[0]["body"][k] != proposal[k] for k in ("actor", "payload")):
                raise ValueError("certified operation differs from the exact authorized leaf")
        at(pins["completed"])
        with agent.Journal(tmp, chain.chain_id) as journal:
            complete = observe_all(journal, history, identity, packet)
        chain = at(pins["revoked"])
        with agent.Journal(tmp, chain.chain_id) as journal:
            final = observe_all(journal, history, identity, packet)
    if (opening["status"], complete["status"], final["status"]) != ("active", "complete", "revoked"):
        raise ValueError("mission authorization and completion did not follow the native grant states")
    reservations = sum(x["budget"] for x in packet["leaves"])
    underlying = [chain._state["compute"]["grants"][x["grant"]] for x in packet["leaves"]]
    if (len({r["agent"] for r in underlying}) != 2 or complete["uses"] != 2
            or final["spent"] != sum(r["spent"] for r in underlying) or final["spent"] > reservations
            or sdk.native_supply(chain)["total"] != opening_supply):
        raise ValueError("aggregate spending, authority or monetary conservation differs")
    return {"profile": missions.SCHEMA, "mission": identity, "pins": pins, "owner": packet["statement"]["owner"],
            "delegates": [r["agent"] for r in underlying], "absolute_reserved_ceiling": reservations,
            "opening": opening, "completed": complete, "after_native_revocation": final,
            "conserved_test_atoms": opening_supply, "external_commercial_receipts": 0}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.run:
        wallet.write_json(args.pins, run(args.history))
    wallet.write_json(args.output, verify(args.history, wallet.read_json(args.pins)))
