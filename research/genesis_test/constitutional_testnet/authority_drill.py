"""Disposable native v8.8.8 decisions. No live inputs or operational signer."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from cryptogenesis import codec, constitutional_test as profile, founder_authority as office
from cryptogenesis import ledger, reserve_mandates as reserve, wallet
from qualification.native_history import NativeHistory
from qualification.unified_rules import StandardNativeLedger, live_intents

HOLDER, NEXT = "initial-holder", "incoming-holder"


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


def enrollment(policies):
    register = Path(__file__).with_name("constitution-parity-register.json")
    require(sha256(register.read_bytes()).hexdigest() == profile.REGISTER, "wrong register")
    mandates = {}
    for role in reserve.ROLES:
        treasury = role == "treasury"
        mandates[role] = {
            "purpose": codec.digest("disposable-test-mandate", role),
            "recipients": ["payee-0"] if treasury else [],
            "from_height": 1, "through_height": 20, "total_atoms": 250 if treasury else 0,
            "per_payment_atoms": 150 if treasury else 0}
    return dict(name=profile.NAME, constitutional_test=profile.instrument(),
                founder_authority={"schema": reserve.SCHEMA, "identity": HOLDER,
                                   "policy": policies[HOLDER], reserve.FIELD: mandates,
                                   "allocation_accounts": {r: r for r, _ in profile.ALLOCATION_BPS}})


def boundaries(genesis, crypto):
    def missing(field):
        return {k: v for k, v in genesis.items() if k != field}
    changed = deepcopy(genesis)
    changed["accounts"]["founder"]["balance"] += 1
    changed["accounts"]["treasury"]["balance"] -= 1
    variants = [
        changed, missing("constitutional_test"), missing("founder_authority"),
        {**genesis, "financial_authority": codec.digest("fixture", "no-financial-authority")},
        {**genesis, "native_asset": {"symbol": "SOV", "decimals": 9}},
        {**genesis, "native_asset": {"symbol": "TEST", "decimals": 0}},
        {**genesis, "name": "Community TEST 00001"},
        {**genesis, "constitutional_test": {**genesis["constitutional_test"], "parity_register_sha256": "0"*64}},
        {**genesis, "founder_authority": {**genesis["founder_authority"],
                                         "policy": genesis["accounts"]["founder"]["policy"]}},
    ]
    for index, wrong in enumerate(variants):
        try:
            StandardNativeLedger(wrong, crypto)
        except ledger.LedgerError:
            continue
        raise RuntimeError(f"invalid genesis accepted at case {index}")
    return len(variants)


def advance(fixture, keys, governors, revision, keyless):
    """Keep the height-one WALLET receipt through succession and replay."""
    def sign(name, message):
        return wallet.sign_message(fixture.ledger.crypto, keys[name], message)

    def approvals(message, count):
        return {n: sign(n, message) for n in governors[:count]}

    def control(payload, count=0, proof=False, signer=None):
        chain = fixture.ledger
        actor = chain.state[office.FIELD]["identity"]
        body = chain.transaction(office.KIND, actor, payload)
        message = office.message(body)
        return ledger.envelope(body, sign(signer or actor, message),
            sign(NEXT, office.possession_message(body)) if proof else None, approvals(message, count))

    def payment(count=3):
        body = fixture.ledger.transaction("transfer", "treasury", {"to": "payee-0", "amount": 100})
        message = ledger.tx_message(body)
        return ledger.envelope(body, sign("treasury", message), approvals=approvals(message, count))

    def include(item):
        chain = fixture.ledger
        live_intents(chain, chain.prepare_block([item]), standard=True, governed=True)
        fixture.include(item)

    refusals = []
    def reject(item, reason):
        chain = fixture.ledger
        before = chain.state_commitment()
        try:
            chain.prepare_block([item])
        except ledger.LedgerError as exc:
            require(reason in str(exc) and chain.state_commitment() == before, str(exc))
            refusals.append(reason)
            return
        raise RuntimeError("unexpected approval of " + reason)

    chain = fixture.ledger
    rejected_geneses = boundaries(chain.genesis, chain.crypto)
    evidence = codec.digest("disposable-review-only", chain.genesis["constitutional_test"])
    reject(payment(2), "distinct governor approvals")
    include(payment())
    include(control({"decision": "veto", "action": payment()["body"], "evidence": evidence}))
    action = {"kind": office.SUCCESSOR, "predecessor": chain.chain_id, "release": revision,
              "topology_sha256": sha256(codec.canonical(list(fixture.roles))).hexdigest(),
              "release_manifest_sha256": sha256(Path(__file__).read_bytes()).hexdigest()}
    permit = {"decision": "authorize", "action": action, "evidence": evidence, "through_height": 12}
    include(control(permit))
    transition = {"decision": "succeed", "identity": NEXT, "evidence": evidence,
                  "policy": ledger.make_policy(keys[NEXT].values(), version=2)}
    reject(control(transition, 2, True), "distinct governor approvals")
    reject(control(transition, 3), "requires every new key")
    old = control({"decision": "suspend"})
    prior = fixture.ledger.state
    require(prior[office.FIELD]["permits"] and prior[office.FIELD]["vetoes"], "empty inherited test")
    include(control(transition, 3, True))
    current = fixture.ledger.state
    authority = current[office.FIELD]
    require(authority["identity"] == NEXT and authority["generation"] == 2
            and authority["former_holders"] == [HOLDER] and not authority["permits"]
            and authority["vetoes"] == prior[office.FIELD]["vetoes"]
            and authority[reserve.FIELD] == prior[office.FIELD][reserve.FIELD]
            and authority[reserve.FIELD]["treasury"]["spent_atoms"] == 109
            and current["accounts"] == prior["accounts"], "succession changed protected state")
    reject(old, "generation, nonce or holder")
    reject(payment(), "veto")
    def activate(count):
        return control({"decision": office.ACTIVATE_SUCCESSOR, "parent": fixture.ledger.tip,
                        "action": action}, count)
    reject(activate(3), "effective certified founder approval")
    include(control(permit))
    reject(activate(2), "distinct governor approvals")
    include(activate(3))
    final = fixture.ledger
    deployment = office.operational_deployment(final.state)
    require(deployment["release"] == revision and deployment["height"] == 7
            and not final.state[office.FIELD]["permits"], "deployment decision not consumed")

    # No certificate below quorum may advance the observer, even at a handover.
    seals = fixture.seals
    incomplete = deepcopy(seals[4])
    certificate = incomplete["native_block"]["certificate"]
    require(len(certificate) == 3, "expected three validator approvals")
    certificate.pop(next(iter(certificate)))
    with closing(NativeHistory(chain.genesis, chain.chain_id,
                 lambda h: incomplete if h == 5 else seals[h-1], backend=keyless())) as reader:
        reader.advance(4, ledger.block_id(seals[3]["native_block"]["body"]))
        try:
            reader.advance(5, ledger.block_id(seals[4]["native_block"]["body"]))
        except ValueError:
            require(reader.ledger.height == 4, "partial advance on interrupted proof")
        else:
            raise RuntimeError("two votes advanced handover")
        incomplete = seals[4]
        reader.advance(final.height, final.tip)
        require(reader.ledger.state_commitment() == final.state_commitment(), "reader convergence")
    return {"scope": "disposable native TEST decisions only", "height": final.height,
            "rejected_geneses": rejected_geneses, "refused_actions": len(refusals),
            "generation": authority["generation"], "inherited_spend_atoms": 109,
            "two_vote_handover_refused": True, "rejoined_height": reader.ledger.height,
            "register_sha256": profile.REGISTER, "release_decision_fixture": revision,
            "adoption": False, "real_deployment": False}


def witnesses(path, final, seals, backend, now):
    """Two native bilateral renewals on a synthetic clock, on one host."""
    from cryptogenesis import archive, history, history_renewal as renewal

    state = path / "retained"
    for version, height in enumerate((1, 4, 7), 1):
        history_file = path / f"height-{height}.jsonl"
        archive.write_archive(history_file, final.genesis, [s["native_block"] for s in seals[:height]])
        policy, keys = renewal._fixture_policy(final.chain_id, version, ledger.PQ_ONLY_ALGORITHMS, backend)
        pin = history.policy_digest(policy)
        issued = now - (3-version)*10
        statement = history.create_statement(history_file, policy, pin,
            expected_tip=ledger.block_id(seals[height-1]["native_block"]["body"]),
            issued_at=issued, valid_until=issued+60, backend=backend)
        bundle = history.assemble([history._sign(name, keys[name], statement, policy, backend)
                                   for name in sorted(keys)[:2]])
        if version == 1:
            origin = pin
            record = renewal.bootstrap(state, history_file, policy, pin, bundle, at_unix=issued)
        else:
            transition = renewal.renewal_statement(record["anchor"], statement)
            approvals = [renewal.approve(path / name, history_file, transition, old,
                         history.policy_digest(old), policy, side=side, witness=name, keyset=group[name],
                         at_unix=issued, backend=backend)
                         for side, group in zip(renewal.SIDES, (prior_keys, keys), strict=True)
                         for name in sorted(group)[:2]]
            record = renewal.advance(state, history_file, bundle, at_unix=issued,
                                     new_policy=policy, renewal=renewal.assemble(approvals))
        old, prior_keys = policy, keys
    audit = renewal.audit(state, history_file, origin)
    require(audit["verified"] and audit["retained_records"] == 3
            and audit["anchor"]["block_id"] == final.tip, "incomplete witness audit")
    return policy, bundle
