"""Produce and replay a consented validator-compensation cutover on valueless TEST."""

from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import evolution_archive, evolution_constitution, evolution_registry as registry
from cryptogenesis import ledger, validator_compensation as compensation, wallet
from cryptogenesis.codec import canonical, digest
from qualification.native_history import NativeHistory, restore, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger, StandardNativeStore
from qualification.wallet_journey import SealingFixture

from .native_demo import KeylessCrypto, balances
from .productive_native import config as strict_config


SCOPE = "tokenogenesis-economic-evolution-r3-test-only-v1"
RC12 = "86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa"
R1 = "2a1fba7cb117d4eda6683d0c586074e73092a118"
R2 = "5195a095cb4f6ed1b006c8e3f02a144c4b124d53"
SEATS = tuple(f"validator-{index}" for index in range(4))
GOVERNORS = tuple(f"governor-{index}" for index in range(4))
PAYEES = {seat: f"payee-{index}" for index, seat in enumerate(SEATS)}
PAYER, RECIPIENT, COLLECTOR = "service-payer", "test-recipient", "network-fees"
WORKER, REVIEWER, ARBITER = "payee-0", "service-reviewer", "service-arbiter"
OLD_JOB = "legacy-maintenance"
NEW_JOB = compensation.JOB_PREFIX + "checkpoint-recovery"
REFUND_JOB = compensation.JOB_PREFIX + "expired-rehearsal"
FEE, CARRY_UNIT, SHARE = 3, 10_000, 5_000
INITIAL = {PAYER: 600, RECIPIENT: 0, COLLECTOR: 0, REVIEWER: 20, ARBITER: 20,
           **dict.fromkeys(PAYEES.values(), 15)}
SUPPLY = sum(INITIAL.values())
OLD_ESCROW, NEW_ESCROW, REFUND_ESCROW = 55, 65, 25


def fixture(source):
    crypto = StandardCrypto()
    components = {**registry.BASE, compensation.COMPONENT: compensation.BASELINE}
    roles = {name: f"qualification-{name}" for name in components}
    names = (*INITIAL, *SEATS, *GOVERNORS, *roles.values())
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in names}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    reference = digest("tokenogenesis-r3-inherited-evidence-v1", [R1, R2, "480 credits decline; 484 fully reserved"])
    initial = {name: registry.descriptor(profile, RC12, reference, reference, reference)
               for name, profile in registry.BASE.items()}
    initial[compensation.COMPONENT] = registry.descriptor(compensation.BASELINE, RC12, compensation.dependencies(),
        compensation.specification(compensation.BASELINE), reference)
    enrollment = {"constitution": evolution_constitution.pin(), "active": initial, "history": evolution_archive.PROFILE,
                  "reviewers": {name: policy(role) for name, role in roles.items()}}
    genesis = ledger.make_genesis(
        {name: {"balance": amount, "policy": policy(name)} for name, amount in INITIAL.items()},
        {name: policy(name) for name in SEATS}, SCOPE, pq_only=True, validator_replacement=True,
        native_rounds=True, sustained_rounds=True, governors={name: policy(name) for name in GOVERNORS},
        native_asset={"symbol": "TEST", "decimals": 0},
        native_fees={"collector": COLLECTOR, "registration": 3, "transfer": FEE},
        validator_economics={"share_bps": SHARE, "payees": PAYEES}, evolution_registry=enrollment,
    )
    genesis["native_compute"] = strict_config()
    choice = registry.descriptor(compensation.SUCCESSOR, source, compensation.dependencies(),
                                 compensation.specification(compensation.SUCCESSOR), reference)
    return SealingFixture(StandardNativeLedger(genesis, crypto), SEATS, keys), roles[compensation.COMPONENT], choice


def snapshot(chain):
    state = chain.state
    return {"height": chain.height, "tip": chain.tip, "state_root": chain.state_commitment(),
            "policy": compensation.implementation(state), "balances": balances(chain),
            "escrow": sum(job["escrow"] for job in state["compute"]["jobs"].values()),
            "carry": state["fee_fraction"], "remainder_cursor": state["reward_cursor"]}


def checkpoint(chain):
    return {"scope": SCOPE, "chain_id": chain.chain_id, "supply": SUPPLY, **snapshot(chain)}


