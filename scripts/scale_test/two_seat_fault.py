"""Single local TEST read-loss diagnostic for the installed operator experiment.

python -I -B scripts/scale_test/two_seat_fault.py EMPTY_OUTPUT LAB.whl
Use an isolated Linux test directory on a disposable filesystem and the pinned
provider. This does not run a scale stage. No signer or state is duplicated.
"""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep


def worker():
    # Count existing installed reads by public route, without logging peers,
    # credentials, payloads or private state. No request or response changes.
    from qualification.component_transport import ComponentPull
    from qualification.component_operator import main
    original = ComponentPull.read

    def measured(self, endpoint, path, *args, **kwargs):
        result = original(self, endpoint, path, *args, **kwargs)
        for prefix, key in (("/proof-seal/", "discovery"), ("/proof-page/", "page")):
            if path.startswith(prefix):
                with self.lock:
                    for suffix, amount in (("_calls", 1), ("_bytes", len(result[0] or b""))):
                        self.metrics[key + suffix] = self.metrics.get(key + suffix, 0) + amount
        return result

    ComponentPull.read = measured
    sys.argv.pop(1)
    main()


def counters(p, roles):
    from cryptogenesis.wallet import read_json
    keys = ("discovery_calls", "discovery_bytes", "page_calls", "page_bytes", "cache_hits",
            "verification_calls", "verification_cache_hits", "verification_backend_cpu_ns")
    data = {}
    for role in roles:
        directory = p.state / role
        row = read_json(directory / "proof-metrics.json") | read_json(directory / "runtime-cpu.json")
        data[role] = {k: row.get(k, 0) for k in keys}
    return data


def deltas(before, after, roles):
    return {k: sum(after[r][k] - before[r][k] for r in roles) for k in before[roles[0]]}


