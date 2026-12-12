"""Paired TEST follower diagnostics on one Linux CPU, no validator processes.

A pair shares identical signed seals. Each arm charges the same measured creation
and signing cost once. Only the local standby lookup changes. The baseline keeps
the existing shared page cache, split-pair archive and pinned peer fallback.
"""
from argparse import ArgumentParser
from contextlib import ExitStack, closing
from concurrent.futures import ThreadPoolExecutor
from gc import collect
from hashlib import sha256
import json
from os import sched_getaffinity
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from socket import socket
from statistics import median
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic_ns, process_time_ns, thread_time_ns

from cryptogenesis import codec, native_federation as fed, wallet
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from qualification import committee_rotation_campaign as c, federation_schedule as schedule
from qualification import proof_components as proofs
from qualification.component_transport import ComponentHandler, ComponentPull, PageCache, SharedPageCache
from qualification.peer_tls_fixture import OBSERVER, lab_transport
from qualification.remote_component_consensus import RemoteComponentNode
from qualification.shared_proof_reservation import SharedProofReservation
from qualification.unified_network import verify_certified
from qualification.validation_transcendence import require
from qualification.wallet_journey import SealingFixture


FOLLOWERS = 4
BUDGET = 8 * 1024 * 1024
REPEATS = 8


class TimedCrypto(c.ComponentCrypto):
    signing_ns = 0

    def sign(self, key, message):
        start = thread_time_ns()
        try:
            return super().sign(key, message)
        finally:
            self.signing_ns += thread_time_ns() - start


class Views:
    """Independent keyless state for one reader, with each causal feed verified."""

    def __init__(self, geneses, library):
        self.crypto = TimedCrypto(library)
        self.chains = [c.StandardNativeLedger(genesis, self.crypto) for genesis in geneses]
        self.history = []
        for chain in self.chains:
            view = RotatingFederationHistory(chain, receipt_budget=8)
            for source in geneses:
                view.add_source(source)
            self.history.append(view)

    def relay(self, slot, block):
        # Slot 0 must verify the reserve preceding the incoming claim as well.
        kind = block["body"]["transactions"][0]["body"]["kind"]
        if kind == "domain_reserve":
            for view in self.history:
                view.append(slot, block)
        elif kind == "domain_claim":
            self.history[0].append(slot, block)

    def confirm(self, registry, cross):
        cut = fed.reconcile(self.chains, registry)
        require(cut["spendable"] == cut["supply"] == 2000 and cut["application_escrow"] == cut["in_transit"] == 0
                and cut["entitlements"]["settled"] == int(cross), "incorrect TEST supply or settlement")
        if not cross:
            require(self.chains[0]._state["accounts"]["bob"]["balance"] == 17, "payment did not arrive")
        return {"checkpoints": [c.checkpoint(chain) for chain in self.chains], "cut": cut}


def signed_fixture(geneses, registry, keys, library, cross):
    view = Views(geneses, library)
    seals = []
    started, wall = process_time_ns(), monotonic_ns()

    def certify(slot, item):
        parent = view.chains[slot]
        signer = SealingFixture(parent, tuple(sorted(parent._state["validators"])), keys[slot])
        signer.include(item)
        seal = signer.seals[0]
        view.chains[slot] = signer.ledger
        seals.append((slot, seal))
        block = seal["native_block"]
        view.relay(slot, block)
        return block

    if cross:
        outputs = [{"to": 1, "recipient": "alice", "amount": 17}]
        reserve = certify(0, schedule.sign(view.chains[0], keys[0], "domain_reserve", fed.reservation_payload(outputs)))
        identifier = fed.entitlement(reserve["body"]["transactions"][0]["body"], 0)
        claim = certify(1, schedule.sign(view.chains[1], keys[1], "domain_claim",
            dict(output=0, entitlement=identifier, receipt=fed.receipt(view.chains[0], reserve))))
        certify(0, schedule.sign(view.chains[0], keys[0], "domain_settle",
            dict(entitlement=identifier, receipt=fed.receipt(view.chains[1], claim))))
    else:
        certify(0, c.payment(view.chains[0], keys[0], 17))
    pin = view.confirm(registry, cross)
    return seals, pin, dict(producer_cpu_ns=process_time_ns()-started, producer_wall_ns=monotonic_ns()-wall,
                            signing_cpu_ns=view.crypto.signing_ns,
                            producer_verification_backend_cpu_ns=view.crypto.verification_backend_cpu_ns)


