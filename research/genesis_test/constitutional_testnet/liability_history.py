"""Build a funded payment order under the unmodified disposable v888.2 instrument."""
from hashlib import sha256

import authority_drill as authority
from evolution_drill import SOURCE, descriptor
from cryptogenesis import (codec, constitutional_test as profile, evolution_archive,
                           evolution_constitution, evolution_registry as registry,
                           evolution_transitions as edges, finality_construction as finality,
                           founder_authority as office, history, history_renewal as renewal,
                           ledger, reserve_mandates as reserve, wallet, wallet_sdk)
from qualification import native_archive
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture

require = authority.require
SEATS = tuple(f"seat-{i}" for i in range(4))
GOVERNORS = tuple(f"governor-{i}" for i in range(4))
PAYEES = tuple(f"payee-{i}" for i in range(4))
ORDER, BENEFICIARY = "funded-order", "claimant"
DOMAIN = "disposable-funded-payment-order-v1"
ADMISSIONS = {9: finality.COMPONENT, 14: "consensus", 16: "storage"}


def order_manifest(opening, order):
    """Bind the signed order before succession in the certified TEST release manifest."""
    return codec.canonical(dict(scope="disposable TEST only", authorization="NONE",
                                instrument=opening["constitutional_test"], order=order,
                                source=SOURCE)) + b"\n"


def genesis(crypto):
    allocation = {role: bps * 10**14 for role, bps in profile.ALLOCATION_BPS}
    accounts = (*allocation, *PAYEES, "fees", ORDER, BENEFICIARY)
    names = (*accounts, *SEATS, *GOVERNORS, authority.HOLDER, authority.NEXT)
    keys = {n: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for n in names}
    policies = {n: ledger.make_policy(k.values()) for n, k in keys.items()}
    components = {**registry.BASE, finality.COMPONENT: finality.ORIGINAL}
    reviewers = {n: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for n in components}
    registry_config = dict(history=evolution_archive.PROFILE, constitution=evolution_constitution.pin(),
                           active={n: descriptor(v) for n, v in components.items()},
                           reviewers={n: ledger.make_policy(k.values()) for n, k in reviewers.items()})
    enrollment = {**authority.enrollment(policies), "constitutional_test": profile.evolving()}
    mandate = enrollment["founder_authority"][reserve.FIELD]["treasury"]
    mandate.update(recipients=[ORDER], purpose=codec.digest(DOMAIN, {
        "recipient": BENEFICIARY, "amount": 91, "settlement_fee": 9, "account": ORDER}))
    opening = ledger.make_genesis(
        {n: dict(balance=allocation.get(n, 0), policy=policies[n]) for n in accounts},
        {n: policies[n] for n in SEATS}, governors={n: policies[n] for n in GOVERNORS},
        pq_only=True, native_rounds=True, sustained_rounds=True, validator_replacement=True,
        native_asset=dict(symbol="TEST", decimals=9), native_fees=dict(collector="fees", transfer=9, registration=14),
        validator_economics=dict(share_bps=3333, payees=dict(zip(SEATS, PAYEES, strict=True))),
        evolution_registry=registry_config, **enrollment)
    return opening, keys, reviewers


def rejected(head, item, expected):
    state = head.state_commitment()
    try:
        head.prepare_block([item])
    except ledger.LedgerError as exc:
        require(expected == str(exc) and state == head.state_commitment(), str(exc))
        return str(exc)
    raise RuntimeError("expected refusal: " + expected)


