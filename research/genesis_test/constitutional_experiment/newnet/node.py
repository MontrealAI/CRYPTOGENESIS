"""Bounded TEST workload. Common administration, four separate Linux processes.

Only public records are exchanged between peers. Local authorization and vote locks are
durable on one volume. This exercise never admits a live chain or an external
signer. An unavailable quorum stalls instead of lowering any threshold.
"""
import argparse
import json
import os
from pathlib import Path
import secrets
from time import sleep

from cryptogenesis.codec import canonical, loads
from cryptogenesis.ledger import Ledger, envelope, tx_message, block_id
from . import profile as p, mandate, program, osaka, peer
from .custody import LocalSeat, publish, require, roles

END = 12
BOUNDARY = "isolated-test-common-administration"
WITNESS = b"SOVEREIGN/v888/isolated-test-checkpoint/1\x00"
ENROLL = b"SOVEREIGN/v888/isolated-test-enroll/1\x00"


def read(path):
    return loads(path.read_bytes())


def available(path):
    if path.is_file():
        return True
    raw = fetch(path.name)
    if raw is None:
        return False
    require(canonical(loads(raw)) == raw, "unexpected public record format")
    publish(path, raw)
    return True


def wait(path):
    while not available(path):
        sleep(.08)
    return read(path)


def create_context(exchange, seat, data):
    path = exchange / "experiment.json"
    if not path.exists() and seat == p.NODES[0]:
        if (data / "experiment.json").is_file():
            publish(path, (data / "experiment.json").read_bytes())
        else:
            require(not any(exchange.iterdir()) and not any(data.iterdir()),
                    "use empty volumes for a distinct experiment")
            publish(path, canonical({"network": p.NAME + secrets.token_hex(16), "purpose": BOUNDARY,
                                     "build": p.build_pin(), "edition": mandate.R311}))
    c = wait(path)
    require(c == {"network": c["network"], "purpose": BOUNDARY, "build": p.build_pin(),
                  "edition": mandate.R311}, "unrecognized experiment context")
    return c


def enroll(seat, data, wrapping, exchange):
    c = create_context(exchange, seat, data)
    card = exchange / (seat + ".json")
    origin = exchange / "genesis.json"
    new = not (data / "vault").exists()
    if new:
        require(not card.exists() and not available(origin), "signer recovery required, never replace in place")
    signer = LocalSeat(seat, data, wrapping, initialize=new)
    publish(data / "experiment.json", canonical(c))
    publish(card, canonical(signer.policies))
    policies = {}
    if seat == p.NODES[0]:
        cards = {node: wait(exchange / (node + ".json")) for node in p.NODES}
        publish(exchange / "members.json", canonical(cards))
    cards = wait(exchange / "members.json")
    require(set(cards) == set(p.NODES) and cards[seat] == signer.policies, "local identity mismatch")
    for node, row in cards.items():
        require(set(row) == set(roles(node)), "public roster differs")
        policies.update(row)
    genesis = p.construct(c["network"], policies, p.sha(canonical(c)))
    ledger = Ledger(genesis, signer.crypto)
    if seat == p.NODES[0]:
        publish(origin, canonical(genesis))
    require(canonical(wait(origin)) == canonical(genesis), "conflicting origin")
    signer.bind(ledger.chain_id)
    publish(data / "genesis.json", canonical(genesis))
    commitment = ENROLL + canonical(ledger.chain_id)
    publish(exchange / ("enroll-" + seat), canonical(signer.sign(seat, 0, commitment)))
    if seat == p.NODES[0]:
        for node in p.NODES:
            ledger._authorize(policies[node], wait(exchange / ("enroll-" + node)),
                              commitment, ledger.state["retired_families"], all_keys=True)
    return signer, ledger


def checkpoint(ledger):
    return {"chain": ledger.chain_id, "height": ledger.height, "tip": ledger.tip,
            "state_root": ledger.state_commitment()}


def verify_checkpoint(ledger, record):
    claim = checkpoint(ledger)
    require(set(record) == {"claim", "proof"} and record["claim"] == claim, "checkpoint mismatch")
    members = ledger.genesis["constitutional_test"]["witnesses"]
    votes = record["proof"]
    require(type(votes) is dict and len(votes) == 2 and set(votes) <= set(members), "witness quorum")
    for name, signatures in votes.items():
        ledger._authorize(members[name], signatures, WITNESS + canonical(claim),
                          ledger.state["retired_families"], all_keys=True)


def collect(exchange, prefix, members, count):
    while True:
        proofs = {}
        for member in members:
            f = exchange / (prefix + member)
            if available(f):
                proofs[member] = read(f)
                if len(proofs) == count:
                    return proofs
        sleep(.08)


