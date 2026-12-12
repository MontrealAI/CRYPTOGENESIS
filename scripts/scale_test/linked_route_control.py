"""Certify the same 20 TEST W1 sort locally and remotely on the proposed C1 allocation.

This two-pool integration control uses separate fixture IDs and consumes no
scheduled C1 offers. Its single administrator cannot provide live credit.
"""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now, process_time_ns as cpu

from cryptogenesis import ledger, linked_federation as linked, native_federation as fed, wallet
from cryptogenesis.linked_receipt import read
from qualification import committee_rotation_campaign as c, federation_schedule as schedule
from qualification.validation_transcendence import require
from sovereign_compute import native

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import busy_192 as busy
import linked_192 as c1
import linked_federation as route
import useful_pool as jobs
import useful_regression


def settle(offer, peers, relay):
    source, target = peers[offer["src"]], peers[offer["dst"]]
    name = offer["id"]
    remote = offer["route"] == "cross"
    require((source is not target) == remote, "wrong route")
    terms = c1.commission(offer, target.chain.genesis, expires=source.chain.height+15)
    stages = []
    start, before = now(), cpu()

    def put(pool, intent, label):
        tick, wire = now(), relay.bytes
        block = pool.collect(intent, label)
        split = now()
        relay.update(pool.slot, pool.chain.height)
        require(c.checkpoint(pool.chain) == c.checkpoint(relay.history._sources[pool.slot]), "relay divergence")
        stages.append(dict(stage=label, slot=pool.slot, height=pool.chain.height, tip=pool.chain.tip,
                           cert_ns=split-tick, relay_ns=now()-split, relay_bytes=relay.bytes-wire))
        return block

    def stage(person, action, payload):
        return put(source, jobs.command(source, person, action, payload), action)

    def balance(peer, actor):
        return peer.chain._state["accounts"][actor]["balance"]

    initial = balance(target, "bob")
    source_initial = balance(source, "bob")
    stage("alice", "job_commission", terms)
    funded = source.chain._state["compute"]["jobs"][name]
    require(funded["status"] == "open" and funded["escrow"] == 20, "missing funded obligation")
    task = c1.delivery(offer)
    offchain = c1.plan.deliver(task)
    delivery = dict(job=name, spec=task["spec"], evidence=task["evidence"])
    approved = dict(**delivery, verdict=task["verdict"])
    funding = funded["route"]["funding"] if remote else None
    stage("bob", "job_submit", dict(delivery, funding=funding) if remote else delivery)
    stage("inspector", "job_review", dict(approved, approve=True))
    stage("alice", "job_accept", approved)
    accepted = source.chain._state["compute"]["jobs"][name]
    block = stage("bob", "job_settle", linked.payout(name, accepted) if remote else dict(job=name))
    if remote:
        require(balance(source, "bob") == source_initial-6 and balance(target, "bob") == initial,
                "payout before claim")
        token = source.chain._state["compute"]["jobs"][name]["route"]["entitlement"]
        claim = dict(job=name, funding=funding, entitlement=token, output=0, receipt=fed.receipt(source.chain, block))
        decision = put(target, route.signed(target, "bob", "domain_claim", claim), "domain_claim")
        closure = dict(entitlement=token, receipt=fed.receipt(target.chain, decision))
        put(source, route.signed(source, "alice", "domain_settle", closure), "domain_settle")
        proof = read(relay.history, source.slot, name, funding)
        require(proof["payout_count"] == 1, "recipient cannot verify payout")
    require(balance(target, "bob") == initial + (20 if remote else 14), "wrong worker net")
    return dict(offer=offer, stages=stages, offchain_sort_ns=offchain, elapsed_ns=now()-start, cpu_ns=cpu()-before,
                funding=funding, confirmed=1)


def control(root, library):
    public = root/"history"
    public.mkdir(mode=0o700)
    profile = schedule.Profile(2, members=9, epochs=4)
    peers = [busy.Pool(root, library, profile, i, public) for i in range(2)]
    for p in peers:
        for name in ("inspector", "arbiter"):
            p.keys[name] = wallet.new_keys(p.crypto, ledger.PQ_ONLY_ALGORITHMS)
            p.raw["accounts"][name] = dict(policy=ledger.make_policy(p.keys[name].values()), balance=30)
            p.raw["accounts"]["alice"]["balance"] -= 30
        p.raw["native_compute"] = dict(profile=native.PROFILE, base_fee=3, fuel_price=1)
        p.raw = c1.configure(p.raw, 2)
    registry, geneses = fed.partition([p.raw for p in peers], rotating=True)
    duties = busy.prepare(peers, profile, geneses, "linked-w1-offline-1")
    relay = busy.Index(public, geneses, peers)
    busy.connect(peers, relay, registry)
    offers = [dict(id=sha256(("control-only-"+route).encode()).hexdigest(), src=0, dst=i, amount=20, route=route)
              for i, route in enumerate(("local", "cross"))]
    rows = [settle(e, peers, relay) for e in offers]
    exits = busy.retire(peers, relay)
    # Rebuild from the complete public native certificate stream under a fresh backend.
    index = busy.Index(public, geneses)
    for slot, height in relay.order:
        index.update(slot, height)
    observed = list(index.history._sources.values())
    require(index.hashes.digest() == relay.hashes.digest() and
            [c.checkpoint(x) for x in observed] == [c.checkpoint(p.chain) for p in peers] and
            c1.verify_payouts(observed, registry, offers) == 2, "keyless C1 control diverged")
    proof = read(index.history, 0, offers[1]["id"], rows[1]["funding"])
    return dict(scope="W1 sort on two nine-member rotating TEST fixtures", scheduled_c1_offers=0,
                live_credit=0, promotion=False, duties=duties, paid_exits=exits, events=rows,
                terminal=fed.reconcile(observed, registry), relay_sha256=index.hashes.hexdigest(), remote=proof)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("wheel", type=Path)
    cli.add_argument("--sha256", required=True)
    args = cli.parse_args()
    with TemporaryDirectory() as tmp, redirect_stdout(sys.stderr):
        useful_regression.check(args.wheel, args.sha256)
        record = control(Path(tmp), Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]))
    print(json.dumps(record, sort_keys=True, indent=2))
