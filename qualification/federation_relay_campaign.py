"""Qualify autonomous pin-verified receipts with concurrent independent funding origins."""

from argparse import ArgumentParser
from contextlib import ExitStack
from dataclasses import replace
from os import getpid
from pathlib import Path
from resource import RUSAGE_CHILDREN, RUSAGE_SELF, getrusage
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep, time_ns

from cryptogenesis import native_federation as federation, wallet
from cryptogenesis.codec import digest

from . import federation_partition_window, proof_components as proofs
from .component_campaign import loopback_bytes, resource_cost
from .component_transport import ComponentPull, PAGE_TYPE, PageCache
from .consensus_scale_ramp import checkpoint, source_identity
from .federation_receipt_relay import DECLINE, SPONSOR, VerifiedFeed
from .native_federation_campaign import SUPPLY, material
from .peer_tls_fixture import OBSERVER
from .remote_component_consensus import RemoteComponentNetwork
from .unified_rules import StandardNativeLedger
from .validation_transcendence import require


def feed_config(network, genesis_path):
    credentials = network.transport.credentials[OBSERVER]
    return {"genesis": str(genesis_path), "chain_id": network.ledger.chain_id,
            "credentials": {name: str(getattr(credentials, name)) for name in ("ca", "certificate", "key")},
            "endpoints": [{name: getattr(endpoint, name) for name in ("address", "port", "name", "pin")}
                          for endpoint in network.transport.endpoints.values()]}


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def live_pss_kib(pids):
    total = 0
    for pid in pids:
        try:
            lines = (Path("/proc") / str(pid) / "smaps_rollup").read_text().splitlines()
            pss = next(int(line.split()[1]) for line in lines if line.startswith("Pss:"))
        except (OSError, StopIteration):
            return None
        total += pss
    return total


