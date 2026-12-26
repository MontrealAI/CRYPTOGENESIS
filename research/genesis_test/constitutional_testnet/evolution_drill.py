"""Create a new disposable history with complete round proofs. Never accepts keys."""
from hashlib import sha256
from pathlib import Path
import sys

import authority_drill as office
from cryptogenesis import (codec, constitutional_test as profile, evolution_archive, evolution_constitution,
                           evolution_registry as registry, evolution_transitions as edges,
                           finality_construction as finality, founder_authority, history,
                           history_renewal as renewal, ledger, wallet, wallet_sdk)
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture

SOURCE = "f7cd5edd2b927041df41a9d539f809f12424e3ea"
FORMAT = "sovereign.test.native-seals.v1"


def descriptor(name, spec=None):
    # Commitments refer to the enrolled native adapters. Review evidence is synthetic.
    def pin(tag):
        return codec.digest("disposable-evolution-" + tag, name)
    return registry.descriptor(name, SOURCE, pin("dependencies"), spec or pin("baseline"), pin("exercise"))


def run(root, size):
    office.require(size >= 20, "need 20 or more heights")
    root.mkdir(mode=0o700)
    state = root / "retained"
    state.mkdir(mode=0o700)
    crypto = StandardCrypto()
    roles, governors, payees = (tuple(f"{prefix}-{n}" for n in range(4))
                                 for prefix in ("seat", "governor", "payee"))
    allocation = {role: bps * 10**14 for role, bps in profile.ALLOCATION_BPS}
    accounts = (*allocation, *payees, "fees")
    names = (*accounts, *roles, *governors, office.HOLDER, office.NEXT)
    keys = {n: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for n in names}
    policies = {n: ledger.make_policy(v.values()) for n, v in keys.items()}
    components = {**registry.BASE, finality.COMPONENT: finality.ORIGINAL}
    reviewers = {n: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for n in components}
    charter = evolution_constitution.pin()
    config = dict(history=evolution_archive.PROFILE, constitution=charter,
                  active={n: descriptor(v) for n, v in components.items()},
                  reviewers={n: ledger.make_policy(v.values()) for n, v in reviewers.items()})
    enrollment = {**office.enrollment(policies), "constitutional_test": profile.evolving()}
    genesis = ledger.make_genesis(
        {n: dict(balance=allocation.get(n, 0), policy=policies[n]) for n in accounts},
        {n: policies[n] for n in roles}, governors={n: policies[n] for n in governors},
        pq_only=True, native_rounds=True, sustained_rounds=True, validator_replacement=True,
        native_asset=dict(symbol="TEST", decimals=9), native_fees=dict(collector="fees", transfer=9, registration=14),
        validator_economics=dict(share_bps=3333, payees=dict(zip(roles, payees, strict=True))),
        evolution_registry=config, **enrollment)
    initial = StandardNativeLedger(genesis, crypto)
    net = SealingFixture(initial, roles, keys)

    def sign(n, msg):
        return wallet.sign_message(crypto, keys[n], msg)

    def transfer():
        body = net.ledger.transaction("transfer", "founder", {"to": "ecosystem", "amount": 1})
        return ledger.envelope(body, sign("founder", ledger.tx_message(body)))

    class Observer(StandardCrypto):
        def sign(self, *args, **kwargs):
            raise RuntimeError("unexpected observer signing")

        generate = sign

    first = transfer()
    net.include(first)
    succession = office.advance(net, keys, governors, SOURCE, Observer)
    # Check the actual certified decisions rather than just the instrument label.
    review = codec.digest("disposable-review-only", initial.genesis["constitutional_test"])
    for h in (3, 4, 5, 6):
        item, = net.seals[h-1]["native_block"]["body"]["transactions"]
        office.require(item["body"]["payload"]["evidence"] == review,
                       "certified decision names a different rehearsal profile")
    witnesses = [renewal._fixture_policy(initial.chain_id, version, ledger.PQ_ONLY_ALGORITHMS, crypto)
                 for version in (1, 2, 3)]
    origin = history.policy_digest(witnesses[0][0])
    previous = None
    group = 0
    evidence = None

    def attest(block, rotate):
        nonlocal previous, group, evidence
        body = block["body"]
        index = group + int(rotate)
        policy, voters = witnesses[index]
        issued = 10_000 + body["height"]
        statement = dict(schema=history.STATEMENT, chain_id=initial.chain_id,
                         policy_digest=history.policy_digest(policy), policy_version=policy["version"],
                         height=body["height"], block_id=ledger.block_id(body), state_root=body["state_root"],
                         issued_at=issued, valid_until=issued+3600)
        checkpoint = history.assemble([history._sign(n, voters[n], statement, policy, crypto)
                                       for n in sorted(voters)[:2]])
        joint = None
        if rotate:
            transition = renewal.renewal_statement(previous, statement)
            joint = renewal.assemble([
                renewal._make_approval(transition, side, n, k, roster, crypto)
                for side, (roster, members) in zip(renewal.SIDES, witnesses[group:index+1], strict=True)
                for n, k in list(members.items())[:2]])
            renewal._check_renewal(joint, transition, witnesses[group][0],
                                   previous["policy_digest"], policy, issued, crypto)
        previous, _ = history.authenticate(policy, statement["policy_digest"], checkpoint,
                                           at_unix=issued, previous=previous, backend=crypto)
        record = renewal._evidence(policy, checkpoint, joint, issued, evidence)
        evidence = renewal._save_evidence(state, record)
        group = index
        return renewal._record(policy, previous, 1, issued, issued+3600, evidence)

    refusals = []

    def refuse(item, case, expected):
        before = net.ledger.state_commitment()
        try:
            net.ledger.prepare_block([item])
        except ledger.LedgerError as exc:
            office.require(str(exc) == expected, f"{case}: unexpected reason {exc}")
            office.require(before == net.ledger.state_commitment(), "refusal changed state")
            refusals.append(case)
            return
        raise RuntimeError("unexpected acceptance of " + case)

    def admit(component, name, spec):
        chain = net.ledger
        plan = dict(component=component, previous=codec.digest(
            "evolution-capability-v1", registry.active(chain.state, component)),
            successor=descriptor(name, spec), constitution=charter,
            parent=None, state_root=None, height=chain.height+2)
        action = chain.transaction(registry.KIND, "governance", plan, valid_for=2)
        decision = chain.transaction(founder_authority.KIND, office.NEXT,
            dict(decision="authorize", action=action, through_height=chain.height+2,
                 evidence=codec.digest("disposable-admission", plan)))
        net.include(ledger.envelope(decision, sign(office.NEXT, founder_authority.message(decision))))
        chain = net.ledger
        plan.update(parent=chain.tip, state_root=chain.state_commitment())
        body = chain.transaction(registry.KIND, "governance", plan, valid_for=1)
        proof = dict(founder=sign(office.NEXT, profile.approve_message(body)),
                     reviewer=wallet.sign_message(crypto, reviewers[component], ledger.proof_message(body)))
        votes = {n: sign(n, ledger.tx_message(body)) for n in governors[:3]}
        packet = ledger.envelope(body, proof=proof, approvals=votes)
        for role in proof:
            refuse({**packet, "proof": {**proof, role: {}}}, component+"-"+role,
                   "proof of possession requires every new key")
        refuse({**packet, "approvals": dict(list(votes.items())[:2])}, component+"-governors",
               "3 distinct governor approvals are required")
        net.include(packet)
        office.require(not net.ledger.state["founder_authority"]["permits"], "permit not consumed")
        office.require(net.ledger.state["accounts"] == chain.state["accounts"], "upgrade changed ownership")

    cut = max(12, size * 2 // 5)
    path = root / "seals.jsonl"
    digest = sha256()
    with path.open("xb") as stream:
        def emit(item):
            raw = codec.canonical(item)+b"\n"
            stream.write(raw)
            digest.update(raw)

        emit(dict(format=FORMAT, genesis=genesis))
        while True:
            for seal in net.seals:
                block = seal["native_block"]
                h = block["body"]["height"]
                emit(seal)
                if h in (1, 4, 7, 9, cut, cut+2, cut+4, size):
                    trust = attest(block, h in (4, cut+2))
                if h % 100 == 0:
                    print(h, stream.tell(), flush=True)
            net.seals.clear()
            h = net.ledger.height
            if h == size:
                break
            if h == 7:
                admit(finality.COMPONENT, finality.PREHASHED, finality.SPECIFICATION)
            elif h == cut:
                admit("consensus", edges.CONSENSUS_V2, edges.specification("consensus"))
            elif h == cut+2:
                admit("storage", edges.STORAGE_V2, edges.specification("storage"))
            else:
                net.include(transfer())
        last = net.ledger
        emit(dict(format=FORMAT+".end", height=h, chain_id=last.chain_id, tip=last.tip))
    stale = "stale account nonce or policy version"
    refuse(first, "original-payment-replay",
           "transaction has expired" if size >= first["body"]["valid_until"] else stale)
    # The first transfer may be expired on a long chain. Repeat the latest
    # transfer while still within its height range to isolate nonce handling.
    recent, = block["body"]["transactions"]
    office.require(recent["body"]["kind"] == "transfer" and
                   recent["body"]["valid_until"] > size, "expected a current transfer")
    refuse(recent, "current-payment-replay", stale)
    office.require(trust["anchor"]["block_id"] == last.tip and group == 2, "terminal checkpoint")
    wallet.write_json(state/"trust.json", trust)
    pins = dict(origin=origin, height=h, tip=last.tip, chain=last.chain_id, state=last.state_commitment(),
                sha256=digest.hexdigest(), bytes=path.stat().st_size, receipt=wallet_sdk.transaction_id(first),
                trust=sha256((state/"trust.json").read_bytes()).hexdigest())
    wallet.write_json(root/"pins.json", pins)
    print(codec.canonical(dict(scope="disposable TEST", succession=succession, refused=refusals,
                               reviewed_instrument=review,
                               pins=pins, live_hours=0, authorization="NONE")).decode())


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
