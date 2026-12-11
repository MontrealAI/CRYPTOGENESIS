"""Operate two rotating TEST domains on separate signer processes under pinned mTLS."""

from argparse import ArgumentParser
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from resource import RUSAGE_CHILDREN, RUSAGE_SELF, getrusage
from tempfile import TemporaryDirectory
from time import monotonic, process_time_ns

from cryptogenesis import codec, ledger, native_federation as federation, wallet
from cryptogenesis import native_committee_handoff as election
from cryptogenesis import validator_registry_governance as governance
from cryptogenesis.validator_registry import committee_ordinals
from sovereign_compute import native as compute

from . import committee_rotation_campaign as campaign
from .component_consensus import ComponentCrypto
from .component_operator import HEAD_PATH, MANIFEST_TYPE
from .consensus_scale_ramp import checkpoint, source_identity
from .federation_history_feed import FederationHistoryFeed
from .guardian_genesis import reserve, witnessed_targets
from .peer_tls_fixture import lab_transport
from .unified_rules import StandardNativeLedger
from .validation_transcendence import elapsed_ms, require


def signed(peer, kind, payload, actor="alice"):
    body = peer.chain.transaction(kind, actor, payload)
    return ledger.envelope(body, wallet.sign_message(peer.chain.crypto, peer.keys[actor], ledger.tx_message(body)))


def govern(peer, change, evidence, members=None):
    if members is None:
        members = sorted(peer.chain.state["validators"])
    return campaign.envelope(peer.chain, change, members, evidence, peer.keys, peer.tls)


def add_event(directory, slot, block, position, budget):
    wallet.write_json(directory / f"{position:012d}.json", {"slot": slot, "block": block}, max_bytes=budget)


def have_feed(peer, position):
    for role in peer.peers:
        data, *_ = peer.observer.read(peer.transport.endpoints[role], HEAD_PATH, 4096, MANIFEST_TYPE)
        if data is None or codec.loads(data)["federation_events"] != position:
            return False
    return True


def job_offers():
    evidence = codec.digest("rotating-federation-live", "TEST work evidence")
    verdict = codec.digest("rotating-federation-live", evidence)
    job = {"job": "federation-control"}
    agreement = {**job, "spec": codec.digest("rotating-federation-job", job)}
    return (
        ("job_commission", "alice", {**agreement, "worker": "bob", "reviewer": campaign.payee("seat-0"),
                                    "arbiter": campaign.payee("seat-1"), "amount": 15, "expires": 250}),
        ("job_submit", "bob", {**agreement, "evidence": evidence}),
        ("job_review", campaign.payee("seat-0"),
         {**agreement, "evidence": evidence, "verdict": verdict, "approve": True}),
        ("job_accept", "alice", {**agreement, "evidence": evidence, "verdict": verdict}),
        ("job_settle", "bob", job),
    )


def compute_genesis(genesis):
    configured = deepcopy(genesis)
    configured["native_compute"] = {"profile": compute.PROFILE, "base_fee": 1, "fuel_price": 1}
    accounts = configured["accounts"]
    for role in ("bob", campaign.payee("seat-0")):
        # The worker and reviewer pay their own Compute fees in the TEST fixture.
        accounts["alice"]["balance"] -= 50
        accounts[role]["balance"] += 50
    return configured