def run(output, wheel):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from operator_replay import check, LAB, TREE, digest
    library = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]).resolve()
    check(wheel, library)
    from qualification import committee_rotation_campaign as c
    from qualification.operator_sync_lab import Service
    from cryptogenesis.wallet import read_json, write_json
    from qualification.validation_transcendence import require

    class MeasuredPeers(c.Peers):
        def command(self, role, **kwargs):
            base = super().command(role, **kwargs)
            return [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "worker",
                    *base[base.index("qualification.component_operator") + 1:]]

    output.mkdir(mode=0o700)
    receipt = dict(source=LAB, tree=TREE, script_sha256=digest(Path(__file__)), wheel_sha256=digest(wheel),
                   scope="TEST fault only. Two prospective voters and two matched direct controls. "
                         "One administration. No qualifying trial or promotion.", qualifying_trials=0)
    def save():
        (output / "fault.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")

    started = monotonic()
    with TemporaryDirectory(dir=output.parent) as tmp, ExitStack() as stack:
        private = Path(tmp)
        public = output / "public"
        public.mkdir()
        roles = tuple(f"seat-{i}" for i in range(9))
        transport = c.lab_transport(private / "transport", c.reserve(roles))
        crypto = c.ComponentCrypto(library)
        genesis, keys, policies, evidence, records, registry = c.fixture(
            crypto, transport, roles[:4], incremental_payees=True, committee_size=5,
            eligibility_rules=c.election.SINGLE_POOL_COVERAGE)
        chain = c.StandardNativeLedger(genesis, crypto)
        write_json(public / "genesis.json", genesis)
        p = MeasuredPeers(public, private, chain, keys, transport, library, stack, paged_contacts=9, batch_pages=False,
                          shared_public_proofs=True, bounded_follower_sync=True, capture_duties=True,
                          public_proof_reservation=335544320)
        plan, _ = c.preflight(p, policies, evidence, records, registry, 4, 5, True, 5)
        p.plan = plan
        draws = read_json(public / "rotation-preflight.json")["rotations"]
        incoming = sorted(draws[2]["incoming"])
        require(len(incoming) == 5 and set(incoming).isdisjoint(draws[2]["outgoing"]), "no five-seat handoff")
        leader = c.leader(tuple(incoming), 0, 22)
        targets = sorted(set(incoming) - {leader})[:2]
        controls = sorted(set(incoming) - set(targets))[:2]
        measured = targets + controls
        receipt.update(targets=targets, controls=controls, selected_before_start=True, quorum=4)
        save()
        service = Service(p)

        def start(role):
            # Four outgoing members publish the public manifests. The two
            # designated followers consume them. The other three use mTLS.
            os.environ["SOV_DISPOSABLE_OPERATOR_LAB"] = "shared" if (
                role in targets or role not in incoming) else "direct"
            try:
                p.start(role)
            finally:
                os.environ.pop("SOV_DISPOSABLE_OPERATOR_LAB")

        for role in roles:
            start(role)
        p.wait(lambda: all(p.status(r) for r in roles), "all nine local operators")
        pids = {r: p.peers[r].pid for r in targets}
        consumers, decisions = {}, []
        for height in range(1, 23):
            parent = p.chain
            item = plan.intent(parent)
            if height == 17:
                before = counters(p, measured)
            if height == 20:
                middle = counters(p, measured)
                receipt["same_seals_h17_19"] = {name: deltas(before, middle, group)
                                               for name, group in (("shared", targets), ("direct", controls))}
                receipt["cached_before_loss"] = consumers
                require(all(any(r in consumers[h] for h in (17,18,19)) for r in targets),
                        "both designated voters must have used the service")
                service.lose(p)
                receipt["service_lost_at_tip"] = p.chain.height
                save()
            if height == 22:
                # Separate negative control, only after proving both voted
                # through service loss without replacing either process.
                for role in targets:
                    p.stop(role)
                require(len(set(incoming) & p.peers.keys()) == 3, "expected three active voters")
                beginning = monotonic()
                require(p.submit(item, role=leader)["accepted"], "failed to queue the quorum probe")
                sleep(2)
                require(all(p.status(role).get("height") == 21 for role in p.peers), "unsafe quorum progress")
                receipt["below_quorum"] = {"available": 3, "elapsed_ms": c.elapsed_ms(beginning),
                                           "height_before": 21, "height_after": 21}
                for role in targets:
                    start(role)
                seal = p.collect(item, "resume the same queued motion", already_submitted=beginning)
            else:
                seal = p.collect(item, "two-seat read failover")
            if height < 20:
                if height >= 17:
                    consumers[height] = [r for r in targets if (service.root / f"accepted-{height}-{r}").exists()]
                service.observe(p.chain)
            else:
                require(service.child is None and not service.root.exists(), "read service returned unexpectedly")
            if height == 20:
                require(p.chain.quorum == 4 and sorted(p.chain._state["validators"]) == incoming,
                        "wrong active committee")
                require(all(p.status(r)["active"] and p.status(r)["tip"] == p.chain.tip for r in targets),
                        "fallback failed to activate both seats")
                after = counters(p, measured)
                receipt["handoff_h20_fallback"] = {r: deltas(middle, after, [r]) for r in targets}
                require(all(row["discovery_bytes"] > 0 for row in receipt["handoff_h20_fallback"].values()),
                        "missing authenticated peer fallback")
            if height >= 21:
                scheduled, verified, included = c.retain_duties(public, p.state, parent, seal)
                journal = read_json(public / "duties" / f"{height:08}.json")
                decisions.append({"height": height, "performed": sorted(verified), "included": included,
                                  "target_outboxes": sorted(set(targets) & journal["performed_outbox"].keys())})
                receipt["decisions"] = decisions
                if height == 21:
                    receipt["same_processes_through_vote"] = all(p.peers[r].pid == pids[r] for r in targets)
                    require(receipt["same_processes_through_vote"], "second signer detected")
                save()
                require(set(scheduled) == verified == set(incoming) and len(included) >= 4
                        and set(targets) <= journal["performed_outbox"].keys(), "missing genuine duties")
        terminal = c.checkpoint(p.chain)
        require(c.readback(public, terminal).tip == p.chain.tip, "terminal keyless replay diverged")
        receipt.update(keyless_checkpoint=terminal, elapsed_ms=c.elapsed_ms(started), service_loss_pass=True)
        save()


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        worker()
    else:
        run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