def recover(root, pin, destination, *, discontinue_at=None):
    policy = wallet.read_json(root / "genesis.json")
    if (pin.get("scope") != SCOPE or pin.get("supply") != SUPPLY or policy.get("name") != SCOPE
            or policy.get("native_asset") != {"symbol": "TEST", "decimals": 0}):
        raise ledger.LedgerError("recovery requires the exact retained valueless TEST pin")
    read = seal_reader(root / "seals")

    def get(height):
        if height == discontinue_at:
            raise FileNotFoundError("simulated interruption of the sealed history stream")
        return read(height)

    backend = KeylessCrypto()
    with closing(NativeHistory(policy, pin["chain_id"], get, backend=backend)) as archive:
        restore(archive, pin["height"], pin["tip"], destination)
    with closing(StandardNativeStore(destination, policy, crypto=backend)) as observer:
        if checkpoint(observer.ledger) != pin or observer._pinned_validator is not None:
            raise ledger.LedgerError("keyless recovery did not reproduce the full retained checkpoint")
        return observer.ledger


def create(root, source, *, stress=False):
    session, domain_reviewer, choice = fixture(source)
    starting = session.ledger
    crypto, keys = starting.crypto, session.keys
    (root / "seals").mkdir(parents=True, exist_ok=False)
    wallet.write_json(root / "genesis.json", starting.genesis)
    expected, carry, cursor = INITIAL.copy(), 0, 0
    expected_active, steps, refusals = compensation.BASELINE, [], []

    def sign(name, message):
        return wallet.sign_message(crypto, keys[name], message)

    def ordinary(actor, kind, data, valid_for=1):
        body = session.ledger.transaction(kind, actor, data, valid_for=valid_for)
        return ledger.envelope(body, sign(actor, ledger.tx_message(body)))

    def job(actor, action, name, fields=None):
        return ordinary(actor, "compute", {"action": action, "input": {"job": name, **(fields or {})}})

    def admission(*, successor=choice, without=None, approvals=3, reviewer=domain_reviewer, invalid_consent=False):
        chain = session.ledger
        payload = {"component": compensation.COMPONENT, "successor": successor,
                   "previous": digest("evolution-capability-v1", registry.active(chain.state, compensation.COMPONENT)),
                   "constitution": evolution_constitution.pin(), "parent": chain.tip,
                   "state_root": chain.state_commitment(), "height": chain.height + 1}
        message = compensation.consent_message(chain.chain_id, payload)
        payees = {name: sign(REVIEWER if invalid_consent and name == WORKER else name, message)
                  for name in PAYEES.values() if name != without}
        body = chain.transaction(registry.KIND, "governance", {**payload, compensation.CONSENTS: payees})
        return ledger.envelope(body, approvals={name: sign(name, ledger.tx_message(body)) for name in GOVERNORS[:approvals]},
                               proof=sign(reviewer, ledger.proof_message(body)))

    def reject(packet, label, reason):
        before = snapshot(session.ledger)
        try:
            session.include(packet)
        except ledger.LedgerError as error:
            if reason not in str(error):
                raise
        else:
            raise ValueError(f"ineligible transition was certified: {label}")
        if snapshot(session.ledger) != before:
            raise ValueError("a refused transition changed the checkpoint")
        refusals.append({"operation": label, "reason": reason, "at_height": before["height"], "unchanged": True})

    def execute(packet, label, *, changes=None, activate=False):
        nonlocal carry, cursor, expected_active
        actor = packet["body"]["actor"]
        session.include(packet)
        chain = session.ledger
        if activate:
            expected_active = compensation.SUCCESSOR
        elif expected_active == compensation.BASELINE:
            reward, carry = divmod(FEE * SHARE + carry, CARRY_UNIT)
            base, remainder = divmod(reward, len(PAYEES))
            for offset, name in enumerate(PAYEES.values()):
                expected[name] += base + int((offset - cursor) % len(PAYEES) < remainder)
            cursor = (cursor + remainder) % len(PAYEES)
            expected[COLLECTOR] += FEE - reward
            expected[actor] -= FEE
        else:
            expected[COLLECTOR] += FEE
            expected[actor] -= FEE
        for name, delta in (changes or {}).items():
            expected[name] += delta
        row = snapshot(chain)
        if (row["policy"] != expected_active or row["balances"] != expected or row["carry"] != carry
                or row["remainder_cursor"] != cursor or sum(expected.values()) + row["escrow"] != SUPPLY):
            raise ValueError("certified wealth or fee credits differ from independent reconciliation")
        if ({name: account["policy"] for name, account in chain.state["accounts"].items()}
                != {name: account["policy"] for name, account in starting.state["accounts"].items()}):
            raise ValueError("compensation changed existing ownership")
        wallet.write_json(root / "seals" / f"{chain.height:08d}.json", session.seals[-1])
        steps.append({**row, "event": label})

    legacy_spec = digest("tokenogenesis-r3-old-job-terms-v1", [OLD_JOB, OLD_ESCROW, WORKER])

    def terms(name, amount, expires, worker=WORKER):
        data = {"job": name, "worker": worker, "reviewer": REVIEWER, "arbiter": ARBITER,
                "amount": amount, "expires": expires}
        return {**data, "spec": legacy_spec if name == OLD_JOB else compensation.service_terms(session.ledger.state, PAYER, data)}

    transfer = {"to": RECIPIENT, "amount": 10}
    execute(ordinary(PAYER, "transfer", transfer), "incumbent_equal_fee_share", changes={PAYER: -10, RECIPIENT: 10})
    reject(admission(), "unsettled_fee_fraction", "settled legacy fee fraction")
    legacy_terms = terms(OLD_JOB, OLD_ESCROW, 55)
    execute(job(PAYER, "job_commission", OLD_JOB, legacy_terms), "fund_legacy_job", changes={PAYER: -OLD_ESCROW})
    reject(job(PAYER, "job_commission", NEW_JOB, terms(NEW_JOB, NEW_ESCROW, 32)), "early_service_commission",
           "require the certified successor compensation policy")
    reject(admission(without=WORKER), "missing_payee_consent", "consent of every existing validator payee")
    reject(admission(approvals=2), "insufficient_governance_approval", "3 distinct governor approvals")
    reject(admission(reviewer=REVIEWER), "incorrect_domain_reviewer", "invalid cryptographic signature")
    reject(admission(invalid_consent=True), "incorrect_payee_consent_signature", "invalid cryptographic signature")
    old = session.ledger.state
    signed_before_cutover = ordinary(PAYER, "transfer", transfer, valid_for=2)
    valid = admission()
    execute(valid, "governed_compensation_activation", activate=True)
    activated = session.ledger.state
    for domain in ("accounts", "validators", "governors", "validator_payees", "compute", "fee_fraction", "reward_cursor"):
        if old[domain] != activated[domain]:
            raise ValueError("activation altered an existing obligation, custody, roster or rounding credit")
    activation = checkpoint(session.ledger)
    reject(valid, "stale_governance_replay", "stale governance nonce or epoch")
    baseline = starting.genesis[registry.FIELD]["active"][compensation.COMPONENT]
    reject(admission(successor=baseline), "fresh_but_unsupported_rollback", "compiled compensation rules")
    execute(signed_before_cutover, "transfer_signed_before_cutover", changes={PAYER: -10, RECIPIENT: 10})
    anchor = checkpoint(session.ledger)
    good_terms = terms(NEW_JOB, NEW_ESCROW, 32)
    if stress:
        reject(job(PAYER, "job_commission", NEW_JOB, terms(NEW_JOB, SUPPLY, 32)),
               "unfunded_service", "escrow amount")
    invalid_terms = {**good_terms, "amount": NEW_ESCROW + 1}
    reject(job(PAYER, "job_commission", NEW_JOB, invalid_terms), "different_funded_terms", "differs from the funded terms")
    outsider = terms(NEW_JOB, NEW_ESCROW, 32, worker=RECIPIENT)
    reject(job(PAYER, "job_commission", NEW_JOB, outsider), "unenrolled_service_worker", "require an enrolled validator payee")
    execute(job(PAYER, "job_commission", NEW_JOB, good_terms), "fund_successor_service", changes={PAYER: -NEW_ESCROW})
    short_terms = terms(REFUND_JOB, REFUND_ESCROW, 9)
    execute(job(PAYER, "job_commission", REFUND_JOB, short_terms), "fund_service_expiry_control", changes={PAYER: -REFUND_ESCROW})
    reject(job(PAYER, "job_refund", REFUND_JOB), "early_expiry_refund", "not eligible for this resolution")

    # The commission purchases a reproducible restore of the witnessed checkpoint.
    with TemporaryDirectory() as scratch:
        worker_receipt = checkpoint(recover(root, anchor, Path(scratch) / "worker"))
        review_receipt = checkpoint(recover(root, anchor, Path(scratch) / "reviewer"))
    if worker_receipt != review_receipt:
        raise ValueError("the contracted service and independent verifier did not reproduce the same checkpoint")
    new_evidence = digest("tokenogenesis-r3-fulfilled-recovery-v1", [good_terms["spec"], worker_receipt])
    old_evidence = digest("tokenogenesis-r3-legacy-obligation-v1", [legacy_spec, anchor])

    def evidence(name):
        return {"spec": legacy_spec, "evidence": old_evidence} if name == OLD_JOB else {
            "spec": good_terms["spec"], "evidence": new_evidence}

    denial = digest("tokenogenesis-r3-provisional-refusal-v1", [new_evidence, "recovery requires independent repeat"])
    success = digest("tokenogenesis-r3-adjudicated-result-v1", [denial, review_receipt])
    execute(job(WORKER, "job_submit", NEW_JOB, evidence(NEW_JOB)), "submit_verified_restore_evidence")
    if stress:
        conflicting = {**evidence(NEW_JOB), "evidence": old_evidence, "verdict": success, "approve": True}
        reject(job(REVIEWER, "job_review", NEW_JOB, conflicting), "substituted_claim", "exact Job evidence")
    execute(job(REVIEWER, "job_review", NEW_JOB, {**evidence(NEW_JOB), "verdict": denial, "approve": False}),
            "reject_pending_independent_repeat")
    challenge = digest("tokenogenesis-r3-signed-challenge-v1", [new_evidence, review_receipt])
    execute(job(WORKER, "job_dispute", NEW_JOB, {"challenge": challenge}), "dispute_rejection")
    pause = checkpoint(session.ledger)
    with TemporaryDirectory() as scratch:
        target = Path(scratch) / "recovered"
        try:
            recover(root, pause, target, discontinue_at=pause["height"])
        except FileNotFoundError:
            if target.exists():
                raise ValueError("an incomplete backup became visible")
        else:
            raise ValueError("missing witness did not interrupt the restore")
        resumed = recover(root, pause, target)
    session = SealingFixture(resumed, SEATS, keys)
    session.ledger.crypto = crypto
    if checkpoint(session.ledger) != pause:
        raise ValueError("the producer restarted from a different checkpoint")

    execute(job(PAYER, "job_refund", REFUND_JOB), "refund_expired_successor_escrow", changes={PAYER: REFUND_ESCROW})
    if stress:
        # Resolve the appeal against the original full checkpoint, independently of the worker.
        with TemporaryDirectory() as scratch:
            adjudicated = checkpoint(recover(root, anchor, Path(scratch) / "arbiter"))
        if not verifies_restore(good_terms["spec"], adjudicated, new_evidence) or adjudicated != anchor:
            raise ValueError("unproven restore")
        if verifies_restore(good_terms["spec"], {**adjudicated, "height": 0}, new_evidence):
            raise ValueError("false restore accepted")
    execute(job(ARBITER, "job_review", NEW_JOB, {**evidence(NEW_JOB), "verdict": success, "approve": True}), "uphold_dispute")
    execute(job(PAYER, "job_accept", NEW_JOB, {**evidence(NEW_JOB), "verdict": success}), "sponsor_accepts_contracted_result")
    def pay():
        execute(job(WORKER, "job_settle", NEW_JOB), "pay_successor_worker", changes={WORKER: NEW_ESCROW})

    if stress:
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier, Lock

        gate, writer = Barrier(8), Lock()

        def redeem(_):
            gate.wait(timeout=30)
            with writer:
                before = snapshot(session.ledger)
                try:
                    pay()
                except ledger.LedgerError as error:
                    if "Job escrow already resolved" not in str(error) or snapshot(session.ledger) != before:
                        raise
                    return False
                return True

        with ThreadPoolExecutor(8) as pool:
            wins = sum(pool.map(redeem, range(8)))
        if wins != 1:
            raise ValueError("settlement race")
    else:
        pay()
    reject(job(WORKER, "job_settle", NEW_JOB), "duplicate_successor_payment", "Job escrow already resolved")
    execute(job(WORKER, "job_submit", OLD_JOB, evidence(OLD_JOB)), "submit_legacy_job_after_cutover")
    old_verdict = digest("tokenogenesis-r3-legacy-job-verdict-v1", old_evidence)
    execute(job(REVIEWER, "job_review", OLD_JOB, {**evidence(OLD_JOB), "verdict": old_verdict, "approve": True}), "review_legacy_job")
    execute(job(PAYER, "job_accept", OLD_JOB, {**evidence(OLD_JOB), "verdict": old_verdict}), "accept_legacy_job")
    execute(job(WORKER, "job_settle", OLD_JOB), "pay_original_legacy_terms", changes={WORKER: OLD_ESCROW})
    if stress:
        from .service_round import provision
        provision(root, anchor, terms, execute, reject, job, (PAYER, REVIEWER))
    terminal = checkpoint(session.ledger)
    jobs = session.ledger.state["compute"]["jobs"]
    if terminal["escrow"] or [(jobs[name]["status"], jobs[name]["amount"]) for name in (OLD_JOB, NEW_JOB, REFUND_JOB)] != [
            ("settled", OLD_ESCROW), ("settled", NEW_ESCROW), ("refunded", REFUND_ESCROW)]:
        raise ValueError("a legacy or successor obligation did not resolve according to its terms")
    receipt = {"scope": SCOPE, "source": source, "initial": checkpoint(starting), "activation": activation,
               "interruption": pause, "interruption_control": "no visible partial store; complete seals restored",
               "terminal": terminal, "job_records": jobs, "checks": refusals, "steps": steps,
               "received_service": {"commission": NEW_JOB, "spec": good_terms["spec"], "pinned_restore": worker_receipt},
               "maximum_prefunded_escrow": max(row["escrow"] for row in steps),
               "activation_intent_bytes": len(canonical(valid)),
               "validator_identities": len(SEATS), "finality_quorum": starting.quorum,
               "role_scope": "distinct ephemeral keys in one fixture environment; scripted adjudication",
               "r1_budget_refusal": {"budget": 480, "fully_costed": 484, "decision": "ABSTAIN"},
               "financial_activation": False}
    if stress:
        receipt["r6"] = {"serialized_requests": 8, "paid": wins, "arbiter_replayed": True}
    wallet.write_json(root / "evolution.json", receipt)
    wallet.write_json(root / "checkpoint.json", terminal)
    return terminal


