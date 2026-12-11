"""Matched isolated TEST settlement with one, two or four live native domains."""

from argparse import ArgumentParser
from pathlib import Path
from resource import RUSAGE_CHILDREN, RUSAGE_SELF, getrusage
from tempfile import TemporaryDirectory
from time import monotonic

from cryptogenesis import wallet
from cryptogenesis.codec import digest
from sovereign_compute import batch_campaign as jobs

from . import federation_relay_campaign, proof_components as proofs
from .component_campaign import loopback_bytes, resource_cost
from .component_consensus import ComponentCrypto
from .consensus_scale_ramp import checkpoint, source_identity
from .native_federation_campaign import Domain, SUPPLY, SPONSOR, replay as federation_replay, material
from .remote_component_consensus import RemoteComponentNetwork
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger
from .validation_transcendence import require


def final_state(chain):
    state = chain.state
    return {"balances": {name: row["balance"] for name, row in state["accounts"].items()},
            "jobs": {name: row["status"] for name, row in state["compute"]["jobs"].items()}}


def one_domain(output, provider):
    output.mkdir(mode=0o700)
    source, tree = source_identity()
    crypto, seats, keys, genesis = material(1, provider)[0]
    for actor in ("worker-0", "reviewer-0"):
        genesis["accounts"][actor]["balance"] = 10
    genesis["accounts"][SPONSOR]["balance"] = SUPPLY - 20
    wallet.write_json(output / "genesis.json", genesis)
    cpu, driver, bytes_start = getrusage(RUSAGE_CHILDREN), getrusage(RUSAGE_SELF), loopback_bytes()
    boot_start = monotonic()
    with TemporaryDirectory(prefix="single-settlement-test-", dir=output.parent) as temp:
        scratch = Path(temp) / "native-peers"
        with RemoteComponentNetwork(scratch, StandardNativeLedger(genesis, crypto),
                                    {actor: keys[actor] for actor in seats}, memory_library=provider,
                                    governed=True, coalesced_poll=True, adaptive_poll=True, idle_poll=0.32) as live:
            domain = Domain(live, seats, keys, output)
            domain.start()
            started = monotonic()
            latencies = []
            for phase in jobs.PHASES:
                actor, params = jobs.commands(phase, 0, genesis)
                params["job"] = "relay-job-0000"
                if phase == "job_commission":
                    params.update(amount=15, expires=domain.chain.height + 250)
                phase_started = monotonic()
                domain.execute("compute", actor, {"action": phase, "input": params})
                latencies.append(round(1000 * (monotonic() - phase_started)))
            payment_started = monotonic()
            domain.execute("transfer", SPONSOR, {"to": "worker-0", "amount": 1})
            work = round(1000 * (monotonic() - started))
            state = final_state(domain.chain)
            require(sum(state["balances"].values()) == SUPPLY and state["jobs"] == {"relay-job-0000": "settled"},
                    "local settlement did not reconcile native accounts and escrow")
            pins = {"checkpoint": checkpoint(domain.chain), "reconciled": state}
            wallet.write_json(output / "public-pins.json", pins)
            total_blocks = domain.chain.height
    report = {"source": source, "tree": tree, "hosts": 1, "administrative_domains": 1,
              "funding_origins": 1, "funded_jobs_settled": 1, "local_payments": 1, "native_blocks": total_blocks,
              "settled_transfers": 0, "certified_refunds": 0, "sampled_compute_phases_ms": latencies,
              "payment_certificate_ms": max(0, work - round(1000 * (payment_started - started))),
              "workload_wall_ms": work, "system_wall_ms": round(1000 * (monotonic() - boot_start)),
              "children_cpu_ms": resource_cost(getrusage(RUSAGE_CHILDREN)) - resource_cost(cpu),
              "driver_cpu_ms": resource_cost(getrusage(RUSAGE_SELF)) - resource_cost(driver),
              "loopback_rx_bytes": loopback_bytes() - bytes_start,
              "public_pin": digest("parallel-test-single-domain-v1", pins), "cross_domain_offered": 0}
    wallet.write_json(output / "report.json", report)


def replay(output, provider, count, expected):
    if count > 1:
        return federation_replay(output, provider, expected)
    pins = wallet.read_json(output / "public-pins.json")
    require(digest("parallel-test-single-domain-v1", pins) == expected, "single-domain input differs from the pin")
    genesis = wallet.read_json(output / "genesis.json")
    chain = StandardNativeLedger(genesis, ComponentCrypto(provider))
    for height in range(1, pins["checkpoint"]["height"] + 1):
        record = proofs.load(output / "seals" / f"{height:08d}", "seal", proofs.anchor(chain))
        chain = verify_certified(chain, record["seal"])
    require(checkpoint(chain) == pins["checkpoint"] and final_state(chain) == pins["reconciled"],
            "keyless replay does not reconcile local settlement")
    return {"keyless": True, "public_pin": expected, **pins}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("run", "replay"))
    parser.add_argument("destination", type=Path)
    parser.add_argument("--domains", choices=(1, 2, 4), required=True, type=int)
    parser.add_argument("--libcrypto", type=Path, required=True)
    parser.add_argument("--public-pin")
    parser.add_argument("--cross-transfers-per-domain", type=int, default=1)
    parser.add_argument("--proof-delay-ms", type=int, default=0)
    parser.add_argument("--drop-every-proof-read", type=int, default=0)
    parser.add_argument("--audit-partition", action="store_true",
                        help="retain a common isolation window for keyless validator duty replay")
    terms = parser.parse_args()
    impaired = terms.proof_delay_ms or terms.drop_every_proof_read
    if not (1 <= terms.cross_transfers_per_domain <= 100 and 0 <= terms.proof_delay_ms <= 500
            and 0 <= terms.drop_every_proof_read <= 100 and terms.drop_every_proof_read != 1):
        parser.error("cross transfers must be 1–100, delay 0–500 ms, and loss interval 0 or 2–100")
    cross_domain_options = impaired or terms.cross_transfers_per_domain != 1 or terms.audit_partition
    if (terms.mode == "replay" or terms.domains == 1) and cross_domain_options:
        parser.error("cross-domain workload and observation options require a multi-domain run")
    provider = terms.libcrypto.resolve(strict=True)
    if terms.mode == "replay":
        result = replay(terms.destination, provider, terms.domains, terms.public_pin)
        wallet.write_json(terms.destination / "keyless-replay.json", result)
    elif terms.domains == 1:
        one_domain(terms.destination, provider)
    else:
        impairment = {"delay_ms": terms.proof_delay_ms, "drop_every": terms.drop_every_proof_read} if impaired else None
        federation_relay_campaign.run(terms.destination, provider, terms.domains, terms.cross_transfers_per_domain,
                                      restart=True, poll_ms=320, isolate_links=True,
                                      local_jobs=1, link_impairment=impairment, audit_partition=terms.audit_partition)


if __name__ == "__main__":
    main()