def stats(seals):
    incoming, acknowledgements, commissioned, settled = {}, {}, {}, {}
    blocks = 0
    for root in seals.iterdir():
        for doc in (root / "seals").glob("*/manifest.json"):
            block = wallet.read_json(doc)["value"]["seal"]["native_block"]
            when = doc.stat().st_mtime_ns
            for tx in block["body"]["transactions"]:
                body = tx["body"]
                kind, payload = body["kind"], body["payload"]
                if kind == "domain_reserve":
                    for index in range(len(federation._outputs(body))):
                        incoming[federation.entitlement(body, index)] = when
                elif kind in ("domain_settle", "domain_refund"):
                    acknowledgements[payload["entitlement"]] = when
                elif kind == "compute":
                    key = root.name, payload["input"]["job"]
                    if payload["action"] == "job_commission":
                        commissioned[key] = when
                    elif payload["action"] == "job_settle":
                        settled[key] = when
            blocks += 1

    def latency(start, end):
        require(start.keys() == end.keys(), "workload has unpaired measured operations")
        ordered = sorted(round((end[key] - value) / 1_000_000) for key, value in start.items())
        require(ordered and ordered[0] >= 0, "measured certificate timestamps are inconsistent")
        return {"count": len(ordered), "p50_ms": ordered[(len(ordered) - 1) // 2],
                "p95_ms": ordered[(95 * len(ordered) + 99) // 100 - 1], "max_ms": ordered[-1]}
    return blocks, {"reservation_through_source_closure": latency(incoming, acknowledgements),
                    "commission_through_job_settlement": latency(commissioned, settled)}


def run(output, provider, count, rounds, *, restart=False, pause_provider=False, poll_ms=320,
        isolate_links=False, local_jobs=None, link_impairment=None, audit_partition=False):
    require(1 <= rounds <= 100 and 40 <= poll_ms <= 1000, "invalid relay workload")
    require(2 <= count <= SUPPLY // (rounds * 100), "insufficient TEST allocations")
    require(local_jobs is None or (type(local_jobs) is int and 1 <= local_jobs <= rounds),
            "invalid fixed local job count")
    require(not audit_partition or isolate_links and not pause_provider,
            "common-window measurement requires isolated links and live local validators")
    source, tree = source_identity()
    output = output.resolve()
    output.mkdir(mode=0o700)
    material_set = material(count, provider)
    for index, (_, _, _, genesis) in enumerate(material_set):
        allocation = SUPPLY // count + int(index < SUPPLY % count)
        accounts = genesis["accounts"]
        job_budget = 10 * (rounds if local_jobs is None else local_jobs)
        for actor in ("worker-0", "reviewer-0"):
            accounts[actor]["balance"] = job_budget
        accounts[SPONSOR]["balance"] = allocation - 2 * job_budget
    registry, geneses = federation.partition([fixture[-1] for fixture in material_set])
    cuts, folders, networks, configs, jobs_per_domain = {}, [], [], [], []
    started, rx = monotonic(), loopback_bytes()
    start_cpu, driver_cpu = getrusage(RUSAGE_CHILDREN), getrusage(RUSAGE_SELF)
    with TemporaryDirectory(prefix="relay-operators-", dir=output.parent) as temp, ExitStack() as stack:
        scratch = Path(temp)
        link_gate = scratch / "authenticated-links-open"
        for slot, (genesis, material_row) in enumerate(zip(geneses, material_set, strict=True)):
            crypto, seats, wallets, _ = material_row
            folder = output / f"domain-{slot:04}"
            wallet.write_json(folder / "genesis.json", genesis)
            genesis_path = folder / "genesis.json"
            network = stack.enter_context(RemoteComponentNetwork(scratch / f"peers-{slot}",
                       StandardNativeLedger(genesis, crypto), {name: wallets[name] for name in seats},
                       memory_library=provider, governed=True, coalesced_poll=True, adaptive_poll=True,
                       idle_poll=poll_ms / 1000))
            operator = scratch / f"operator-{slot}"
            keys = {}
            for actor in (SPONSOR, DECLINE, "worker-0", "reviewer-0"):
                key = operator / f"{actor}.json"
                wallet.save_wallet(key, wallets[actor])
                keys[actor] = str(key)
            network.start(seats)
            folders.append(folder)
            networks.append(network)
            configs.append((operator, keys, feed_config(network, genesis_path), str(network.root / seats[0])))
            jobs_per_domain.append(max(1, rounds - slot % 2) if local_jobs is None else local_jobs)
        initial_chains = [network.ledger for network in networks]
        cuts["genesis"] = {"checkpoints": [checkpoint(chain) for chain in initial_chains],
                           "conservation": federation.reconcile(initial_chains, registry)}
        processes = []
        libraries = str(provider)

        def start_worker(slot, label):
            operator = configs[slot][0]
            log = stack.enter_context((output / f"operator-{slot}-{label}.log").open("w"))
            process = subprocess.Popen([sys.executable, "-B", "-m", "qualification.federation_receipt_relay",
                        str(operator / "configuration.json"), str(operator / "state"), "--libcrypto", libraries],
                        stdout=log, stderr=subprocess.STDOUT)
            stack.callback(stop, process)
            return process

        for slot, (operator, keys, local, intake) in enumerate(configs):
            predecessor, successor = (slot - 1) % count, (slot + 1) % count
            peers = sorted({predecessor, successor})
            configuration = {"local": local,
                "remote": [{**configs[other][2], "slot": other} for other in peers],
                "accept_from": [predecessor], "decline_accounts": [DECLINE], "wallets": keys,
                "intake": intake, "public": str(folders[slot]), "rounds": rounds,
                "target": successor, "budget_s": 240, "jobs": jobs_per_domain[slot]}
            if isolate_links:
                configuration["link_gate"] = str(link_gate)
            if link_impairment is not None:
                configuration["link_impairment"] = link_impairment
            wallet.write_json(operator / "configuration.json", configuration)
        endpoint = next(iter(networks[0].transport.endpoints.values()))
        wrong_endpoint = replace(endpoint, pin="0" * 64)
        rejected = ComponentPull(networks[0].transport.client(OBSERVER), PageCache(scratch / "negative-cache"))
        require(rejected.read(endpoint, "/proof-poll/1", 64, PAGE_TYPE)[0] is not None,
                "enrolled provider did not return the authenticated poll")
        require(rejected.read(wrong_endpoint, "/proof-poll/1", 64, PAGE_TYPE) == (None, None),
                "transport accepted a wrong certificate pin")
        roles = {proc.pid for network in networks for proc in network.members.values()}
        paused = None
        if pause_provider:
            network = networks[1]
            role = tuple(network.members)[1]
            pause_started = monotonic()
            former_pid = network.stop(role, graceful=True)
        active = monotonic()
        window_start = time_ns()
        for slot in range(count):
            processes.append(start_worker(slot, "initial"))
        interrupted = None
        if restart:
            pending = configs[0][0] / "state" / "pending.json"
            until = monotonic() + 40
            while not pending.exists():
                require(monotonic() < until and processes[0].poll() is None, "operator never journaled a native intent")
                sleep(0.005)
            victim = processes[0]
            victim.kill()
            victim.wait()
            interrupted = {"process_status": victim.returncode, "pending_was_retained": pending.is_file()}
            processes[0] = start_worker(0, "restart")
        peak_pss = 0
        memory_samples = 0
        next_sample = 0.0

        def sample_memory():
            nonlocal peak_pss, memory_samples, next_sample
            now = monotonic()
            if not audit_partition or now < next_sample:
                return
            next_sample = now + 0.5
            relay_pids = {process.pid for process in processes if process.poll() is None}
            sample = live_pss_kib({getpid(), *roles, *relay_pids})
            if sample is not None:
                peak_pss = max(peak_pss, sample)
                memory_samples += 1

        isolation = None
        observation = None
        if isolate_links:
            paths = [folder / "isolation-cut.json" for folder in folders]
            cutoff = monotonic() + 160
            while not all(path.is_file() for path in paths):
                sample_memory()
                require(monotonic() < cutoff and all(process.poll() is None for process in processes),
                        "a domain could not settle its local workload with the cross-domain relay closed")
                sleep(0.05)
            rows = [wallet.read_json(path) for path in paths]
            snapshots = [VerifiedFeed(config, provider, scratch / f"isolation-cache-{slot}",
                                      folders[slot] / "seals").chain
                         for slot, (_, _, config, _) in enumerate(configs)]
            checkpoints = [checkpoint(chain) for chain in snapshots]
            require(checkpoints == [row["checkpoint"] for row in rows]
                    and [row["jobs_settled"] for row in rows] == jobs_per_domain,
                    "local isolation windows or proof verification disagree")
            conserved = federation.reconcile(snapshots, registry)
            require(conserved["in_transit"] > 0 and conserved["application_escrow"] == 0,
                    "partition cut did not retain backed cross-domain work")
            cuts["isolated"] = {"checkpoints": checkpoints, "conservation": conserved}
            # Use the existing process/mTLS lanes after the application link is restored.
            opened = monotonic()
            if audit_partition:
                observation = federation_partition_window.measure(
                    folders, cuts["isolated"], window_start, time_ns())
            wallet.write_json(link_gate, {"isolated_domain_count": len(rows)})
            isolation = {"duration_ms": round(1000 * (opened - active)), "domains": rows}
        if pause_provider:
            witnessed = folders[1] / "seals" / "00000003" / "manifest.json"
            until = monotonic() + 60
            while not witnessed.is_file():
                require(monotonic() < until and processes[1].poll() is None, "domain failed to certify with its provider offline")
                sleep(0.05)
            votes = wallet.read_json(witnessed)["value"]["seal"]["native_block"]["certificate"]
            require(role not in votes and len(votes) == 3, "offline provider was counted in the quorum")
            network.start((role,))
            require(network.members[role].pid != former_pid, "native provider did not restart in a fresh process")
            paused = {"domain": 1, "role": role, "certified_during_outage_height": 3,
                      "certifying_roles": sorted(votes), "elapsed_ms": round(1000 * (monotonic() - pause_started))}
        if audit_partition:
            deadline = monotonic() + 255
            while any(process.poll() is None for process in processes):
                require(monotonic() < deadline, "TEST relays exceeded the recovery deadline")
                sample_memory()
                sleep(0.05)
        for index, process in enumerate(processes):
            code = process.wait(timeout=255)
            require(code == 0, f"operator {index} exited with {code}; see its retained log")
        finished = monotonic()
        if isolation is not None:
            isolation["drain_to_terminal_ms"] = round(1000 * (finished - opened))
        reports = [wallet.read_json(operator / "state" / "result.json") for operator, *_ in configs]
        if restart:
            require(interrupted["pending_was_retained"] and reports[0]["resumed_pending"],
                    "operator did not resume the retained pending intent")
        if isolation is not None:
            require(all(report["duplicate_receipt_checks"] for report in reports),
                    "a domain did not verify duplicate authenticated delivery")
        require(all(peer.is_alive() for network in networks for peer in network.members.values()),
                "a native validator did not remain live")
        chains = [VerifiedFeed(config, provider, scratch / f"audit-cache-{slot}", folders[slot] / "seals").chain
                  for slot, (_, _, config, _) in enumerate(configs)]
        terminal = federation.reconcile(chains, registry)
        require(terminal["spendable"] == SUPPLY and terminal["in_transit"] == terminal["application_escrow"] == 0
                and terminal["entitlements"]["settled"] == rounds * count
                and terminal["entitlements"]["refunded"] == count, "terminal ring conservation differs")
        cuts["terminal"] = {"checkpoints": [checkpoint(chain) for chain in chains], "conservation": terminal}
        blocks, timings = stats(output)
        witnessed_roles = set()
        for slot, folder in enumerate(folders):
            for manifest in (folder / "seals").glob("*/manifest.json"):
                certificate = wallet.read_json(manifest)["value"]["seal"]["native_block"]["certificate"]
                witnessed_roles.update((slot, member) for member in certificate)
    pin = {"registry": registry, "cuts": cuts}
    if observation is not None:
        pin["partition_window"] = observation
    end = loopback_bytes()
    report = {"source": source, "tree": tree, "hosts": 1, "administrative_domains": 1,
              "concurrent_role_processes": len(roles), "native_application_signers": len(witnessed_roles),
              "funding_origins": count, "monetary_origins": 1,
              "concurrent_relay_processes": count, "rounds_per_origin": rounds,
              "funded_jobs_settled": sum(jobs_per_domain), "native_blocks": blocks,
              "settled_transfers": rounds * count, "certified_refunds": count,
              "public_pin": digest("test-federation-checkpoints-v1", pin), "workload_wall_ms": round(1000 * (finished - active)),
              "system_wall_ms": round(1000 * (monotonic() - started)), "adopted_idle_poll_ms": poll_ms,
              "children_cpu_ms": resource_cost(getrusage(RUSAGE_CHILDREN)) - resource_cost(start_cpu),
              "driver_cpu_ms": resource_cost(getrusage(RUSAGE_SELF)) - resource_cost(driver_cpu),
              "peak_driver_rss_kib": getrusage(RUSAGE_SELF).ru_maxrss,
              "largest_child_peak_rss_kib": getrusage(RUSAGE_CHILDREN).ru_maxrss,
              "loopback_rx_bytes": None if rx is None or end is None else end - rx,
              "operators": reports, "interrupted_operator": interrupted, "paused_native_provider": paused,
              "isolated_links": isolation, "latency": timings,
              "controls": {"wrong_leaf_refused": True}, **pin}
    if link_impairment is not None:
        report["link_impairment"] = link_impairment
    if audit_partition:
        report["peak_sampled_aggregate_pss_kib"] = peak_pss if memory_samples else None
        report["aggregate_pss_samples"] = memory_samples
    wallet.write_json(output / "public-pins.json", pin)
    wallet.write_json(output / "report.json", report)
    print({key: report[key] for key in ("native_blocks", "funded_jobs_settled", "settled_transfers",
                                       "certified_refunds", "workload_wall_ms", "public_pin")})


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--libcrypto", required=True, type=Path)
    parser.add_argument("--domains", type=int, default=3)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--idle-poll-ms", type=int, default=320)
    parser.add_argument("--restart", action="store_true")
    parser.add_argument("--pause-provider", action="store_true")
    parser.add_argument("--isolate-links", action="store_true",
                        help="hold cross-domain proof relay until each domain settles its local TEST work")
    args = parser.parse_args()
    run(args.output, args.libcrypto.resolve(strict=True), args.domains, args.rounds,
        restart=args.restart, pause_provider=args.pause_provider, poll_ms=args.idle_poll_ms,
        isolate_links=args.isolate_links)


if __name__ == "__main__":
    main()
