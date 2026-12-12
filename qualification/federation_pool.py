"""Run ONE admitted disposable native TEST pool under its own site's custody.

The transport is an existing authenticated public drop per slot, replicated by
the enrolled sites. Only the slot owner can write it. The control barrier carries
public commitments. During isolation no foreign blocks are published or read.
A file barrier does not establish physical site independence or wall-clock trust.
Use scripts/scale_test/federation_stage.py for admission and resource profiling.
"""
from contextlib import ExitStack
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, monotonic_ns, sleep, time_ns

from cryptogenesis import codec, native_federation as fed, wallet
from . import committee_rotation_campaign as c, public_retention_profile, federation_rehearsal as rehearsal
from .federation_history_feed import FederationHistoryFeed
from .federation_schedule import check_draw, fixture, membership, reservation, sign, unique_members
from .validation_transcendence import require


def now():
    return time_ns() // 1_000_000


class Exchange:
    """Only public, immutable messages. Never replace an existing attempt."""

    def __init__(self, transport, run_id, slot, profile, expires, clock_uncertainty_ms):
        require(type(clock_uncertainty_ms) is int and clock_uncertainty_ms >= 0, "missing clock error budget")
        self.margin = (2 * clock_uncertainty_ms + 1) / 1000
        self.root = transport.resolve(strict=True) / run_id
        self.slot, self.profile, self.expires = slot, profile, expires
        self.own = self.root / f"pool-{slot}"
        self.own.mkdir(mode=0o700, parents=True, exist_ok=False)

    def wait(self, name):
        paths = [self.root / f"pool-{i}" / name for i in range(self.profile.pools)]
        while not all(p.is_file() for p in paths):
            require(now() < self.expires, "TEST window expired at the pool barrier")
            sleep(.25)
        return [wallet.read_json(path) for path in paths]

    def barrier(self, name, record):
        require(now() < self.expires, "TEST admission expired")
        wallet.write_json(self.own / name, record)
        return self.wait(name)

    def share(self, peer, first):
        # Use the original authenticated block, never a follower's private DB.
        for h in range(first, peer.chain.height + 1):
            folder = peer.archive / "seals" / f"{h:08d}"
            scope = wallet.read_json(folder / "manifest.json")["anchor"]
            block = c.proof_components.load(folder, "seal", scope)["seal"]["native_block"]
            wallet.write_json(self.own / f"block-{h}.json", block, max_bytes=peer.chain.round_envelope_budget)

    def receive(self, peer, feed, slot, start, end):
        last = None
        for height in range(start, end + 1):
            path = self.root / f"pool-{slot}" / f"block-{height}.json"
            block = wallet.read_json(path, max_bytes=peer.chain.round_envelope_budget)
            step = feed.position + 1
            wallet.write_json(peer.feed / f"{step:012d}.json", {"slot": slot, "block": block},
                              max_bytes=peer.chain.round_envelope_budget)
            require(feed.refresh() == step and not feed.blocked, "foreign certificate did not verify")
            last = block
        return last


def wait_verified(peer, position):
    def available():
        for role in peer.peers:
            data, *_ = peer.observer.read(peer.transport.endpoints[role], c.HEAD_PATH, 4096, c.MANIFEST_TYPE)
            if not data:
                return False
            status = codec.loads(data)
            if status.get("federation_hold") or status.get("federation_events") != position:
                return False
        return True
    peer.wait(available, "all local workers verified the public history feed")


def decide(peer, origin, block, incoming):
    """Decide the two entitlements once. Retrying a closed transfer must fail."""
    action = ("domain_claim", "domain_cancel") if incoming else ("domain_settle", "domain_refund")
    for offset, kind in enumerate(action):
        identifier = fed.entitlement(origin["body"]["transactions"][0]["body"], offset)
        proof = origin if incoming else block[offset]
        # The source chain is always foreign. Build the reference from the
        # exact action checkpoint already verified by the local history feed.
        history = peer.chain._rotating_federation_history
        chain_id = proof["body"]["chain_id"]
        source = next(x for x in history._sources.values() if x.chain_id == chain_id)
        payload = {"entitlement": identifier, "receipt": fed.receipt(source, proof)}
        if incoming:
            payload["output"] = offset
        peer.collect(sign(peer.chain, peer.keys, kind, payload), kind)
        duplicate = peer.submit(sign(peer.chain, peer.keys, kind, payload))
        require(duplicate["accepted"] is False, "duplicate settlement transition was accepted")
        peer.record_refusal(kind, duplicate)