def take_step(ledger, signer, exchange, item=None):
    n = ledger.height + 1
    leader = signer.name == p.NODES[0]
    proposal = exchange / f"proposal-{n}"
    final = exchange / f"block-{n}"
    attested = exchange / f"witness-{n}"
    if leader:
        publish(proposal, canonical(ledger.prepare_block([item])))
    body = wait(proposal)
    ledger.validate_proposal(body)
    if not available(final):
        vote = signer.sign(signer.name, n, ledger.finality_message(body))
        publish(exchange / f"vote-{n}-{signer.name}", canonical(vote))
        if leader:
            votes = collect(exchange, f"vote-{n}-", p.NODES, ledger.quorum)
            for node, proof in votes.items():
                ledger.validate_vote(body, {"validator": node, "block_id": block_id(body), "signatures": proof})
            publish(final, canonical({"body": body, "certificate": votes}))
    block = wait(final)
    require(canonical(block["body"]) == canonical(body), "proposal and certified history disagree")
    ledger.commit(block)
    publish(signer.path / final.name, canonical(block))
    if not available(attested):
        claim = checkpoint(ledger)
        for wt in p.WITNESSES:
            if wt in signer.policies:
                sig = signer.sign(wt, n, WITNESS + canonical(claim))
                publish(exchange / f"attest-{n}-{wt}", canonical(sig))
        if leader:
            record = {"claim": claim, "proof": collect(exchange, f"attest-{n}-", p.WITNESSES, 2)}
            verify_checkpoint(ledger, record)
            publish(attested, canonical(record))
    record = wait(attested)
    verify_checkpoint(ledger, record)
    publish(signer.path / attested.name, canonical(record))
    return item


def drive(ledger, signer, exchange):
    # Re-execute from height zero on restart. Exact durable signatures are
    # reused and every previously published body must compare byte-for-byte.
    action = mandate.action(ledger.state["founding"], "record", subject=p.build_pin())
    body = p.body_for(ledger, action)
    attest = signer.sign(p.HOLDER, 1, p.message(body, "holder", p.HOLDER))
    take_step(ledger, signer, exchange, envelope(body, attest, {"review": {}, "consent": {}}))

    def submit(body):
        sig = signer.sign(body["actor"], ledger.height + 1, tx_message(body))
        return take_step(ledger, signer, exchange, envelope(body, sig))

    for actor, recipient, amount in (("founder", "builder", 1000000), ("builder", "visitor", 10000)):
        submit(ledger.transaction("transfer", actor, {"to": recipient, "amount": amount}, valid_for=1))
    evm = osaka.journey(ledger, "builder", submit)
    wasm = program.journey(ledger, "builder", "visitor", submit)
    require(ledger.height == END, "unexpected workload length")
    report = {"origin": ledger.genesis["name"], "scope": BOUNDARY, "head": checkpoint(ledger),
              "wasm": wasm, "osaka": evm, "live_opening": "HOLD"}
    publish(exchange / "result.json", canonical(report))


def run(seat, data, wrapping, exchange, hosts=None):
    global fetch
    os.umask(0o077)
    paths = [path.resolve(strict=True) for path in (data, wrapping, exchange)]
    require(len(set(paths)) == 3 and not any(a in b.parents for a in paths for b in paths),
            "separate private, wrapping and exchange roots required")
    with peer.transport(seat, exchange, hosts) as fetch:
        execute(seat, *paths)


def execute(seat, data, wrapping, exchange):
    signer, ledger = enroll(seat, data, wrapping, exchange)
    try:
        if seat == p.NODES[0]:
            drive(ledger, signer, exchange)
        else:
            for _ in range(END):
                take_step(ledger, signer, exchange)
        head = checkpoint(ledger)
        require(head == wait(exchange / "result.json")["head"], "final readback differs")
        publish(data / "completed.json", canonical(head))
        if seat == p.NODES[0]:
            for name in p.NODES[1:]:
                # A previous run's delivery marker cannot acknowledge a restart.
                raw = fetch("done-" + name)
                while raw is None:
                    sleep(.08)
                    raw = fetch("done-" + name)
                require(loads(raw) == head, "peer readback differs")
        else:
            publish(exchange / ("done-" + seat), canonical(head))
            require(fetch.await_delivery(), "missing delivery acknowledgment")
        print(json.dumps({"seat": seat, "scope": BOUNDARY, "verified": head}), flush=True)
    finally:
        signer.close()


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--seat", choices=p.NODES, required=True)
    a.add_argument("--data", type=Path, required=True)
    a.add_argument("--wrapping", type=Path, required=True)
    a.add_argument("--exchange", type=Path, default=Path("/exchange"))
    run(**vars(a.parse_args()))
