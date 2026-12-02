"""Deploy, use, and independently replay a native valueless open collection."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis import archive, economics, ledger, wallet
from cryptogenesis.codec import canonical, digest
from qualification.omega_commerce_gate import committee
from sovereign_compute import native, omega_campaign, open_collections as collection, proof_bundle
from sovereign_compute.batch_campaign import material

OWNER, AGENT, BUYER = "sponsor-0", "worker-0", "worker-1"
LOT = 2**53 + 1


def verify(directory, pins):
    chain = proof_bundle.load_history(directory, pins)
    catalogue = wallet.read_json(directory / "catalogue.json")
    views = [collection.inspect(chain, 1, asset, holder, document=catalogue, delegate=AGENT)
             for asset, holder in ((1, OWNER), (1, BUYER), (2, OWNER), (3, BUYER))]
    observed = [(v["balance"], v["live"], v["allowance"]) for v in views]
    expected = [(str(LOT-7), str(LOT-2), "0"), ("5", str(LOT-2), "0"), ("0", "0", "0"), ("0", "0", "0")]
    if observed != expected or [v["issued"] for v in views] != [str(LOT), str(LOT), "1", "1"]:
        raise ValueError("certified open collection differs from the frozen acceptance")
    money = economics.report(directory / "ledger.jsonl", chain_id=chain.chain_id, start_tip=chain.chain_id, end_tip=chain.tip)
    original = sum(v["balance"] for v in chain.genesis["accounts"].values())
    accounts = sum(v["balance"] for v in chain.state["accounts"].values())
    if (accounts + native.locked_supply(chain.state) != original or
        money["fees_base_units"]["total"] != money["fees_base_units"]["compute"] or
        sum(int(v) for v in money["fee_credits_base_units"].values()) != int(money["fees_base_units"]["total"]) or
        money["collector"]["net_non_fee_flows_base_units"] != "0"):
        raise ValueError("native supply or replayed fee distribution differs")
    return {"height": chain.height, "native_supply_base_units": str(original), "fees": money,
            "final_balances": [list(row) for row in observed], "real_base_units": 0}


def run(directory, live=False):
    (directory / "seals").mkdir(parents=True)
    crypto, seats, keys, genesis = material()
    omega_campaign.policies(genesis)
    genesis["validator_economics"] = {"share_bps": 3333, "payees": dict(zip(seats, [f"reviewer-{i}" for i in range(4)], strict=True))}
    genesis["native_asset"] = {"symbol": "TEST", "decimals": 0}
    catalogue = {"schema": collection.SCHEMA, "collection": "local-review", "items": {
        str(i): {"rights": digest("test-rights", "valueless exercise"), "metadata": digest("test-metadata", name)}
        for i, name in enumerate(("test-lot", "test-item", "test-credential"), 1)}}
    wallet.write_json(directory / "catalogue.json", catalogue)
    wallet.write_json(directory / "genesis.json", genesis)
    blocks = []
    with committee(crypto, seats, keys, genesis, live) as (current, include):
        def submit(proposal):
            who = proposal["actor"]
            body = current().transaction("compute", who, proposal["payload"], valid_for=1)
            seal = include(ledger.envelope(body, wallet.sign_message(crypto, keys[who], ledger.tx_message(body))))
            wallet.write_json(directory / "seals" / f"{current().height:08d}.json", seal)
            blocks.append(seal["native_block"])

        def act(who, action, asset, other, quantity, **options):
            submit(collection.prepare(current(), who, 1, asset, action, other, quantity, **options))

        submit(collection.deploy(current(), OWNER, 1, catalogue))
        for asset, cap in ((1, LOT), (2, 1), (3, 1)):
            act(OWNER, "define", asset, asset, cap)
            act(OWNER, "mint", asset, BUYER if asset == 3 else OWNER, cap)
        act(OWNER, "increase", 1, AGENT, 11)
        act(OWNER, "decrease", 1, AGENT, 2)
        act(AGENT, "transfer-from", 1, BUYER, 7, holder=OWNER)
        act(OWNER, "clear", 1, AGENT, 0)
        act(BUYER, "burn", 1, BUYER, 2)
        act(OWNER, "increase", 2, AGENT, 1)
        act(AGENT, "transfer-from", 2, BUYER, 1, holder=OWNER)
        act(BUYER, "transfer", 2, OWNER, 1)
        # Returning to the previous owner cannot revive the prior unique-item approval.
        if collection.inspect(current(), 1, 2, OWNER, delegate=AGENT)["allowance"] != "0":
            raise ValueError("unique-item delegation survived a transfer")
        act(OWNER, "burn", 2, OWNER, 1)
        act(OWNER, "revoke", 3, BUYER, 1)
        terminal = current()
        pins = {"chain_id": terminal.chain_id, "height": terminal.height, "tip": terminal.tip,
                "root": terminal.state_commitment()}
    archive.write_archive(directory / "ledger.jsonl", genesis, blocks)
    wallet.write_json(directory / "pins.json", pins)
    result = verify(directory, pins)
    wallet.write_json(directory / "result.json", result)
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("live", "fixture", "replay"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pins", type=Path)
    args = parser.parse_args()
    if args.action == "replay" and args.pins is None:
        parser.error("replay requires independently retained --pins")
    result = verify(args.directory, wallet.read_json(args.pins)) if args.action == "replay" else run(args.directory, args.action == "live")
    print(canonical(result).decode("ascii"))