def exercise(peer, plan, feed, exchange, profile):
    slot, count = exchange.slot, profile.pools
    before, after = (slot - 1) % count, (slot + 1) % count
    drill = rehearsal.rule(profile) if profile.members == 49 else None
    peer.plan = plan
    for role in peer.roles:
        peer.start(role)
    peer.wait(lambda: all(peer.status(role) for role in peer.roles), "start all TEST operators")
    while True:
        item = plan.intent(peer.chain)
        if item["body"]["kind"] == "domain_reserve":
            break
        peer.collect(item, "activate eligible membership")
    opening = c.checkpoint(peer.chain)
    ready = {"opening": opening, "ready_ms": now()}
    exchange.barrier("ready.json", ready)
    if drill:
        exchange.witness_event("isolated")
    link_down = now()
    sleep(exchange.margin)
    # No calls to the foreign transport until every planned election is done.
    reserve = peer.collect(item, "reserve for next pool")["native_block"]
    forecast = wallet.read_json(peer.archive / "rotation-preflight.json")
    start = forecast["rotations"][2]["height"] - 2
    end = forecast["rotations"][-1]["height"]
    while peer.chain.height < start:
        pending = plan.intent(peer.chain)
        if drill and peer.chain.height == drill["pause_parent"]:
            rehearsal.fault(peer, exchange, pending)
        else:
            peer.collect(pending, "local finality while disconnected")
    require(feed.position == 0 and not feed.blocked, "a foreign receipt entered the outage")
    if drill:
        require(all(peer.status(role)["tip"] == peer.chain.tip for role in peer.roles),
                "incomplete synchronization after quorum recovery")
        exchange.barrier("synchronized.json", {"start_after": start})
        sleep(exchange.margin)
    peer.duty_window = {"start_after_height": start, "start_utc_ms": now(),
                        "common_synchronized": sorted(peer.roles)}
    while peer.chain.height < end:
        peer.collect(plan.intent(peer.chain), "isolated native committee duty")
    window = peer.duty_window
    peer.duty_window = None
    window.update(end_utc_ms=now(), scheduled=sorted(peer.duty_scheduled),
                  performed=sorted(peer.duty_performed), certificate_included=sorted(peer.duty_included))
    require(window["common_synchronized"] == window["scheduled"] == window["performed"] == sorted(peer.roles)
            and feed.position == 0 and not feed.blocked, "unserved TEST role or unexpected remote data")
    wallet.write_json(peer.archive / "duty-coverage.json", window)
    peer.plan = None
    isolated = c.checkpoint(peer.chain)
    sleep(exchange.margin)
    exchange.barrier("closed.json", {"closed": isolated})
    if drill:
        exchange.witness_event("restored")
    link_up = now()
    if drill:
        sleep(exchange.margin)
        rehearsal.retire(peer, plan, forecast)
        end = peer.chain.height
    exchange.share(peer, 1)
    exchange.barrier("published.json", isolated)
    # Each pool needs two foreign prefixes and its own original reservation.
    # No source history after the reservation is needed to verify a claim.
    reserved_height = reserve["body"]["height"]
    previous = exchange.receive(peer, feed, before, 1, reserved_height)
    exchange.receive(peer, feed, slot, 1, reserved_height)
    wait_verified(peer, feed.position)
    decide(peer, previous, None, True)
    exchange.share(peer, end + 1)
    exchange.barrier("decisions.json", c.checkpoint(peer.chain))
    exchange.receive(peer, feed, after, reserved_height + 1 if after == before else 1, end)
    claim = exchange.receive(peer, feed, after, end + 1, end + 1)
    cancel = exchange.receive(peer, feed, after, end + 2, end + 2)
    wait_verified(peer, feed.position)
    decide(peer, reserve, (claim, cancel), False)
    terminal = c.checkpoint(peer.chain)
    records = peer.chain._state[fed.FIELD]
    require(sorted(r["status"] for r in records["outgoing"].values()) == ["refunded", "settled"]
            and sorted(r["status"] for r in records["incoming"].values()) == ["cancelled", "claimed"],
            "unresolved local TEST record")
    # Fresh keyless reconstruction authenticates every public block, with
    # an unavailable provider. Keep the local witness distinct from VAL-A.
    unavailable = sorted(peer.chain._state["validators"])[0]
    if drill:
        armed = exchange.prepare_cold(peer, unavailable, isolated, terminal)
    else:
        witness = c.witnessed_targets(peer.archive, peer.private, peer.chain.crypto, opening, terminal)
    peer.stop(unavailable)
    if drill:
        exchange.cold_trial(peer, unavailable, armed)
        # Keep the short-lived local checkpoint fresh after the external reply.
        witness = c.witnessed_targets(peer.archive, peer.private, peer.chain.crypto, opening, terminal)
    started = monotonic_ns() if drill else monotonic()
    peer.recover(witness, terminal)
    recovery_ms = ((monotonic_ns()-started + 999_999)//1_000_000 if drill else c.elapsed_ms(started))
    authenticated_at = now()
    if drill:
        exchange.restore_provider(peer, unavailable, terminal)
    restored = c.readback(peer.archive, terminal, federation_history=feed.history)
    require(restored.state == peer.chain.state, "terminal history reconstruction changed ownership")
    if drill:
        backup = rehearsal.backup_and_restore(peer.archive, terminal)
        wallet.write_json(peer.archive / "backup-restore.json", backup)
    return {"opening": opening, "isolated": isolated, "terminal": terminal, "link_down_ms": link_down,
            "link_up_ms": link_up, "recovery_ms": recovery_ms, "witness_verified_at_ms": authenticated_at,
            "verified_feed_events": feed.position, "recovered_keylessly": True, "slot": slot}


def run(archive, library, profile, slot, exchange, proof_bytes):
    """Called after authenticated prerequisite verification on the assigned host."""
    source, tree = c.source_identity()
    roles = profile.roles(slot)
    archive.mkdir(mode=0o700)
    with TemporaryDirectory(prefix="custody-", dir=archive.parent) as scratch, ExitStack() as stack:
        private = Path(scratch)
        tls, crypto, data = fixture(profile, slot, private, library)
        raw, keys, policies, evidence, records, population = data
        groups = exchange.barrier("enroll.json", {"genesis": raw, "members": membership(roles, policies, records, evidence),
                                                  "profile": asdict(profile), "source": source, "tree": tree})
        require(all(x["profile"] == asdict(profile) and x["source"] == source and x["tree"] == tree
                    and [r["role"] for r in x["members"]] == list(profile.roles(i))
                    for i, x in enumerate(groups)), "mismatched federation membership or source")
        require(unique_members(x["members"] for x in groups) == profile.members * profile.pools,
                "wrong number of distinct public identities")
        registry, geneses = fed.partition([x["genesis"] for x in groups], rotating=True)
        wallet.write_json(archive / "genesis.json", geneses[slot])
        chain = c.StandardNativeLedger(geneses[slot], crypto)
        directory = archive / "verified-feed"
        for index, genesis in enumerate(geneses):
            wallet.write_json(directory / f"genesis-{index}.json", genesis)
        feed = FederationHistoryFeed(directory, chain, receipt_budget=1024)
        pool = c.OperatorPool()
        stack.callback(pool.close)
        peer = c.Peers(archive, private, chain, keys, tls, library, stack, profile.members, False,
                       True, pool, True, True, proof_bytes, feed=directory)
        plan, _ = c.preflight(peer, policies, evidence, records, population, profile.epochs, profile.first_draw,
                              True, profile.committee, before_rotations=lambda parent: reservation(parent, keys),
                              after_rotations=(rehearsal.prepare_exit(peer, policies, evidence)
                                               if profile.members == 49 else None))
        local = wallet.read_json(archive / "rotation-preflight.json")
        draws = exchange.barrier("schedule.json", local)
        for index, draw in enumerate(draws):
            require(draw["chain_id"] == c.StandardNativeLedger(geneses[index], crypto).chain_id
                    and check_draw(profile, index, draw) == (profile.members, True),
                    "foreign TEST schedule cannot be admitted")
        # Pre-signed governance intents are fixed. No validator signing keys
        # remain in the driver. Workers lock their own retained journals.
        for role in roles:
            keys.pop(role)
        stack.enter_context(public_retention_profile.capture(peer))
        record = exercise(peer, plan, feed, exchange, profile)
    require(c.source_identity() == (source, tree) and now() < exchange.expires, "source drift or expired run")
    record.update(profile=asdict(profile), source=source, tree=tree, registry=registry,
                  run_id=exchange.root.name, network="TEST", production_authorized=False)
    wallet.write_json(archive / "federation.json", record)
    return record