def create():
    crypto = StandardCrypto()
    opening, keys, reviewers = genesis(crypto)
    net = SealingFixture(StandardNativeLedger(opening, crypto), SEATS, keys)

    def signed(name, message):
        return wallet.sign_message(crypto, keys[name], message)

    def votes(message):
        return {n: signed(n, message) for n in GOVERNORS[:3]}

    def transfer(actor, recipient, amount):
        body = net.ledger.transaction("transfer", actor, {"to": recipient, "amount": amount})
        message = ledger.tx_message(body)
        return ledger.envelope(body, signed(actor, message),
                               approvals=votes(message) if actor == "treasury" else None)

    def control(payload, succession=False):
        who = net.ledger.state[office.FIELD]["identity"]
        body = net.ledger.transaction(office.KIND, who, payload)
        message = office.message(body)
        return ledger.envelope(body, signed(who, message),
                               signed(authority.NEXT, office.possession_message(body)) if succession else None,
                               votes(message) if succession else None)

    net.include(transfer("founder", "ecosystem", 1))
    funding = transfer("treasury", ORDER, 100)
    net.include(funding)
    order = transfer(ORDER, BENEFICIARY, 91)
    del keys[ORDER]  # The case never needs this account's private material again.
    net.ledger.prepare_block([order])
    review = codec.digest("disposable-review-only", opening["constitutional_test"])
    net.include(control(dict(decision="veto", action=transfer("treasury", ORDER, 100)["body"],
                             evidence=review)))
    action = dict(kind=office.SUCCESSOR, predecessor=net.ledger.chain_id, release=SOURCE,
                  topology_sha256=sha256(codec.canonical(list(SEATS))).hexdigest(),
                  release_manifest_sha256=sha256(order_manifest(opening, order)).hexdigest())
    permission = dict(decision="authorize", action=action, evidence=review, through_height=12)
    net.include(control(permission))
    require(net.ledger.state[office.FIELD]["permits"], "missing initial permit")
    successor = control(dict(decision="succeed", identity=authority.NEXT, evidence=review,
                             policy=ledger.make_policy(keys[authority.NEXT].values(), version=2)), True)
    net.include(successor)
    require(not net.ledger.state[office.FIELD]["permits"], "permit survived succession")
    rejected(net.ledger, transfer("treasury", ORDER, 100), "the founder veto or institutional suspension is active")
    net.include(control(permission))
    deployment = net.ledger.transaction(office.KIND, authority.NEXT,
        dict(decision=office.ACTIVATE_SUCCESSOR, parent=net.ledger.tip, action=action))
    message = office.message(deployment)
    net.include(ledger.envelope(deployment, signed(authority.NEXT, message), approvals=votes(message)))

    def permit(component, name, spec):
        head = net.ledger
        plan = dict(component=component, previous=codec.digest(
            "evolution-capability-v1", registry.active(head.state, component)),
            successor=descriptor(name, spec), constitution=evolution_constitution.pin(),
            parent=None, state_root=None, height=head.height+2)
        action = head.transaction(registry.KIND, "governance", plan, valid_for=2)
        net.include(control(dict(decision="authorize", action=action, through_height=head.height+2,
                                 evidence=codec.digest("disposable-admission", plan))))
        return plan

    first = (finality.COMPONENT, finality.PREHASHED, finality.SPECIFICATION)
    for component, name, spec in (first, ("consensus", edges.CONSENSUS_V2, edges.specification("consensus")),
                                  ("storage", edges.STORAGE_V2, edges.specification("storage"))):
        if component == "consensus":
            for _ in range(3):
                net.include(transfer("founder", "ecosystem", 1))
        plan = permit(component, name, spec)
        head = net.ledger
        plan.update(parent=head.tip, state_root=head.state_commitment())
        body = head.transaction(registry.KIND, "governance", plan, valid_for=1)
        proof = dict(founder=signed(authority.NEXT, profile.approve_message(body)),
                     reviewer=wallet.sign_message(crypto, reviewers[component], ledger.proof_message(body)))
        net.include(ledger.envelope(body, proof=proof, approvals=votes(ledger.tx_message(body))))
        require(not net.ledger.state[office.FIELD]["permits"], "unconsumed permit")
    for _ in range(4):  # First four seals stored under SQLite.
        net.include(transfer("founder", "ecosystem", 1))
    require(net.ledger.height == 20, "incorrect recovery boundary")
    # No old ledger, payer keys, funding authority or validator journals are exported.
    return opening, net.seals, order, {k: keys[k] for k in (*SEATS, BENEFICIARY)}