def exercise(peers, fixtures, archive, registry, crypto):
    journals = [archive / "causal-history", *(peer.feed for peer in peers)]
    positions = dict.fromkeys(journals, 0)
    for slot, peer in enumerate(peers):
        for journal in journals:
            wallet.write_json(journal / f"genesis-{slot}.json", peer.chain.genesis)
    index = FederationHistoryFeed(journals[0], peers[0].chain, receipt_budget=1024)
    index.history.bind(peers[1].chain)

    for peer, fixture in zip(peers, fixtures):
        for role in fixture[2]:
            if role in peer.transport.endpoints:
                peer.start(role)
    blocked = []
    for peer in peers:
        peer.wait(lambda: all(peer.status(role) for role in peer.peers), "operator startup")

    def keep(journal, slot, block):
        positions[journal] += 1
        add_event(journal, slot, block, positions[journal], peers[slot].chain.round_envelope_budget)

    def finalize(slot, item, label, *, linked=True):
        peer = peers[slot]
        block = peer.collect(item, label)["native_block"]
        keep(journals[0], slot, block)
        index.refresh()
        require(index.position == positions[journals[0]], "live authenticated certificate did not replay")
        keep(peer.feed, slot, block)
        other = peers[1 - slot]
        if linked:
            keep(other.feed, slot, block)
        else:
            blocked.append((other.feed, slot, block))
        return block

    populations = []
    for slot, (peer, fixture) in enumerate(zip(peers, fixtures)):
        _, _, policies, evidence, records, population = fixture
        for role in sorted(records.keys() - peer.chain.state["validators"].keys()):
            change = {"kind": governance.REGISTER, "role": role, "prior_registry": population.summary,
                      "proof": population.prove_role(role), "signing_policy": policies[role],
                      "operator": records[role]["operator"], "operator_evidence": evidence[role],
                      "payee": campaign.payee(role)}
            finalize(slot, govern(peer, change, evidence), f"governed join {role}")
            population = population.add(records[role])
            require(peer.status(role)["active"] is False, "eligible role voted before assignment")
        populations.append(population)
    for peer in peers:
        peer.wait(lambda: have_feed(peer, positions[peer.feed]), "verified feed startup")

    a, b = peers
    earlier = checkpoint(a.chain)
    window_starts = [len(peer.receipts) for peer in peers]
    started = monotonic()
    offer = signed(a, "domain_reserve", federation.reservation_payload(
        [{"to": 1, "recipient": "alice", "amount": 17}]))
    reserved = finalize(0, offer, "fund isolated cross-cluster transfer", linked=False)
    entitlement = federation.entitlement(offer["body"], 0)
    old_ref = federation.receipt(a.chain, reserved)
    claim = {"entitlement": entitlement, "output": 0, "receipt": old_ref}
    refusal = b.submit(signed(b, "domain_claim", claim))
    require(not refusal["accepted"], "receiver accepted a missing foreign checkpoint")
    for slot, peer in enumerate(peers):
        finalize(slot, peer.transfer(1), "unrelated local payment while disconnected", linked=False)

    _, _, policies, evidence, records, _ = fixtures[0]
    population = populations[0]
    outgoing = set(a.chain.state["validators"])
    change = {"kind": election.COMMIT, "selection_epoch": 1, "committee_size": 4,
              "sizing_evidence": codec.digest("rotating-federation-live-size", 4)}
    # Select a reproducible disjoint TEST handoff before signing or committing any entropy.
    for attempt in range(4096):
        change["seed"] = f"{attempt:064x}"
        seed = election.prepare_entropy(a.chain, a.chain.state, change)["pending_entropy"]
        ranks = committee_ordinals(population.summary, 4, chain_id=a.chain.chain_id, parent=seed["parent"],
                                   policy=seed["policy"], epoch=1, seed=seed["seed"])
        proofs = [population.prove(rank) for rank in ranks]
        incoming = {p["member"]["role"] for p in proofs}
        if incoming.isdisjoint(outgoing):
            break
    else:
        raise ledger.LedgerError("TEST fixture did not choose a disjoint committee within its selection budget")
    finalize(0, govern(a, change, evidence), "certify TEST entropy", linked=False)
    change = {"kind": election.ROTATE, "selection_epoch": 1, "proofs": proofs,
              "members": {role: {"policy": policies[role], "payee": campaign.payee(role)} for role in incoming}}
    boundary = finalize(0, govern(a, change, evidence, incoming), "certify disjoint handoff", linked=False)
    require(set(boundary["certificate"]).issubset(outgoing) and set(a.chain.state["validators"]) == incoming,
            "handoff was not certified by its outgoing committee")
    retire = sorted(outgoing)[0]
    a.stop(retire)
    change = {"kind": governance.EXIT, "role": retire, "prior_registry": population.summary,
              "proof": population.prove_role(retire), "signing_policy": policies[retire]}
    finalize(0, govern(a, change, evidence), "retire parked validator", linked=False)
    for slot, peer in enumerate(peers):
        for phase, role, inputs in job_offers():
            finalize(slot, signed(peer, "compute", {"action": phase, "input": inputs}, actor=role),
                     phase + " while disconnected", linked=False)

    post_offer = signed(a, "domain_reserve", federation.reservation_payload(
        [{"to": 1, "recipient": "alice", "amount": 3}]))
    post_block = finalize(0, post_offer, "certify reserve with incoming committee", linked=False)
    require(set(post_block["certificate"]).issubset(incoming), "wrong post-handoff certifiers")
    disconnected_ms = elapsed_ms(started)
    duties = []
    for slot, (peer, start) in enumerate(zip(peers, window_starts)):
        blocks = peer.receipts[start:]
        votes = {name for block in blocks for family in ("prevote_signers", "precommit_signers", "application_signers")
                 for name in block[family]}
        included = {name for block in blocks for name in block["application_signers"]}
        duties.append({"slot": slot, "blocks": len(blocks), "verified_duty_roles": sorted(votes),
                       "certificate_included_roles": sorted(included)})
    reconnect = monotonic()
    for journal, slot, block in blocked:
        keep(journal, slot, block)
    for peer in peers:
        peer.wait(lambda: have_feed(peer, positions[peer.feed]), "verified foreign catch-up")
    catchup_ms = elapsed_ms(reconnect)
    new_ref = federation.receipt(a.chain, post_block)
    traces = []
    for item, reference in [(offer, old_ref), (post_offer, new_ref)]:
        identifier = federation.entitlement(item["body"], 0)
        claim = {"entitlement": identifier, "output": 0, "receipt": reference}
        lookup_started = process_time_ns()
        require(index.history.resolve(b.chain, reference, "domain_reserve") == (0, item["body"]),
                "cached lookup disagrees with certified action")
        lookup_us = (process_time_ns() - lookup_started) // 1000
        forged = {**claim, "receipt": {**reference, "epoch": reference["epoch"] + 1}}
        require(not b.submit(signed(b, "domain_claim", forged))["accepted"], "live receiver accepted wrong epoch")
        received = finalize(1, signed(b, "domain_claim", claim), "claim after reconnect")
        require(not b.submit(signed(b, "domain_claim", claim))["accepted"], "duplicate live claim accepted")
        b.wait(lambda: have_feed(b, positions[b.feed]), "claim retained across receiver pool")
        a.wait(lambda: have_feed(a, positions[a.feed]), "claim reached source pool")
        finalize(0, signed(a, "domain_settle", {"entitlement": identifier,
                                              "receipt": federation.receipt(b.chain, received)}),
                 "close exactly once on source")
        traces.append({"amount": codec.loads(item["body"]["payload"]["outputs"])[0]["amount"],
                       "epoch": reference["epoch"],
                       "height": reference["height"], "receipt_bytes": len(codec.canonical(reference)),
                       "cached_lookup_cpu_us": lookup_us})
    reconciled = federation.reconcile([peer.chain for peer in peers], registry)
    require(reconciled["spendable"] == registry["supply"] and reconciled["in_transit"] == 0
            and reconciled["application_escrow"] == 0
            and reconciled["entitlements"]["settled"] == len(traces), "TEST conservation or exactly once failed")

    final = checkpoint(a.chain)
    witnesses = witnessed_targets(a.archive, a.private, crypto, earlier, final)
    a.stop(sorted(incoming)[0])
    recovery_began = monotonic()
    a.recover(witnesses, final)
    recovery_ms = elapsed_ms(recovery_began)
    role = sorted(incoming)[0]
    restart = monotonic()
    a.start(role)
    a.wait(lambda: a.status(role).get("tip") == final["tip"], "cold validator restart")
    restart_ms = elapsed_ms(restart)
    replay_started = monotonic()
    copy = StandardNativeLedger(peers[0].chain.genesis)
    rebuilt = FederationHistoryFeed(journals[0], copy, receipt_budget=1024)
    rebuilt.catch_up()
    require(rebuilt.position == positions[journals[0]], "keyless archive lacks a certified history event")
    chains = [campaign.readback(peer.archive, checkpoint(peer.chain), federation_history=rebuilt.history)
              for peer in peers]
    require([chain.state for chain in chains] == [peer.chain.state for peer in peers]
            and federation.reconcile(chains, registry) == reconciled, "terminal ownership or supply replay differs")
    return {"overlapping_closed_link_ms": disconnected_ms, "verified_feed_catchup_ms": catchup_ms,
            "reconnect_to_recovery_start_ms": round((recovery_began - reconnect) * 1000),
            "recovery_one_provider_offline_ms": recovery_ms, "validator_restart_ms": restart_ms,
            "terminal_keyless_replay_ms": elapsed_ms(replay_started), "joined_pools": [p.summary["count"] for p in populations],
            "retired": retire, "handoff_height": boundary["body"]["height"], "outgoing": sorted(outgoing),
            "incoming": sorted(incoming), "transfers": traces, "reconciled": reconciled,
            "feed_events": positions[journals[0]], "closed_link_funded_jobs_settled": 2, "closed_link_duties": duties,
            "missing_checkpoint_refusal": refusal}