def site(root, slot, stack, library):
    """Two pinned providers. The first socket is bound but never listens."""
    names = [f"p{slot}-s{i}" for i in range(4)]
    sockets = [stack.enter_context(socket()) for _ in names]
    for listener in sockets:
        listener.bind(("127.0.0.1", 0))
    tls = lab_transport(root / f"tls-{slot}", dict(zip(names, [s.getsockname()[1] for s in sockets], strict=True)))
    raw, keys, *_ = c.fixture(c.ComponentCrypto(library), tls, names, incremental_payees=True,
                             eligibility_rules=c.election.COVERAGE_RULE)
    server = tls.server(names[1], sockets[1], ComponentHandler)
    stack.callback(server.server_close)
    thread = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": .025})
    thread.start()
    stack.callback(thread.join, 3)
    stack.callback(server.shutdown)
    return raw, keys, (server, tls.client(OBSERVER), {n: tls.endpoints[n] for n in names[:2]})


def reader(root, endpoints, client, pool, cache, requests, enabled):
    # Use the installed operator's full fetch path with the same bounded
    # discovery window and shared page cache. No voting role is started.
    node = object.__new__(RemoteComponentNode)
    node.identity, node.peer = "standby", None
    node._scope_ledger = node._scope = node._inbound_context = None
    node.discovery_offsets, node.initial_discovery_offset = {}, 0
    node.committee_transport, node.inventory_poll, node.coalesced_poll = None, False, True
    node.remote_endpoints, node.requests = endpoints, requests
    node.local_candidates = 0
    node.inbound = ComponentPull(client, PageCache(root), seal_cache=cache)
    node.shared_page_cache = cache if enabled else None
    node.shared_certified_pool = pool
    return node


def pss_kib():
    return next(int(row.split()[1]) for row in Path("/proc/self/smaps_rollup").read_text().splitlines()
                if row.startswith("Pss:"))