def settle(head, order, proposal, signers):
    """Seal the exact body proposed by the fresh observer, using only disposable votes."""
    crypto = StandardCrypto()
    seals = []

    def certify(body):
        nonlocal head
        leader = edges.proposer(head.state, body["height"])
        voters = [leader, *(n for n in SEATS if n != leader)][:head.quorum]
        signatures = {n: wallet.sign_message(crypto, signers[n], head.finality_message(body)) for n in voters}
        from qualification import direct_round
        seal = {"format": direct_round.FORMAT, "native_block": {"body": body, "certificate": signatures}}
        head = verify_certified(head, seal)
        seals.append(seal)

    require(proposal == head.prepare_block([order]), "cold proposal changed")
    certify(proposal)
    rejected(head, order, "stale account nonce or policy version")
    body = head.transaction("transfer", BENEFICIARY, {"to": "ecosystem", "amount": 1})
    pay = ledger.envelope(body, wallet.sign_message(crypto, signers[BENEFICIARY], ledger.tx_message(body)))
    certify(head.prepare_block([pay]))
    return seals


class Witnesses:
    """Synthetic-time evidence with bilateral changes and an exact retained prefix."""
    def __init__(self, chain_id):
        self.crypto = StandardCrypto()
        self.chain_id = chain_id
        self.groups = [renewal._fixture_policy(chain_id, i, ledger.PQ_ONLY_ALGORITHMS, self.crypto)
                       for i in (1, 2, 3)]
        self.origin = history.policy_digest(self.groups[0][0])
        self.previous = self.evidence = None
        self.group = 0

    def attest(self, block, state):
        body = block["body"]
        h = body["height"]
        rotate = h in (4, 14)
        index = self.group + int(rotate)
        policy, voters = self.groups[index]
        issued = 10000 + h
        statement = dict(schema=history.STATEMENT, chain_id=self.chain_id,
                         policy_digest=history.policy_digest(policy), policy_version=policy["version"],
                         height=h, block_id=ledger.block_id(body), state_root=body["state_root"],
                         issued_at=issued, valid_until=issued+3600)
        checkpoint = history.assemble([history._sign(n, voters[n], statement, policy, self.crypto)
                                       for n in sorted(voters)[:2]])
        joint = None
        if rotate:
            transition = renewal.renewal_statement(self.previous, statement)
            joint = renewal.assemble([
                renewal._make_approval(transition, side, n, k, roster, self.crypto)
                for side, (roster, members) in zip(renewal.SIDES, self.groups[self.group:index+1], strict=True)
                for n, k in list(members.items())[:2]])
            renewal._check_renewal(joint, transition, self.groups[self.group][0],
                                   self.previous["policy_digest"], policy, issued, self.crypto)
        self.previous, _ = history.authenticate(policy, statement["policy_digest"], checkpoint,
                                                at_unix=issued, previous=self.previous, backend=self.crypto)
        record = renewal._evidence(policy, checkpoint, joint, issued, self.evidence)
        self.evidence = renewal._save_evidence(state, record)
        self.group = index
        return renewal._record(policy, self.previous, 1, issued, issued+3600, self.evidence)


def save(root, opening, seals, witness, prior=None):
    """Write canonical public archive files compatible with native_ipfs.py."""
    import shutil
    root.mkdir(mode=0o700)
    state = root / "retained"
    if prior is None:
        state.mkdir(mode=0o700)
    else:
        shutil.copytree(prior / "retained/evidence", state / "evidence")
        state.chmod(0o700)
    path = root / "seals.jsonl"
    with path.open("xb") as stream:
        def emit(value):
            stream.write(codec.canonical(value) + b"\n")
        emit(dict(format=native_archive.FULL, genesis=opening))
        for i, seal in enumerate(seals, 1):
            emit(seal)
            if i in ((1, 4, 7, 9, 12, 14, 16, 20) if prior is None else (21, 22)):
                trust = witness.attest(seal["native_block"], state)
        anchor = trust["anchor"]
        emit(dict(format=native_archive.FULL+".end", height=len(seals),
                  chain_id=witness.chain_id, tip=anchor["block_id"]))
    wallet.write_json(state / "trust.json", trust)
    original, = seals[0]["native_block"]["body"]["transactions"]
    pins = dict(origin=witness.origin, height=len(seals), chain=witness.chain_id,
                state=anchor["state_root"], tip=anchor["block_id"],
                bytes=path.stat().st_size, sha256=sha256(path.read_bytes()).hexdigest(),
                receipt=wallet_sdk.transaction_id(original), trust=sha256((state/"trust.json").read_bytes()).hexdigest())
    wallet.write_json(root / "pins.json", pins)
    return pins
