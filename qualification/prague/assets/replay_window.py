"""Verify a registered sequence between two external pins. No signing or network access."""
from argparse import ArgumentParser
import json
from pathlib import Path

from native_port import (NativeHistory, compiler_material, confirm_step, input_for, inspect_checkpoint,
                         ledger, native_sdk, need, read, sdk, seal_reader, sealed_accounts, state_head, verify_reads)


def verify_window(root, start, end, roles):
    plan, compiled, registration = compiler_material(Path("compiled.json"))
    genesis = read(root / "genesis.json")
    need("financial_authority" not in genesis and start["chain_id"] == end["chain_id"],
         "expected one nonfinancial history")
    need(len(set(roles.values())) == 2, "use distinct actors")
    plan = {**plan, "native_actor_roles": roles}
    read_seal = seal_reader(root / "seals")
    history = NativeHistory(genesis, start["chain_id"], read_seal)
    try:
        chain, _ = history.advance(start["height"], start["block_id"])
        need(state_head(chain) == start, "starting checkpoint differs")
        supply = sdk.native_supply(chain)["total"]
        addresses = sealed_accounts(chain, roles)
        results, checkpoints = [], {}
        for height in range(start["height"] + 1, end["height"] + 1):
            previous = chain
            body = read_seal(height)["native_block"]["body"]
            chain, _ = history.advance(height, ledger.block_id(body))
            need(sdk.native_supply(chain)["total"] == supply, "native supply changed")
            actors = [tx for tx in body["transactions"] if tx["body"]["actor"] in roles.values()]
            if not actors:
                continue
            need(len(body["transactions"]) == 1 and len(results) < len(plan["steps"]),
                 "ambiguous actor block or unexpected transaction")
            packet, = actors
            step = plan["steps"][len(results)]
            label, role, target, _, _, status = step
            action, message = input_for(step, compiled, addresses)
            signed = packet["body"]
            need(signed["actor"] == roles[role] and signed["kind"] == "compute"
                 and signed["payload"] == native_sdk.proposal(previous, roles[role], action, message)["payload"],
                 "signed action differs from the registered call")
            results.append(confirm_step(previous, chain, packet, compiled, label, target, status, addresses, supply))
            inspect_checkpoint(chain, compiled, addresses, plan, label, checkpoints)
        need(len(results) == len(plan["steps"]) and state_head(chain) == end, "incomplete sequence or head")
        final = verify_reads(chain, compiled, addresses, roles["alice"], plan["terminal_reads"])
        return {"scope": "sequence only; operational identity, restart and recovery require external evidence",
                "registration": registration, "start": start, "end": end, "addresses": addresses,
                "transactions": {item["label"]:item["id"] for item in results}, "reads": final}
    finally:
        history.close()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for field in ("root", "start", "end"):
        parser.add_argument(field, type=Path)
    parser.add_argument("alice")
    parser.add_argument("bob")
    args = parser.parse_args()
    print(json.dumps(verify_window(args.root, read(args.start), read(args.end),
                                  {"alice": args.alice, "bob": args.bob}), indent=2))