def run(archive, library):
    source, tree = source_identity()
    archive.mkdir(mode=0o700)
    loopback = Path("/sys/class/net/lo/statistics/rx_bytes")
    received = int(loopback.read_text())
    with TemporaryDirectory(prefix="rotating-federation-", dir=archive.parent) as directory, ExitStack() as stack:
        private = Path(directory)
        crypto = ComponentCrypto(library)
        seats = [tuple(f"seat-{n}" for n in range(count)) for count in (8, 5)]
        transports = [lab_transport(private / f"transport-{slot}", reserve(roles)) for slot, roles in enumerate(seats)]
        fixtures = [campaign.fixture(crypto, transport, seats=roles) for transport, roles in zip(transports, seats)]
        registry, geneses = federation.partition([compute_genesis(fixture[0]) for fixture in fixtures], rotating=True)
        peers = []
        for slot, (genesis, roles, transport, fixture) in enumerate(zip(geneses, seats, transports, fixtures)):
            output = archive / f"domain-{slot}"
            wallet.write_json(output / "genesis.json", genesis)
            chain = StandardNativeLedger(genesis, crypto)
            peers.append(campaign.Peers(output, private / f"domain-{slot}", chain, fixture[1], transport, library,
                                        stack, seats=roles, feed=private / f"feed-{slot}"))
        report = exercise(peers, fixtures, archive, registry, crypto)
    usage = getrusage(RUSAGE_CHILDREN)
    own = getrusage(RUSAGE_SELF)
    require(source_identity() == (source, tree), "live qualification source changed")
    report.update(source=source, tree=tree, scope="valueless TEST under one host and administrator",
                  peak_child_rss_kib=usage.ru_maxrss,
                  total_cpu_ms=round((usage.ru_utime + usage.ru_stime + own.ru_utime + own.ru_stime) * 1000),
                  loopback_rx_bytes=int(loopback.read_text()) - received,
                  domains=[{"blocks": peer.receipts, "transport": peer.observer.metrics}
                                                         for peer in peers])
    wallet.write_json(archive / "report.json", report)
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--libcrypto", type=Path, required=True)
    args = parser.parse_args()
    print(codec.canonical(run(args.archive, args.libcrypto.resolve(strict=True))).decode("ascii"))


if __name__ == "__main__":
    main()
