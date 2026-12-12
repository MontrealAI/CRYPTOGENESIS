"""Opt-in rotating TEST rehearsals. No enrollment, release or monetary authority."""
from hashlib import sha256
from time import monotonic, sleep, time_ns
import shutil

from cryptogenesis import wallet
from . import committee_rotation_campaign as c
from .committee_test_transport import permanently_exited
from .federation_history_feed import FederationHistoryFeed
from .validation_transcendence import require

STEPS = (2, 4, 8)
TAG = "rotating-test-49-v1"


def rule(profile):
    """49 is a benchmark input. Committee sizes and population remain independent."""
    require(profile.pools in STEPS and profile.members == 49 and profile.epochs == 160
            and (profile.founders, profile.first_draw, profile.committee) == (4, 5, 5),
            "different TEST rehearsal profile")
    opening = 2 * (profile.members - profile.founders)
    last = opening + 9 + 2 * (profile.epochs - 2)
    return dict(schema=TAG, sites_minimum=2, opening=opening, reserve=opening+1,
                pause_slot=0, pause_parent=opening+3, voters_during_pause=3, quorum=4,
                progress_without_quorum=0, healthy_transfer=opening+4, disjoint_cutover=opening+6,
                duty_first=opening+10, duty_last=last, duties=profile.count,
                scheduled=profile.members, simultaneous=profile.members, performers=profile.members,
                exit=last+1, claim=last+2, cancel=last+3, settle=last+4, refund=last+5,
                settlement_test=17, refund_test=3, supply_test=profile.pools*c.SUPPLY,
                independent_replay=True, signer_free_restore=True)


def prepare_exit(peers, policies, evidence):
    """Stage a valid departure while signing material is still local to fixture setup."""
    def extend(chain, registry, stage):
        active = sorted(chain._state["validators"])
        role = min(r for r in peers.roles if r not in active and
                   chain._state["accounts"][c.payee(r)]["balance"] > 0)
        change = dict(kind=c.registry_governance.EXIT, role=role, prior_registry=registry.summary,
                      proof=registry.prove_role(role), signing_policy=policies[role])
        stage(c.envelope(chain, change, active, evidence, peers.keys, peers.tls))
        require(permanently_exited(chain, role), "projected exit missing")
        return dict(role=role, height=chain.height, tip=chain.tip)
    return extend


def now():
    return time_ns() // 1_000_000


def fault(peer, exchange, item):
    """Only control acknowledgements cross the witness channel, never settlement proofs."""
    active = sorted(peer.chain._state["validators"])
    parent = c.checkpoint(peer.chain)
    require(len(active) == 5 and peer.chain.quorum == 4 and item["body"]["kind"] == "transfer",
            "unexpected subquorum cut")
    paused = exchange.slot == 0
    if paused:
        leader = c.leader(tuple(active), 0, peer.chain.height+1)
        stopped = sorted(set(active)-{leader})[:2]
        for role in stopped:
            peer.stop(role)
        started = monotonic()
        require(peer.submit(item, role=leader)["accepted"], "paused TEST offer not queued")
        lost = now()
    exchange.barrier("pause.json", {"parent": parent, "paused": paused})
    sleep(exchange.margin)
    if not paused:
        peer.collect(item, "healthy local finality during another pool's quorum loss")
    exchange.barrier("healthy.json", {"checkpoint": c.checkpoint(peer.chain)})
    if paused:
        sleep(exchange.margin)
        observed = {r: peer.status(r) for r in peer.peers}
        require(len(set(active) & set(observed)) == 3 and all(
                row["height"] == parent["height"] and row["tip"] == parent["tip"]
                for row in observed.values()), "progress or drift below quorum")
        restored = now()
        wallet.write_json(peer.archive / "quorum-hold.json", dict(
            parent=parent, stopped=stopped, lost_ms=lost, restored_ms=restored,
            remaining=sorted(set(active)-set(stopped)), pending_tip=peer.plan.tips[peer.chain.height+1]))
        for role in stopped:
            peer.start(role)
        peer.collect(item, "resume the identical queued payment", already_submitted=started)


def retire(peer, plan, forecast):
    """Fence a paid, inactive performer after the shared window on the same history."""
    cut = forecast["exit"]
    role = cut["role"]
    state = peer.chain._state
    prior = state["accounts"][c.payee(role)]["balance"]
    require(role in peer.duty_performed and role not in state["validators"] and prior > 0,
            "departure was not a paid inactive performer")
    client = c.ComponentPull(peer.transport.client(role), peer.observer.cache)
    probe = peer.transport.endpoints[min(state["validators"])]
    require(client.read(probe, c.HEAD_PATH, 4096, c.MANIFEST_TYPE)[0] is not None,
            "cannot establish pre-exit access")
    peer.stop(role)
    # Freeze the independently verified parent for the denial-only child.
    peer.track_public_prefix = False
    peer.plan = plan
    peer.collect(plan.intent(peer.chain), "retire paid standby after the common window")
    peer.plan = None
    require(peer.chain.tip == cut["tip"] and peer.chain.height == cut["height"]
            and permanently_exited(peer.chain, role)
            and peer.chain._state["accounts"][c.payee(role)]["balance"] == prior
            and client.read(probe, c.HEAD_PATH, 4096, c.MANIFEST_TYPE)[0] is None
            and peer.observer.read(probe, c.HEAD_PATH, 4096, c.MANIFEST_TYPE)[0] is not None,
            "exit or credential fence failed")
    peer.record_refusal("retired TLS leaf", dict(accepted=False, certified_height=peer.chain.height))
    for label, proof in (("import exit", peer.retained_proof()), ("durable exit", None)):
        peer.require_refusal(label, peer.retirement_attempt(role, proof, True), "certified retirement")
    cold = c.run_command(peer.command(role), capture_output=True, timeout=100)
    peer.require_refusal("cold exit", cold, "certified retirement")


def public_files(root):
    """Only the public genesis, component proofs and dependency feed enter the backup."""
    yield root / "genesis.json"
    for name in ("seals", "verified-feed"):
        directory = root / name
        require(directory.is_dir() and not directory.is_symlink(), "missing public archive")
        for path in sorted(directory.rglob("*")):
            require(not path.is_symlink(), "backup cannot follow links")
            if path.is_file():
                yield path


def inventory(root):
    digest = sha256(b"rotating-test-public-backup-v1\0")
    size = 0
    for path in public_files(root):
        require(path.is_file() and not path.is_symlink(), "invalid public proof")
        data = path.read_bytes()
        digest.update(path.relative_to(root).as_posix().encode() + b"\0" + sha256(data).digest())
        size += len(data)
    return dict(backup_sha256=digest.hexdigest(), bytes=size)


def restore(backup, pinned, terminal):
    require(inventory(backup) == pinned, "public backup differs from retained pin")
    chain = c.StandardNativeLedger(wallet.read_json(backup / "genesis.json"))
    feed = FederationHistoryFeed(backup / "verified-feed", chain, receipt_budget=1024)
    feed.catch_up()
    require(not feed.blocked, "backup dependency feed rejected")
    return c.readback(backup, terminal, federation_history=feed.history)


def backup_and_restore(archive, terminal):
    original = inventory(archive)
    backup = archive / "public-backup"
    backup.mkdir(mode=0o700)
    for path in public_files(archive):
        dest = backup / path.relative_to(archive)
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    started = monotonic()
    restored = restore(backup, original, terminal)
    require(c.checkpoint(restored) == terminal, "restored checkpoint changed")
    return dict(**original, restore_ms=c.elapsed_ms(started), checkpoint=terminal, native_signer=False)
