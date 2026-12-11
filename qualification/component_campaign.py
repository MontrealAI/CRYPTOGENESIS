"""Certify an expanded native TEST Job lifecycle and replay bounded proof archives."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
from itertools import islice
from json import JSONEncoder
from pathlib import Path
from resource import RUSAGE_CHILDREN, RUSAGE_SELF, getrusage
from tempfile import TemporaryDirectory
from time import monotonic, perf_counter_ns, sleep

from cryptogenesis import governance, ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.node import Store
from sovereign_compute import batch_campaign as jobs, native

from . import proof_components as components
from .component_consensus import ComponentCrypto, ComponentNetwork
from .component_transport import IncompleteProof
from .consensus_domain_lab import intent, state
from .consensus_scale_ramp import checkpoint, source_identity
from .distributed_peer import leader
from .live_admission import submit
from .remote_component_consensus import IDLE_POLL, ROUND_POLL, RemoteComponentNetwork
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger
from .validation_transcendence import elapsed_ms, require


LEGACY = JSONEncoder(sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
PEER_SEAL_LIMIT = 8
CAMPAIGN_HEIGHTS = range(1, 9)


def resource_cost(t):
    return round(1000 * (t.ru_utime + t.ru_stime))


def loopback_bytes():
    path = Path("/sys/class/net/lo/statistics/rx_bytes")
    if path.is_file():
        return int(path.read_text())
    counters = Path("/proc/net/dev")
    if counters.is_file():
        for line in counters.read_text().splitlines():
            name, delimiter, fields = line.partition(":")
            if delimiter and name.strip() == "lo":
                return int(fields.split()[0])
    return None


def _phase_roles(seal):
    return {"prevote": sorted(seal["prevotes"]["signatures"]),
            "precommit": sorted(seal["precommits"]["signatures"]),
            "application_certificate": sorted(seal["native_block"]["certificate"])}


def _peer_seal_directory(output, height):
    return output / "peer-seals" / f"{height:08}"


def _same_certificate_state(parent, advanced, seal):
    require(checkpoint(verify_certified(parent, seal)) == checkpoint(advanced),
            "peer-held seal differs from the selected certified block or state")


def _collect_peer_seals(output, net, parent, active, *, remote):
    scope = components.anchor(parent)
    height = scope["height"]
    destination = _peer_seal_directory(output, height)
    destination.mkdir(mode=0o700, parents=True)
    # The primary collector already read the first peer. Sample other endpoints
    # before any peer is stopped, retaining at most eight bounded seals.
    sampled = list(reversed(active[1:]))[:PEER_SEAL_LIMIT]
    retained, wire_bytes = [], 0
    for role in sampled:
        try:
            if remote:
                record = net.observer.packet(net.transport.endpoints[role], scope, "seal")
            else:
                record = components.load(net.root / role / "seals" / f"{height:08}", "seal", scope)
        except (FileNotFoundError, IncompleteProof):
            continue
        if record is None:
            continue
        seal = record["seal"]
        _same_certificate_state(parent, net.ledger, seal)
        prepared = components.prepare({"seal": seal, "source": "peer-sync"}, "seal", scope)
        components.publish(destination / role, prepared)
        retained.append(role)
        wire_bytes += prepared.wire_bytes
    return {"checkpoint": checkpoint(net.ledger), "sampled_peer_labels": sampled,
            "retained_peer_labels": retained, "proof_bytes": wire_bytes}


def _read_peer_seals(output, parent, advanced, scope, primary_roles):
    root = _peer_seal_directory(output, scope["height"])
    require(root.is_dir() and root.resolve() == output.resolve() / "peer-seals" / root.name,
            "missing or redirected peer seal archive")
    entries = list(islice(root.iterdir(), PEER_SEAL_LIMIT + 1))
    require(len(entries) <= PEER_SEAL_LIMIT, "too many peer seals at the selected height")
    receipts, roles = [], set(primary_roles)
    for entry in sorted(entries):
        ledger._identifier(entry.name, "peer seal label")
        require(entry.is_dir() and not entry.is_symlink(), "invalid peer seal archive directory")
        seal = components.load(entry, "seal", scope)["seal"]
        _same_certificate_state(parent, advanced, seal)
        phases = _phase_roles(seal)
        roles.update(role for phase in phases.values() for role in phase)
        receipts.append({"archive_label": entry.name, "round": seal["precommits"]["round"], "phases": phases})
    additional = roles - primary_roles
    return {"checkpoint": checkpoint(advanced), "verified_peer_seals": receipts,
            "combined_certifying_roles": sorted(roles), "combined_certifying_role_count": len(roles),
            "additional_certifying_roles": sorted(additional), "additional_certifying_role_count": len(additional)}


def run(output, count, memory_library, *, remote=False, node_volume=None, initial_online=None, peer_seal_height=None,
        inventory_poll=False, batch_pages=False):
    require(remote or not (inventory_poll or batch_pages), "proof inventories and page batches require the TLS workload")
    require(peer_seal_height is None or type(peer_seal_height) is int and peer_seal_height in CAMPAIGN_HEIGHTS,
            "peer seals require one certified campaign height")
    source, tree = source_identity()
    memory_library = Path(memory_library).resolve(strict=True)
    crypto, _, keys, genesis = jobs.material(ComponentCrypto(memory_library))
    seats = tuple(f"participant-{i:02}" for i in range(count))
    entrant = seats[-1]
    for seat in seats:
        keys[seat] = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)

    def policy(name):
        return ledger.make_policy(keys[name].values())

    genesis.update(name=f"Native proof-component TEST {count}", validators={n: policy(n) for n in seats[:-1]},
                   validator_capacity=ledger.COMPONENT_TEST_PROFILE, native_asset={"symbol": "TEST", "decimals": 0},
                   native_compute={"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1})
    initial = StandardNativeLedger(genesis, crypto)
    output.mkdir(mode=0o700)
    wallet.write_json(output / "genesis.json", genesis)
    started, begin_cpu = monotonic(), getrusage(RUSAGE_CHILDREN)
    begin_self, begin_network = getrusage(RUSAGE_SELF), loopback_bytes()
    rows, peer_seal_collection = [], None
    supply = state(initial)["accounts"]
    quorum = 2 * count // 3 + 1
    online_count = count if initial_online is None else initial_online
    require(quorum + 1 <= online_count <= count, "start at least the native quorum and one spare")
    starting = seats if online_count == count else (*seats[:online_count - 1], entrant)
    peak = len(starting)

    network = RemoteComponentNetwork if remote else ComponentNetwork
    transport_options = {"coalesced_poll": True, "adaptive_poll": True, "idle_poll": IDLE_POLL,
                         "inventory_poll": inventory_poll, "batch_pages": batch_pages} if remote else {}
    with TemporaryDirectory(prefix="component-peers-", dir=node_volume or output.parent) as tmp, network(
            Path(tmp), initial, {name: keys[name] for name in seats}, memory_library=memory_library,
            governed=True, **transport_options) as net:
        net.start(starting)
        require(len({p.pid for p in net.members.values()}) == online_count, "expected separate native processes")

        def govern(kind, payload, *, possession=None):
            chain = net.ledger
            body = governance.prepare_request(chain, kind, {"parent": chain.tip, **payload}, valid_for=1)["transaction"]
            approvals = {name: wallet.sign_message(crypto, keys[name], ledger.tx_message(body))
                         for name in sorted(genesis["governors"])[:3]}
            proof = wallet.sign_message(crypto, keys[possession], ledger.proof_message(body)) if possession else {}
            return ledger.envelope(body, approvals=approvals, proof=proof)

        def job(phase):
            # Reuse the existing native funded Job commands. The fixture's
            # evidence input is the certified current validator policy.
            job_genesis = {**genesis, "validators": {"validator-0": net.ledger._state["validators"][seats[0]]}}
            actor, data = jobs.commands(phase, 0, job_genesis)
            body = net.ledger.transaction("compute", actor, {"action": phase, "input": data})
            return ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))

        def offer(envelope):
            now = monotonic()
            answer = submit(net.root / seats[0], envelope, standard=True)
            require(answer.get("accepted") is True, f"native intake refused signed intent: {answer}")
            return now

        def certify(envelope, phase, active, *, offered=None):
            nonlocal peer_seal_collection
            parent = net.ledger
            height = parent.height + 1
            when = offer(envelope) if offered is None else offered
            seal = net.collect(height, active)
            body = seal["native_block"]["body"]
            require(body["transactions"] == [envelope], "unexpected transaction in certified block")
            for group in (seal["prevotes"]["signatures"], seal["precommits"]["signatures"],
                          seal["native_block"]["certificate"]):
                require(len(group) == parent.quorum and group.keys() <= parent._state["validators"].keys()
                        and all(entry.keys() == set(ledger.PQ_ONLY_ALGORITHMS) for entry in group.values()),
                        "certification did not use the exact outgoing dual-family quorum")
            path = output / "seals" / f"{height:08}"
            if remote:
                # Keep the seal fetched over TLS and checked by the native collector.
                prepared = components.prepare({"seal": seal, "source": "peer-sync"}, "seal",
                                              components.anchor(parent))
            else:
                stored = net.root / active[0] / "seals" / f"{height:08}"
                manifest = wallet.read_json(stored / "manifest.json")
                payloads = {p["id"]: (stored / "parts" / (p["id"] + ".bin")).read_bytes()
                            for p in manifest["parts"]}
                prepared = components.Prepared(manifest, payloads)
            components.publish(path, prepared)
            ready = elapsed_ms(when)
            accounts = state(net.ledger)
            require(accounts["accounts"] + accounts["escrow"] == supply, "TEST supply changed")
            row = {"height": height, "phase": phase, "peers": len(active), "seats": net.ledger.validator_count,
                   "round": seal["precommits"]["round"], "quorum": parent.quorum,
                   "offer_to_retained_ms": ready, "proof_components": len(prepared.pages),
                   "manifest_bytes": len(canonical(prepared.manifest)), "first_copy_bytes": prepared.wire_bytes,
                   "reference_json_bytes": sum(len(part) for part in LEGACY.iterencode(seal)),
                   **accounts}
            rows.append(row)
            wallet.write_json(output / "checkpoint-progress.json", checkpoint(net.ledger), replace=True)
            print(canonical(row).decode(), flush=True)
            if height == peer_seal_height:
                peer_seal_collection = _collect_peer_seals(output, net, parent, active, remote=remote)
            return seal

        certify(govern("add_validator", {"incoming": entrant, "policy": policy(entrant)}, possession=entrant),
                "admit", starting)
        require(net.status(entrant, 1)["active"] and net.ledger.validator_count == count, "new signer is inactive")
        certify(job("job_commission"), "fund", starting)

        height = net.ledger.height + 1
        first, second = (leader(seats, number, height) for number in (0, 1))
        dormant = [name for name in seats if name not in starting]
        absent = [first, *dormant, *[name for name in reversed(starting)
                   if name not in (first, second, seats[0], entrant)][:online_count - quorum - 1]]
        require(len(absent) == count - quorum and seats[0] not in absent, "invalid leader-loss schedule")
        for name in absent:
            if name in net.members:
                net.stop(name)
        active = tuple(name for name in seats if name not in absent)
        seal = certify(job("job_submit"), "deliver", active)
        require(seal["precommits"]["round"] >= 1, "no replacement round was observed")

        next_leader = leader(seats, 0, net.ledger.height + 1)
        paused = next(name for name in reversed(active) if name not in (seats[0], entrant, next_leader))
        net.stop(paused)
        held_at = net.ledger.height
        held_peers = tuple(name for name in active if name != paused)
        pending_review = job("job_review")
        when = offer(pending_review)
        halt_start = monotonic()
        while monotonic() - halt_start < 5:
            require(all(net.status(name, held_at)["height"] == held_at for name in held_peers),
                    "a peer progressed below native quorum")
            sleep(0.15)
        halt_ms = elapsed_ms(halt_start)
        net.start((paused,))
        certify(pending_review, "review", active, offered=when)
        # Verify each returning role under the observed one-host resource
        # limit. Keep a spare in service so retirement leaves a full quorum.
        for name in absent:
            net.start((name,))
            peak = max(peak, len(net.members))
            require(net.status(name, 4)["tip"] == net.ledger.tip, "restarted peer missed certified prefix")
            if name != absent[0]:
                net.stop(name)
        available = tuple(sorted((*active, absent[0])))
        require(all(net.status(name, 4)["tip"] == net.ledger.tip for name in available), "restored peers disagree")
        certify(job("job_accept"), "accept", available)
        certify(job("job_settle"), "settle", available)
        require(state(net.ledger)["job_status"] == "settled" and state(net.ledger)["escrow"] == 0,
                "payout did not settle")
        certify(govern("retire_validator", {"outgoing": entrant}), "retire", available)
        require(not net.status(entrant, 7)["active"] and net.ledger.validator_count == count - 1,
                "retirement failed to fence voting authority")
        net.stop(entrant)
        body = net.ledger.transaction("transfer", "sponsor-0", {"to": "worker-0", "amount": 1})
        transfer = ledger.envelope(body, wallet.sign_message(crypto, keys["sponsor-0"], ledger.tx_message(body)))
        certify(transfer, "continued", tuple(name for name in available if name != entrant))
        terminal = checkpoint(net.ledger)
        measurements = {}
        if remote:
            metrics = {name: wallet.read_json(net.root / name / "proof-metrics.json") for name in seats
                       if (net.root / name / "proof-metrics.json").is_file()}
            runtime_cpu = {name: wallet.read_json(net.root / name / "runtime-cpu.json") for name in seats
                           if (net.root / name / "runtime-cpu.json").is_file()}
            disk = {}
            for name in seats:
                files = {(f.stat().st_dev, f.stat().st_ino): f.stat().st_size
                         for f in (net.root / name).rglob("*") if f.is_file()}
                disk[name] = sum(files.values())
            measurements = {"observer_transport": net.observer.metrics, "peer_last_reported_transport": metrics,
                            "peer_last_reported_runtime_cpu": runtime_cpu, "unique_local_file_bytes": disk,
                            "polling": {"coalesced": True, "inventory": inventory_poll, "batch_pages": batch_pages,
                                        "idle_ms": round(IDLE_POLL * 1000),
                                        "round_ms": round(ROUND_POLL * 1000)}}

    elapsed, child = elapsed_ms(started), getrusage(RUSAGE_CHILDREN)
    require(source_identity() == (source, tree), "component qualification source changed")
    wallet.write_json(output / "checkpoint.json", terminal)
    report = {"source": source, "tree": tree, "peer_processes": count, "physical_hosts": 1,
              "initial_online_peers": online_count, "peak_concurrent_peers": peak,
              "administrative_domains": 1, "transport": "bounded proof components over pinned TLS" if remote else
                           "bounded proof components over local filesystem",
              "checkpoint": terminal, "blocks": rows, "quorum_halt_ms": halt_ms,
              "below_quorum_peers": len(held_peers), "wall_ms": elapsed,
              "returning_peers_reached_checkpoint": len(absent), "operating_peers_after_recovery": len(available),
              "libcrypto_sha256": sha256(memory_library.read_bytes()).hexdigest(), "libcrypto_version": crypto.version,
              "children_cpu_ms": resource_cost(child) - resource_cost(begin_cpu),
              "max_child_rss_kib": child.ru_maxrss, "test_supply": supply}
    if remote:
        end_network = loopback_bytes()
        report.update(measurements, observer_cpu_ms=resource_cost(getrusage(RUSAGE_SELF)) - resource_cost(begin_self),
                      host_loopback_received_bytes=None if begin_network is None or end_network is None
                      else end_network - begin_network)
    else:
        report["volatile_test_volume"] = True
    if peer_seal_collection is not None:
        report["peer_seal_collection"] = peer_seal_collection
    wallet.write_json(output / "report.json", report)
    return report


def replay(output, pin, destination, *, signer_participation=False, peer_seal_height=None):
    genesis = wallet.read_json(output / "genesis.json")
    parent = StandardNativeLedger(genesis)
    require(parent.chain_id == pin["chain_id"], "wrong retained chain")
    if signer_participation:
        require(genesis.get("validator_capacity") == ledger.COMPONENT_TEST_PROFILE,
                "signer participation requires a native component TEST archive")
    if peer_seal_height is not None:
        require(signer_participation and type(peer_seal_height) is int
                and peer_seal_height in CAMPAIGN_HEIGHTS and peer_seal_height <= pin["height"],
                "peer seal readback requires signer participation within the pinned history")
    pin_bytes = canonical(pin)
    measurements = []
    participation, certifying_roles = [], set()
    with closing(Store(destination, genesis)) as store:
        for height in range(1, pin["height"] + 1):
            scope = components.anchor(parent)
            path = output / "seals" / f"{height:08}"
            started = perf_counter_ns()
            seal = components.load(path, "seal", scope)["seal"]
            reconstructed = perf_counter_ns()
            advanced = verify_certified(parent, seal)
            verified = perf_counter_ns()
            store.commit(seal["native_block"])
            measurements.append({"height": height, "reconstruction_ns": reconstructed - started,
                                 "native_verification_ns": verified - reconstructed})
            if signer_participation:
                phases = _phase_roles(seal)
                roles = set().union(*phases.values())
                certifying_roles.update(roles)
                row = {
                    "height": height, "epoch": scope["epoch"], "round": seal["precommits"]["round"],
                    "parent": scope["parent"], "block_id": advanced.tip, "parent_roster": scope["roster"],
                    "roster_size": parent.validator_count, "quorum": parent.quorum, "phases": phases,
                    "distinct_certifying_role_count": len(roles),
                }
                if height == peer_seal_height:
                    row["peer_seals"] = _read_peer_seals(output, parent, advanced, scope, roles)
                participation.append(row)
            parent = advanced
        require(canonical(checkpoint(parent)) == pin_bytes == canonical(checkpoint(store.ledger))
                and store._pinned_validator is None,
                "keyless reconstructed state differs from retained checkpoint")
        result = {"keyless": True, "checkpoint": pin, "measurements": measurements,
                  "seats": parent.validator_count, **state(parent)}
        if signer_participation:
            result["signer_participation"] = {
                "schema": "sovereign.test-component-certifier-participation.v1",
                "blocks": participation, "distinct_certifying_roles": sorted(certifying_roles),
                "distinct_certifying_role_count": len(certifying_roles),
                "live_instance_count": None, "physical_site_count": None,
                "administrative_domain_count": None, "production_authorized": False,
            }
        return result


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    capture = commands.add_parser("run")
    capture.add_argument("output", type=Path)
    capture.add_argument("--seats", type=int, choices=range(7, ledger.COMPONENT_TEST_LIMIT + 1), default=49)
    capture.add_argument("--libcrypto", type=Path, required=True)
    capture.add_argument("--transport", choices=("filesystem", "tls"), default="filesystem")
    capture.add_argument("--inventory-poll", action="store_true",
                         help="exercise opt-in authenticated proof inventory announcements")
    capture.add_argument("--batch-pages", action="store_true",
                         help="fetch missing authenticated TEST proof pages in bounded groups")
    capture.add_argument("--node-volume", type=Path)
    capture.add_argument("--initial-online", type=int, help="start the remainder individually during certified recovery")
    capture.add_argument("--peer-seal-height", type=int, choices=CAMPAIGN_HEIGHTS,
                         help="retain bounded peer-held copies at one confirmed height")
    read = commands.add_parser("replay")
    read.add_argument("output", type=Path)
    read.add_argument("--trusted-checkpoint", required=True, type=Path)
    read.add_argument("--restore", required=True, type=Path)
    read.add_argument("--signer-participation", action="store_true",
                      help="report verified certificate roles by phase from the retained TEST archive")
    read.add_argument("--peer-seal-height", type=int, choices=CAMPAIGN_HEIGHTS,
                      help="verify the retained peer-held seals at this height with signer participation")
    args = parser.parse_args()
    answer = (run(args.output, args.seats, args.libcrypto, remote=args.transport == "tls",
                  node_volume=args.node_volume, initial_online=args.initial_online, inventory_poll=args.inventory_poll,
                  peer_seal_height=args.peer_seal_height, batch_pages=args.batch_pages) if args.action == "run"
              else replay(args.output, wallet.read_json(args.trusted_checkpoint), args.restore,
                          signer_participation=args.signer_participation, peer_seal_height=args.peer_seal_height))
    print(canonical(answer).decode("ascii"))


if __name__ == "__main__":
    main()
