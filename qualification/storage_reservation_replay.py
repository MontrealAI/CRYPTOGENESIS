"""Cold-verify a governed storage expansion and two conflicting, detached payment intents."""

from argparse import ArgumentParser
from pathlib import Path
import json
import time

from qualification.partitioned_state import distribution, peak_rss_bytes

from cryptogenesis import application_storage as storage, delayed_settlement, evolution_registry as registry, sdk, wallet
from cryptogenesis.partitioned_state import _key
from qualification.checkpoint_sync import state_head
from qualification.native_history import seal_reader
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native


def verify(directory, pin, source):
    genesis = wallet.read_json(directory / "genesis.json")
    chain = StandardNativeLedger(genesis, StandardCrypto())
    if chain.chain_id != pin["chain_id"] or type(pin["height"]) is not int or pin["height"] < 1:
        raise ValueError("storage verification needs an independently retained native checkpoint")
    baseline = registry.active(chain.state, storage.COMPONENT)
    if not baseline or baseline["implementation"] != storage.GENESIS:
        raise ValueError("missing separate application storage enrollment")
    read = seal_reader(directory / "seals")
    changes, latencies = [], []
    replay_cpu = time.process_time()
    replay_start = time.perf_counter()
    for height in range(1, pin["height"] + 1):
        start = time.perf_counter()
        seal = read(height)
        parent = chain
        chain = verify_certified(parent, seal)
        latencies.append(time.perf_counter() - start)
        for item in seal["native_block"]["body"]["transactions"]:
            body = item["body"]
            if body["kind"] != registry.KIND or body["payload"]["component"] != storage.COMPONENT:
                continue
            outgoing, incoming = parent.state, chain.state
            descriptor = registry.active(incoming, storage.COMPONENT)
            old_cap, new_cap = (native.storage_contract_limit(state["compute"]) for state in (outgoing, incoming))
            funded = outgoing["compute"]["jobs"]["verification-0"]
            if (descriptor["source"] != source or len(outgoing["compute"]["contracts"]) != old_cap
                    or old_cap >= new_cap or funded["escrow"] <= 0 or funded["status"] == "settled"
                    or sdk.native_supply(chain) != sdk.native_supply(parent)
                    or outgoing["accounts"] != incoming["accounts"]
                    or {k: v for k, v in outgoing["compute"].items() if k != "storage"}
                    != {k: v for k, v in incoming["compute"].items() if k != "storage"}):
                raise ValueError("storage transition violates the retained source, ownership, capacity or job terms")
            changes.append({"old_contract_limit": old_cap, "new_contract_limit": new_cap,
                            "outgoing": state_head(parent), "incoming": state_head(chain),
                            "preserved_escrow": funded["escrow"], "governor_signers": sorted(item["approvals"])})
    wall, cpu = time.perf_counter() - replay_start, time.process_time() - replay_cpu
    if len(changes) != 1 or state_head(chain) != pin:
        raise ValueError("unexpected storage history or independently trusted terminal checkpoint")
    native.validate_snapshot(chain, chain.state, chain.height)
    state = chain.state
    row = state["compute"]["jobs"]["verification-0"]
    if row["status"] != "settled" or row["escrow"] or len(state["compute"]["contracts"]) != changes[0]["new_contract_limit"]:
        raise ValueError("terminal obligations or contract registrations differ")
    bundles = wallet.read_json(directory / "contending-payments.json")
    if type(bundles) is not list or len(bundles) != 2:
        raise ValueError("expected a pair of separately authenticated conflicting payment intents")
    a, b = (bundle["packet"]["body"] for bundle in bundles)
    if ((a["actor"], a["nonce"]) != (b["actor"], b["nonce"]) or a["payload"]["to"] == b["payload"]["to"]
            or bundles[0]["summary"]["origin"] != bundles[1]["summary"]["origin"]
            or any(_key("accounts", a["actor"])[0] >> 4 == _key("accounts", body["payload"]["to"])[0] >> 4
                   for body in (a, b))):
        raise ValueError("payment intents do not contend across physical account prefixes")
    outcomes = [delayed_settlement.recover(directory, delayed_settlement.pins(chain), bundle)["status"]
                for bundle in bundles]
    if outcomes != ["certified", "nonce-consumed"]:
        raise ValueError("cross-partition claim reconciliation did not yield exactly one payment")
    return {"source": source, "terminal": pin, "verified_certificates": chain.height, "expansion": changes[0],
            "terminal_supply": sdk.native_supply(chain), "contracts": len(state["compute"]["contracts"]),
            "job": row["status"], "claim_outcomes": outcomes,
            "cold_replay": {"wall_seconds": wall, "cpu_seconds": cpu,
                            "certificates_per_second": len(latencies) / wall,
                            "seal_read_and_verify_seconds": distribution(latencies),
                            "peak_process_rss_bytes": peak_rss_bytes(), "offline_network_bytes": 0}}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--source", required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, wallet.read_json(args.pins), args.source), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