def measured(root, sites, geneses, registry, library, cross, fixture, enabled):
    seals, pin, signing = fixture
    views = [Views(geneses, library) for _ in range(FOLLOWERS)]
    fetch_ns = verify_ns = retain_ns = relay_ns = relay_bytes = 0
    histories = []
    with ExitStack() as stack:
        workers = stack.enter_context(ThreadPoolExecutor(max_workers=2))
        actors = {}
        for slot in sorted({s for s, _ in seals}):
            server, client, endpoints = sites[slot]
            folder = root / str(slot)
            pool = folder / "public"
            pool.mkdir(mode=0o700, parents=True)
            SharedProofReservation.create(pool, BUDGET)
            budget = stack.enter_context(closing(SharedProofReservation(pool, BUDGET)))
            cache = SharedPageCache(folder / "disposable")
            nodes = [reader(folder / f"private-cache-{i}", endpoints, client, pool, cache, workers, enabled)
                     for i in range(FOLLOWERS)]
            actors[slot] = (server, pool, budget, cache, nodes)

        # Clean previous trials outside both timing windows. Normal GC remains on.
        collect()
        start, wall = process_time_ns(), monotonic_ns()
        for step, (slot, seal) in enumerate(seals):
            server, pool, budget, cache, nodes = actors[slot]
            scope = proofs.anchor(views[0].chains[slot])
            where = root / str(slot) / f"height-{scope['height']}"
            histories.append((slot, where))
            t = process_time_ns()
            prepared = proofs.prepare({"source": "local-quorum", "seal": seal}, "seal", scope)
            budget.publish(where / "source", prepared)
            manifest = where / "source/manifest.json"
            if enabled:
                cache.announce(scope, manifest)
            retain_ns += process_time_ns()-t

            def serve(path, page, record, *, source=manifest, archive=pool, height=scope["height"]):
                if record is not None and int(record[1]) == height:
                    return source.read_bytes()[:-1]
                if page is not None:
                    return proofs.read_page(archive, page[1], proofs.PAGE_BYTES)

            server.component_read = serve
            for index, (node, view) in enumerate(zip(nodes, views, strict=True)):
                node.ledger = view.chains[slot]
                t = process_time_ns()
                received = next(node._fetch_peers(tuple(node.remote_endpoints), f"/certified/{scope['height']}"))
                fetch_ns += process_time_ns()-t
                t = process_time_ns()
                view.chains[slot] = verify_certified(node.ledger, received)
                require(received == seal, "changed seal in transport")
                verify_ns += process_time_ns()-t
                t = process_time_ns()
                budget.publish(where / f"reader-{index}",
                               proofs.prepare({"source": "peer-sync", "seal": received}, "seal", scope))
                retain_ns += process_time_ns()-t
            if cross and step < 2:
                t = process_time_ns()
                feed = root / f"feed-{step}.json"
                wallet.write_json(feed, {"slot": slot, "block": seal["native_block"]})
                relay_bytes += feed.stat().st_size
                for view in views:
                    row = wallet.read_json(feed)
                    view.relay(row["slot"], row["block"])
                relay_ns += process_time_ns()-t
        for view in views:
            require(view.confirm(registry, cross) == pin, "follower reconciliation mismatch")
        run_cpu = process_time_ns()-start
        latency = monotonic_ns()-wall
        pss = pss_kib()
        retained = sum(x[2].database.execute("SELECT reserved FROM budget").fetchone()[0] for x in actors.values())
        readers = [node for x in actors.values() for node in x[4]]
        metrics = {key: sum(node.inbound.metrics[key] for node in readers)
                   for key in ("requests", "body_bytes", "cache_hits", "bodies")}
        candidates = sum(node.local_candidates for node in readers)
        require(candidates == int(enabled)*len(seals)*FOLLOWERS, "unexpected local hit count")
        require(enabled or metrics["bodies"] >= len(seals)*FOLLOWERS, "missing TLS readback")
        cache_bytes = sum(p.stat().st_size for x in actors.values() for p in x[3].root.glob("*.bin"))
        for x in actors.values():
            for path in x[3].root.glob("*.bin"):
                path.unlink()
        # Exact cold fallback for the first seal with the primary still unavailable.
        # Timed separately from keyless replay and charged to the total.
        slot, expected = seals[0]
        server, pool, _, cache, nodes = actors[slot]
        first = histories[0][1] / "source"
        def serve_first(path, page, record):
            if record is not None and int(record[1]) == 1:
                return (first / "manifest.json").read_bytes()[:-1]
            if page is not None:
                return proofs.read_page(pool, page[1], proofs.PAGE_BYTES)

        server.component_read = serve_first
        collect()
        fallback, fallback_cpu = monotonic_ns(), process_time_ns()
        node = nodes[0]
        previous = node.inbound.metrics.copy()
        node.ledger = c.StandardNativeLedger(geneses[slot], c.ComponentCrypto(library))
        received = next(node._fetch_peers(tuple(node.remote_endpoints), "/certified/1"))
        checked = verify_certified(node.ledger, received)
        require(received == expected and checked.height == 1
                and node.inbound.metrics["bodies"] > previous["bodies"], "fallback did not retrieve a valid proof")
        fallback_cpu, fallback_ns = process_time_ns()-fallback_cpu, monotonic_ns()-fallback
        fallback_bytes = node.inbound.metrics["body_bytes"] - previous["body_bytes"]
    # New keyless verifier using only public inputs and no download caches.
    collect()
    cold, cold_cpu = monotonic_ns(), process_time_ns()
    restored = Views(geneses, library)
    for slot, where in histories:
        parent = restored.chains[slot]
        recovered = proofs.load(where / "reader-0", "seal", proofs.anchor(parent))["seal"]
        restored.chains[slot] = verify_certified(parent, recovered)
        restored.relay(slot, recovered["native_block"])
    require(restored.confirm(registry, cross) == pin, "cold public archive diverged")
    recovery_cpu, recovery_ns = process_time_ns()-cold_cpu, monotonic_ns()-cold
    return dict(mode="lookup" if enabled else "baseline", tls=metrics, local_candidates=candidates,
                sampled_process_pss_kib=pss, alternate_retrieval_ns=fallback_ns,
                alternate_retrieval_cpu_ns=fallback_cpu, alternate_tls_body_bytes=fallback_bytes,
                reserved_public_bytes=retained, disposable_bytes=cache_bytes, relay_record_bytes=relay_bytes,
                service_cpu_ns=run_cpu, fetch_cpu_ns=fetch_ns, follower_verify_cpu_ns=verify_ns,
                relay_cpu_ns=relay_ns, retain_cpu_ns=retain_ns, keyless_recovery_ns=recovery_ns,
                keyless_recovery_cpu_ns=recovery_cpu, verified_after_cache_loss=True,
                follower_crypto_calls=sum(view.crypto.verification_calls for view in views),
                follower_crypto_backend_ns=sum(view.crypto.verification_backend_cpu_ns for view in views),
                follower_crypto_hits=sum(view.crypto.verification_cache_hits for view in views),
                end_to_end_ns=latency+signing["producer_wall_ns"],
                total_cpu_ns=run_cpu+signing["producer_cpu_ns"]+recovery_cpu+fallback_cpu)


