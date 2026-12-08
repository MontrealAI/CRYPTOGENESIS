"""Run independently certified, concurrent native TEST Job histories on two committees."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from sovereign_compute import batch_campaign as jobs, native

from .consensus_scale_ramp import checkpoint, source_identity
from .live_admission import submit
from .live_admission_campaign import LiveNetwork
from .native_history import NativeHistory, seal_reader
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger
from .validation_transcendence import elapsed_ms, require


DOMAINS = ("north", "south")


def bind(name, crypto, base):
    genesis = {**base, "name": f"TEST Job consensus {name}",
               "native_asset": {"symbol": "TEST", "decimals": 0},
               "native_compute": {"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1}}
    return StandardNativeLedger(genesis, crypto)


def intent(chain, keys, phase):
    actor, inputs = jobs.commands(phase, 0, chain.genesis)
    body = chain.transaction("compute", actor, {"action": phase, "input": inputs})
    signatures = wallet.sign_message(chain.crypto, keys[actor], ledger.tx_message(body))
    return ledger.envelope(body, signatures)


def state(chain):
    accounts = sum(account["balance"] for account in chain._state["accounts"].values())
    job = chain._state.get("compute", {}).get("jobs", {}).get("verification-0")
    return {"accounts": accounts, "escrow": job["escrow"] if job else 0,
            "job_status": job["status"] if job else None}


def execute(network, seats, keys, directory, started):
    first = elapsed_ms(started)
    balances = state(network.ledger)
    supply = balances["accounts"] + balances["escrow"]
    trace = []
    for number, phase in enumerate(jobs.PHASES, 1):
        envelope = intent(network.ledger, keys, phase)
        offered = monotonic()
        admission = submit(network.root / seats[0], envelope, standard=True)
        require(admission.get("accepted") is True, f"native Job intake refused {phase}: {admission}")
        seal = network.collect(number, seats)
        require(seal["native_block"]["body"]["transactions"] == [envelope], "unexpected Job transition")
        balances = state(network.ledger)
        require(balances["accounts"] + balances["escrow"] == supply, "domain native supply changed")
        wallet.write_json(directory / "seals" / f"{number:08}.json", seal)
        trace.append({"phase": phase, "height": number, "offer_to_observed_ms": elapsed_ms(offered), **balances})
    require(balances["job_status"] == "settled" and balances["escrow"] == 0, "Job failed to settle")
    return {"head": checkpoint(network.ledger), "initial_supply": supply,
            "first_offer_ms": first, "completion_ms": elapsed_ms(started), "trace": trace}


def run(output):
    source, tree = source_identity()
    output.mkdir(mode=0o700)
    materials = {}
    for name in DOMAINS:
        crypto, seats, keys, base = jobs.material()
        materials[name] = (bind(name, crypto, base), seats, keys)
        wallet.write_json(output / name / "genesis.json", materials[name][0].genesis)

    with TemporaryDirectory(prefix="test-domain-peers-", dir=output.parent) as scratch, ExitStack() as session:
        networks = {}
        for name, (chain, seats, keys) in materials.items():
            networks[name] = session.enter_context(LiveNetwork(
                Path(scratch) / name, chain, {seat: keys[seat] for seat in seats},
                tls=True, governed=True))
            networks[name].start(seats)
        pids = {p.pid for net in networks.values() for p in net.members.values()}
        require(len(pids) == 8, "expected eight separate native peer processes")

        negative = {}
        for origin, target in (DOMAINS, DOMAINS[::-1]):
            chain, _, keys = materials[origin]
            _, target_seats, _ = materials[target]
            receipt = submit(networks[target].root / target_seats[0], intent(chain, keys, jobs.PHASES[0]),
                             standard=True)
            require(receipt.get("accepted") is False, "foreign chain Job entered native intake")
            negative[f"{origin}_to_{target}"] = receipt
        started = monotonic()
        with ThreadPoolExecutor(max_workers=len(DOMAINS)) as pool:
            runs = {name: pool.submit(execute, networks[name], seats, keys, output / name, started)
                    for name, (_, seats, keys) in materials.items()}
            outcomes = {name: trial.result() for name, trial in runs.items()}

    overlap = min(result["completion_ms"] for result in outcomes.values()) - max(
        result["first_offer_ms"] for result in outcomes.values())
    require(overlap > 0 and source_identity() == (source, tree), "concurrent pinned-source trial was not realized")
    report = {"source": source, "tree": tree, "host_count": 1, "peer_processes": len(pids),
              "administrative_domains": 1, "consensus_domains": len(DOMAINS),
              "active_workload_overlap_ms": overlap, "cross_chain_intake": negative, "results": outcomes}
    wallet.write_json(output / "report.json", report)
    return report


def replay(output, trusted):
    continuities = {}
    for name in DOMAINS:
        genesis = wallet.read_json(output / name / "genesis.json")
        reader = seal_reader(output / name / "seals")
        head = trusted[name]
        with closing(NativeHistory(genesis, head["chain_id"], reader)) as history:
            final, blocks = history.advance(head["height"], head["tip"])
        require(checkpoint(final) == head and len(blocks) == len(jobs.PHASES), "pinned TEST history differs")
        require(state(final)["job_status"] == "settled" and state(final)["escrow"] == 0,
                "replayed Job is not terminal")
        require(state(final)["accounts"] == sum(account["balance"] for account in genesis["accounts"].values()),
                "replayed TEST balances differ")
        continuities[name] = {**state(final), "head": head}

    north, south = (wallet.read_json(output / name / "genesis.json") for name in DOMAINS)
    def keys(genesis):
        return {key for policy in genesis["validators"].values() for key in policy["keys"].values()}

    require(not keys(north) & keys(south), "committee keys are shared")
    foreign = seal_reader(output / DOMAINS[0] / "seals")(1)
    try:
        verify_certified(StandardNativeLedger(south), foreign)
    except (ValueError, TypeError, KeyError) as exc:
        foreign_refusal = str(exc)
    else:
        raise ledger.LedgerError("foreign certified history was accepted")
    return {"heads": continuities, "foreign_certificate_refusal": foreign_refusal,
            "aggregate_accounts": sum(r["accounts"] for r in continuities.values()),
            "aggregate_escrow": sum(r["escrow"] for r in continuities.values())}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "replay"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--trusted-heads", type=Path)
    args = parser.parse_args()
    if args.action == "run":
        result = run(args.output)
    else:
        if args.trusted_heads is None:
            parser.error("replay requires both trusted heads")
        result = replay(args.output, wallet.read_json(args.trusted_heads))
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