def verifies_restore(spec, restored, claim):
    return digest("tokenogenesis-r3-fulfilled-recovery-v1", [spec, restored]) == claim


def verify(root, pin, destination, *, stress=False):
    receipt = wallet.read_json(root / "evolution.json")
    chain = recover(root, pin, destination)
    transitions = chain.state[registry.FIELD]["transitions"]
    if len(transitions) != 1 or transitions[0]["component"] != compensation.COMPONENT:
        raise ValueError("the replay must contain exactly the consented economic transition")
    if (receipt["terminal"] != pin or chain.state["compute"]["jobs"] != receipt["job_records"]
            or receipt["activation"]["height"] != transitions[0]["height"]
            or receipt["source"] != transitions[0]["successor"]["source"]):
        raise ValueError("certified Job terms and economic lineage disagree with the receipt")
    if stress:
        job = chain.state["compute"]["jobs"][NEW_JOB]
        with TemporaryDirectory() as scratch:
            observed = checkpoint(recover(root, receipt["received_service"]["pinned_restore"], Path(scratch) / "audit"))
        from .service_round import audit
        audit(root, observed, chain.state["compute"]["jobs"])
        if (observed["height"] != 4 or not verifies_restore(job["spec"], observed, job["evidence"])
                or receipt["received_service"] != {"commission": NEW_JOB, "pinned_restore": observed, "spec": job["spec"]}
                or job["status"] != "settled" or job["amount"] != NEW_ESCROW or pin["escrow"]):
            raise ValueError("unverified recovery service")
    return {"scope": SCOPE, "keyless": True, "verified": True, "activated_at": transitions[0]["height"],
            "consenting_payees": len(transitions[0][compensation.CONSENTS]),
            "source": receipt["source"], "terminal": checkpoint(chain)}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    make = actions.add_parser("create")
    make.add_argument("output", type=Path)
    make.add_argument("--source", required=True)
    check = actions.add_parser("verify")
    check.add_argument("archive", type=Path)
    check.add_argument("--pin", type=Path, required=True)
    check.add_argument("--restore", type=Path, required=True)
    for mode in (make, check):
        mode.add_argument("--stress", action="store_true")
    args = parser.parse_args(argv)
    result = (create(args.output, args.source, stress=args.stress) if args.action == "create" else
              verify(args.archive, wallet.read_json(args.pin), args.restore, stress=args.stress))
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
