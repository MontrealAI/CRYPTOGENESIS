"""Schedule funded native TEST jobs across independently certified domains."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from resource import RUSAGE_CHILDREN, RUSAGE_SELF, getrusage
from tempfile import TemporaryDirectory
from threading import Barrier
from time import monotonic_ns

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from sovereign_compute import batch_campaign as jobs, native

from . import proof_components as proofs
from .component_campaign import loopback_bytes, resource_cost
from .component_consensus import ComponentCrypto
from .consensus_domain_lab import state
from .consensus_scale_ramp import checkpoint, source_identity
from .live_admission import submit
from .remote_component_consensus import RemoteComponentNetwork
from .unified_rules import StandardNativeLedger
from .validation_transcendence import require


def time_ms():
    return monotonic_ns() // 1_000_000


def certify_domain(name, destination, engine, barrier, coalesced_poll):
    beginning = time_ms()
    crypto, seats, keys, genesis = jobs.material(ComponentCrypto(engine))
    genesis.update(name=name, validator_capacity=ledger.COMPONENT_TEST_PROFILE,
                   native_asset={"symbol": "TEST", "decimals": 0},
                   native_compute={"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1})
    initial = StandardNativeLedger(genesis, crypto)
    destination.mkdir(mode=0o700)
    wallet.write_json(destination / "genesis.json", genesis)
    supply = state(initial)["accounts"]
    observations = []
    try:
        with TemporaryDirectory(prefix=name + "-", dir=destination.parent) as directory, RemoteComponentNetwork(
                Path(directory), initial, {name: keys[name] for name in seats}, memory_library=engine,
                governed=True, coalesced_poll=coalesced_poll) as net:
            provisioned = time_ms()
            net.start(seats)
            require(len({p.pid for p in net.members.values()}) == len(seats), "native role processes were not distinct")
            started = time_ms()
            for index, phase in enumerate(jobs.PHASES, start=1):
                barrier.wait(timeout=150)
                parent = net.ledger
                actor, terms = jobs.commands(phase, 0, genesis)
                unsigned = parent.transaction("compute", actor, {"action": phase, "input": terms})
                signed = ledger.envelope(unsigned, wallet.sign_message(crypto, keys[actor], ledger.tx_message(unsigned)))
                offered = time_ms()
                accepted = submit(net.root / seats[0], signed, standard=True)
                require(accepted.get("accepted") is True, "funded JOB intent refused")
                seal = net.collect(index, seats)
                require(seal["native_block"]["body"]["transactions"] == [signed],
                        "certified work differed from the exact funded intent")
                monetary = state(net.ledger)
                require(monetary["accounts"] + monetary["escrow"] == supply, "native TEST supply changed")
                proof = proofs.prepare({"source": "peer-sync", "seal": seal}, "seal", proofs.anchor(parent))
                proofs.publish(destination / "seals" / f"{index:08}", proof)
                observations.append({"phase": phase, "height": index, "offered_ms": offered, "certified_ms": time_ms(),
                                     "quorum": parent.quorum, "first_copy_bytes": proof.wire_bytes, **monetary})
            terminal = checkpoint(net.ledger)
            require(monetary["job_status"] == "settled" and monetary["escrow"] == 0,
                    "native funded job did not settle")
            barrier.wait(timeout=150)
            traffic = {}
            for seat in seats:
                counters = wallet.read_json(net.root / seat / "proof-metrics.json")
                for key, value in counters.items():
                    traffic[key] = traffic.get(key, 0) + value
        finished = time_ms()
    except BaseException:
        barrier.abort()
        raise
    wallet.write_json(destination / "checkpoint.json", terminal)
    return {"domain": name, "native_role_processes": len(seats), "started_ms": started, "finished_ms": finished,
            "checkpoint": terminal, "phases": observations, "test_supply": supply,
            "provisioning_ms": provisioned - beginning, "peer_start_ms": started - provisioned,
            "reported_peer_reads_at_finality": traffic}


def measured_wave(pool, names, output, engine, coalesced_poll):
    barrier = Barrier(len(names))
    submitted = time_ms()
    network_start = loopback_bytes()
    cpu_start = getrusage(RUSAGE_CHILDREN)
    control_start = getrusage(RUSAGE_SELF)
    futures = [pool.submit(certify_domain, name, output / name, engine, barrier, coalesced_poll) for name in names]
    domains = [entry.result() for entry in futures]
    elapsed = time_ms() - submitted
    cpu = getrusage(RUSAGE_CHILDREN)
    network_end = loopback_bytes()
    shared = min(job["finished_ms"] for job in domains) - max(job["started_ms"] for job in domains)
    require(shared > 0, "domains did not operate concurrently")
    return {"domains": domains, "active_role_processes": sum(job["native_role_processes"] for job in domains),
            "max_simultaneous_native_domains": len(names), "observed_common_active_ms": shared,
            "completed_jobs": len(domains), "wall_ms_including_startup": elapsed,
            "children_cpu_ms": resource_cost(cpu) - resource_cost(cpu_start),
            "controller_cpu_ms": resource_cost(getrusage(RUSAGE_SELF)) - resource_cost(control_start),
            "max_child_rss_kib": cpu.ru_maxrss,
            "loopback_received_bytes": None if network_start is None or network_end is None else network_end - network_start}


def run(output, engine, domains, online_domains, *, coalesced_poll=False):
    source, tree = source_identity()
    engine = engine.resolve(strict=True)
    output.mkdir(mode=0o700)
    require(1 <= online_domains <= domains, "select a positive active-domain budget within the offered workload")
    waves = []
    with ThreadPoolExecutor(max_workers=online_domains) as pool:
        for offset in range(0, domains, online_domains):
            wave = measured_wave(pool, tuple(f"domain-{index:04}" for index in
                range(offset, min(domains, offset + online_domains))), output, engine, coalesced_poll)
            waves.append(wave)
            print(canonical({"wave": len(waves), "active_role_processes": wave["active_role_processes"],
                             "completed_jobs": wave["completed_jobs"],
                             "wall_ms_including_startup": wave["wall_ms_including_startup"]}).decode(), flush=True)
    require(source_identity() == (source, tree), "the tested component matrix source changed")
    histories = [d for wave in waves for d in wave["domains"]]
    require(len({d["checkpoint"]["chain_id"] for d in histories}) == domains, "TEST domains share a chain ID")
    report = {"source": source, "tree": tree, "physical_hosts": 1, "administrative_domains": 1,
              "test_supply_count": domains, "funded_jobs_settled": len(histories),
              "proof_discovery": "coalesced-v1" if coalesced_poll else "separate",
              "certified_native_blocks": sum(d["checkpoint"]["height"] for d in histories),
              "distinct_role_process_activations": sum(d["native_role_processes"] for d in histories),
              "peak_active_role_processes": max(wave["active_role_processes"] for wave in waves),
              "max_simultaneous_native_domains": max(wave["max_simultaneous_native_domains"] for wave in waves),
              "waves": waves}
    wallet.write_json(output / "report.json", report)
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--libcrypto", type=Path, required=True)
    parser.add_argument("--domains", type=int, required=True)
    parser.add_argument("--online-domains", type=int, required=True)
    parser.add_argument("--coalesced-poll", action="store_true")
    config = parser.parse_args()
    run(config.output, config.libcrypto, config.domains, config.online_domains,
        coalesced_poll=config.coalesced_poll)


if __name__ == "__main__":
    main()