def trial(root, library, cross, repeat):
    with ExitStack() as stack:
        sites = [site(root, slot, stack, library) for slot in range(2)]
        registry, geneses = fed.partition([x[0] for x in sites], rotating=True)
        fixture = signed_fixture(geneses, registry, [x[1] for x in sites], library, cross)
        order = [bool((repeat+int(cross)) % 2), not bool((repeat+int(cross)) % 2)]
        results = [measured(root / str(int(enabled)), [x[2] for x in sites], geneses, registry,
                            library, cross, fixture, enabled) for enabled in order]
        for name in ("follower_crypto_calls", "follower_crypto_hits", "reserved_public_bytes", "relay_record_bytes",
                     "alternate_tls_body_bytes"):
            require(results[0][name] == results[1][name], "unmatched work: " + name)
        digest = sha256()
        for _, seal in fixture[0]:
            digest.update(codec.canonical(seal))
        return dict(repeat=repeat, signed_seals_sha256=digest.hexdigest(), terminal=fixture[1],
                    common=fixture[2], arms=results)


def run(library):
    require(len(sched_getaffinity(0)) == 1, "pin the diagnostic to one logical CPU with taskset")
    data = dict(scope="Signed in-process TEST. Pinned loopback, one unavailable provider. No site or live credit.",
                exclusions=["key generation, TLS setup, OS cold cache, WAN, live validator processes, vote journals",
                            "TLS body counts exclude protocol overhead. Relay bytes count one logical file per block.",
                            "RSS is the process high water across both arms. Disk counts are logical content only."],
                provider_sha256=sha256(library.read_bytes()).hexdigest(), followers=FOLLOWERS,
                repeats=REPEATS, outcomes={}, live_decision="HOLD",
                timing="Shared measured producer + per-arm service, keyless restore and one alternate retrieval. "
                       "p99 is the sample maximum. CPU phases can overlap. PSS samples include the harness.")
    for kind in ("local", "cross"):
        rows = []
        for i in range(REPEATS):
            with TemporaryDirectory(prefix="test-seal-cost-") as name:
                rows.append(trial(Path(name), library, kind == "cross", i))
        summary = {}
        for mode in ("baseline", "lookup"):
            arms = [arm for row in rows for arm in row["arms"] if arm["mode"] == mode]
            summary[mode] = dict(median_total_cpu_ns=median(a["total_cpu_ns"] for a in arms),
                                 p99_end_to_end_ns=max(a["end_to_end_ns"] for a in arms),
                                 max_keyless_recovery_ns=max(a["keyless_recovery_ns"] for a in arms),
                                 median_keyless_recovery_ns=median(a["keyless_recovery_ns"] for a in arms),
                                 max_alternate_retrieval_ns=max(a["alternate_retrieval_ns"] for a in arms),
                                 median_tls_body_bytes=median(a["tls"]["body_bytes"] for a in arms))
        base, after = summary["baseline"], summary["lookup"]
        checks = dict(cpu=after["median_total_cpu_ns"] < base["median_total_cpu_ns"],
                      tail=after["p99_end_to_end_ns"] <= base["p99_end_to_end_ns"],
                      keyless=after["max_keyless_recovery_ns"] <= base["max_keyless_recovery_ns"],
                      alternate=after["max_alternate_retrieval_ns"] <= base["max_alternate_retrieval_ns"])
        data["outcomes"][kind] = dict(summary=summary, pairs=rows, diagnostic_checks=checks,
                                      diagnostic_decision="PASS" if all(checks.values()) else "HOLD")
    data["combined_peak_rss_kib"] = getrusage(RUSAGE_SELF).ru_maxrss
    return data


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--libcrypto", required=True, type=Path)
    print(json.dumps(run(parser.parse_args().libcrypto), sort_keys=True, indent=2))
