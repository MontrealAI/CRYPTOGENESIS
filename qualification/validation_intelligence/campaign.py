"""Fund, check, dispute, settle and replay a validation service on isolated TEST."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import digest
from sovereign_compute import native_jobs, ordinary_job_archive

from ..tokenogenesis.native_demo import balances
from ..tokenogenesis.productive_native import ARBITER, COLLECTOR, FEE, INITIAL, PAYER, REVIEWER, WORKER, config
from ..unified_network import StandardCrypto
from ..unified_rules import StandardNativeLedger
from ..wallet_journey import SealingFixture
from .engine import evaluate, mission_id, read_document, render
from .native import evaluate_native


SCOPE = "validation-intelligence-funded-test-v1"
AWARD = 37
REFUND = 19


def fixture_case():
    mission = {"version": 1, "id": "reconcile-recovery-service", "purpose": "Check a declared recovery-service escrow.",
               "claim": {"kind": "escrow-reconciliation", "funded": "100000000000000000003", "phase": "closed"}}
    evidence = {"effects": [{"id": "completed-recovery", "kind": "payment", "amount": "100000000000000000000"},
                           {"id": "released-unused-reservation", "kind": "refund", "amount": "3"}],
                "outstanding": "0"}
    return mission, evidence


def check_service(mission, evidence):
    checked = evaluate(mission, evidence)
    effects = evidence["effects"]
    reference = sum(int(row["amount"]) for row in effects if row["kind"] in ("payment", "refund"))
    if (checked["status"] != "PASS" or reference != int(mission["claim"]["funded"])
            or len({row["id"] for row in effects}) != len(effects) or int(evidence["outstanding"]) != 0):
        raise ValueError("independent exact totals do not support the validation receipt")
    return checked


def create(root):
    root = Path(root)
    root.mkdir(mode=0o700)
    seals = root / "seals"
    seals.mkdir(mode=0o700)
    roles = tuple(f"validator-{index}" for index in range(4))
    governors = tuple(f"governor-{index}" for index in range(4))
    crypto = StandardCrypto()
    keys = {owner: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for owner in (*INITIAL, *roles, *governors)}

    def policy(owner):
        return ledger.make_policy(keys[owner].values())

    genesis = ledger.make_genesis(
        {owner: {"balance": value, "policy": policy(owner)} for owner, value in INITIAL.items()},
        {owner: policy(owner) for owner in roles}, SCOPE, pq_only=True, validator_replacement=True,
        native_rounds=True, sustained_rounds=True, governors={owner: policy(owner) for owner in governors},
        native_asset={"symbol": "TEST", "decimals": 0},
        native_fees={"collector": COLLECTOR, "registration": 5, "transfer": 2},
    )
    genesis["native_compute"] = config()
    fixture = SealingFixture(StandardNativeLedger(genesis, crypto), roles, keys)
    mission, evidence = fixture_case()
    checked = check_service(mission, evidence)
    expiry = {**mission, "id": "unreconciled-expiring-service", "purpose": "Check a separate, expiring TEST obligation."}
    short = {**evidence, "effects": evidence["effects"][:1]}
    failed = evaluate(expiry, short)
    waiting = evaluate(mission)
    if (failed["status"], waiting["status"]) != ("FAIL", "ABSTAIN"):
        raise ValueError("validation controls did not distinguish incorrect from unavailable evidence")

    specs = {"service": mission_id(mission), "expiry": mission_id(expiry)}
    slots = {case: digest("validation-test-job-slot-v1", [spec, case])[:64] for case, spec in specs.items()}
    identities = {case: native_jobs.bound_id(PAYER, slot) for case, slot in slots.items()}
    inputs = {"service": checked["receipt"], "expiry": failed["receipt"]}
    terminal = {"service": "settled", "expiry": "refunded"}
    expected, steps, refusals = INITIAL.copy(), [], []

    def signed(actor, action, case, data):
        body = fixture.ledger.transaction("compute", actor, {"action": action, "input": {"job": identities[case], **data}})
        return ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))

    def include(actor, action, case, data=None, changes=None):
        fixture.include(signed(actor, action, case, data or {}))
        chain = fixture.ledger
        expected[actor] -= FEE
        expected[COLLECTOR] += FEE
        for owner, delta in (changes or {}).items():
            expected[owner] += delta
        compute = chain.state["compute"]
        liability = sum(row["escrow"] for row in compute["jobs"].values())
        if balances(chain) != expected or sum(expected.values()) + liability != sum(INITIAL.values()):
            raise ValueError("certified balance or funded-liability conservation failed")
        record = ordinary_job_archive.lookup(compute, identities[case])
        steps.append({"height": chain.height, "action": action, "case": case, "status": record["status"],
                      "outstanding_test": liability})
        wallet.write_json(seals / f"{chain.height:08d}.json", fixture.seals[-1])

    def refuse(actor, action, case, expected_error, data=None):
        prior = fixture.ledger.tip, fixture.ledger.state_commitment()
        try:
            fixture.include(signed(actor, action, case, data or {}))
        except ledger.LedgerError as error:
            if expected_error not in str(error):
                raise
        else:
            raise ValueError("invalid action entered the certified history")
        if (fixture.ledger.tip, fixture.ledger.state_commitment()) != prior:
            raise ValueError("refusal changed certified state")
        refusals.append({"case": case, "action": action, "height": fixture.ledger.height, "reason": expected_error})

    def commission(case, value, expires):
        include(PAYER, "job_commission", case, {"worker": WORKER, "reviewer": REVIEWER, "arbiter": ARBITER,
                                                  "amount": value, "expires": expires, "spec": specs[case],
                                                  "capture_slot": slots[case]}, {PAYER: -value})

    def evidence_for(case):
        return {"spec": specs[case], "evidence": inputs[case]}

    def verdict(case, result, approve):
        return {**evidence_for(case), "verdict": result["receipt"], "approve": approve}

    commission("expiry", REFUND, 5)
    include(WORKER, "job_submit", "expiry", evidence_for("expiry"))
    refuse(WORKER, "job_review", "expiry", "verdict requires the named reviewer", verdict("expiry", failed, False))
    include(REVIEWER, "job_review", "expiry", verdict("expiry", failed, False))
    refuse(PAYER, "job_refund", "expiry", "not eligible for this resolution")
    commission("service", AWARD, 40)
    include(WORKER, "job_submit", "service", evidence_for("service"))
    include(REVIEWER, "job_review", "service", verdict("service", waiting, False))
    include(PAYER, "job_refund", "expiry", changes={PAYER: REFUND})
    wallet.write_json(root / "service-mission.json", mission)
    wallet.write_json(root / "service-evidence.json", evidence)
    wallet.write_json(root / "expiry-mission.json", expiry)
    wallet.write_json(root / "expiry-evidence.json", short)
    reevaluated = check_service(read_document(root / "service-mission.json"), read_document(root / "service-evidence.json"))
    if reevaluated != checked:
        raise ValueError("the recovered inputs disagree with the submitted receipt")
    include(WORKER, "job_dispute", "service", {"challenge": digest("validation-test-dispute-v1", [waiting, reevaluated])})
    include(ARBITER, "job_review", "service", verdict("service", reevaluated, True))
    refuse(WORKER, "job_settle", "service", "not eligible for this resolution")
    include(PAYER, "job_accept", "service", {**evidence_for("service"), "verdict": reevaluated["receipt"]})
    include(WORKER, "job_settle", "service", changes={WORKER: AWARD})
    refuse(WORKER, "job_settle", "service", "Job escrow already resolved")
    for case, status in terminal.items():
        record = ordinary_job_archive.lookup(fixture.ledger.state["compute"], identities[case])
        if record["status"] != status or record["escrow"] != 0:
            raise ValueError("expected a completely resolved funded obligation")

    chain = fixture.ledger
    checkpoint = {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip,
                  "state_root": chain.state_commitment()}
    mission = {"version": 1, "id": "restore-validation-payment", "purpose": "Verify a certified TEST validation-service payment.",
               "claim": {"kind": "native-job-settlement", **checkpoint,
                         "job": {"id": identities["service"], "spec": specs["service"], "evidence": checked["receipt"],
                                 "amount": str(AWARD), "status": "settled"}}}
    wallet.write_json(root / "genesis.json", genesis)
    wallet.write_json(root / "trusted-mission.json", mission)
    wallet.write_json(root / "service-receipt.json", checked)
    wallet.write_json(root / "funded-history.json", {"scope": SCOPE, "balances": expected, "supply_test": sum(expected.values()),
                      "paid_test": AWARD, "refunded_test": REFUND, "liability_test": 0, "steps": steps, "refusals": refusals,
                      "validator_identities": len(roles), "administrative_domains": 1, "checkpoint": checkpoint})
    return mission


def qualify(root):
    mission = create(root)
    last = root / "seals" / f"{mission['claim']['height']:08d}.json"
    staged = last.with_suffix(".staged")
    last.rename(staged)
    rejected_destination = root / "incomplete-observer"
    try:
        unavailable = evaluate_native(mission, root, rejected_destination)
    finally:
        staged.rename(last)
    if unavailable["status"] != "ABSTAIN" or rejected_destination.exists():
        raise ValueError("partial evidence appeared as a recovered observer")
    bad_claim = {**mission, "claim": {**mission["claim"], "state_root": mission["claim"]["chain_id"]}}
    wrong_destination = root / "wrong-pin-observer"
    rejected = evaluate_native(bad_claim, root, wrong_destination)
    if rejected["status"] != "FAIL" or wrong_destination.exists():
        raise ValueError("mismatched state root appeared as a recovered observer")
    checked = evaluate_native(mission, root, root / "keyless-recovery")
    if checked["status"] != "PASS":
        raise ValueError(f"native payment replay failed with {checked['reason']}")
    report = {"native_payment": checked, "interrupted_archive": unavailable, "wrong_state_pin": rejected}
    wallet.write_json(root / "qualification.json", report)
    return report


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    print(render(qualify(args.output)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
