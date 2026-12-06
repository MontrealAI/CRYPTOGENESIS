"""Exercise the existing funded native Job lifecycle on a fresh, isolated TEST history."""

from argparse import ArgumentParser
from contextlib import closing
from json import dumps
from pathlib import Path

from cryptogenesis import ledger, state_pages, wallet
from cryptogenesis.codec import digest
from cryptogenesis.node import Store
from qualification.native_history import NativeHistory, restore, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native, native_jobs, ordinary_job_archive

from .native_demo import KeylessCrypto, balances
from .productive_study import confirm


SCOPE = "tokenogenesis-productive-r2-native-test-only-v1"
PAYER, WORKER, REVIEWER, ARBITER, COLLECTOR = "test-payer", "worker", "reviewer", "arbiter", "network-fees"
INITIAL = {PAYER: 200, WORKER: 20, REVIEWER: 10, ARBITER: 10, COLLECTOR: 0}
FEE = 3
SUPPLY = sum(INITIAL.values())
JOB_TERMS = {"service": (65, 25), "expiry": (45, 6)}


def config():
    return {"profile": native.STRICT_PROFILE, "base_fee": FEE, "fuel_price": 1, "compile_byte_fee": 1,
            "batch": {"actions": 2, "bytes": ledger.MAX_NATIVE_BATCH_BYTES, "fuel": native.MAX_FUEL, "collect_ms": 0},
            "storage": {"pages": state_pages.APP_PAGE_ENVELOPE, "reserved_bytes": state_pages.APP_BYTE_ENVELOPE},
            native_jobs.BOUND_FIELD: native_jobs.BOUND_PROFILE,
            ordinary_job_archive.FIELD: ordinary_job_archive.PROFILE}


def check_state(chain, expected, fees):
    observed = balances(chain)
    compute = chain.state["compute"]
    escrow = sum(row["escrow"] for row in compute["jobs"].values())
    if observed != expected or sum(observed.values()) + escrow != SUPPLY or observed[COLLECTOR] != fees:
        raise ValueError("signed Job balances, funded liabilities and actual native fees fail reconciliation")
    return escrow


def create(root, frozen):
    report = confirm(frozen)
    scope = {"freeze_id": report["freeze_id"], "case_source_sha256": report["case_source_sha256"],
             "model_evidence_id": report["confirmation"]["heterogeneous-funded"]["construction"]["evidence_id"]}
    validators = tuple(f"validator-{i}" for i in range(4))
    governors = tuple(f"governor-{i}" for i in range(4))
    crypto = StandardCrypto()
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in (*INITIAL, *validators, *governors)}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    genesis = ledger.make_genesis(
        {name: {"balance": balance, "policy": policy(name)} for name, balance in INITIAL.items()},
        {name: policy(name) for name in validators}, SCOPE, pq_only=True, validator_replacement=True,
        native_rounds=True, sustained_rounds=True, governors={name: policy(name) for name in governors},
        native_asset={"symbol": "TEST", "decimals": 0},
        native_fees={"collector": COLLECTOR, "registration": 5, "transfer": 2},
    )
    genesis["native_compute"] = config()
    initial = StandardNativeLedger(genesis, crypto)
    fixture = SealingFixture(initial, validators, keys)
    (root / "seals").mkdir(parents=True, exist_ok=False)

    slots = {name: digest("tokenogenesis-productive-job-fixture-slot-v1", [scope, name])[:64] for name in JOB_TERMS}
    jobs = {name: native_jobs.bound_id(PAYER, slot) for name, slot in slots.items()}
    specs = {name: digest("tokenogenesis-productive-job-spec-v1", [scope, name]) for name in jobs}
    submissions = {"service": {**scope, "complete": True}, "expiry": {**scope, "complete": False}}
    evidence = {name: digest("tokenogenesis-productive-job-evidence-v1", row) for name, row in submissions.items()}
    verdicts = {name: digest("tokenogenesis-productive-job-refused-v1", evidence[name]) for name in jobs}
    approved = digest("tokenogenesis-productive-job-arbitrated-v1", [evidence["service"], verdicts["service"]])
    expected, certified, blocked = INITIAL.copy(), [], []

    def package(actor, action, name, fields):
        body = fixture.ledger.transaction("compute", actor, {"action": action, "input": {"job": jobs[name], **fields}})
        return ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))

    def execute(actor, action, name, phase, fields=None, changes=None, retired=False):
        fixture.include(package(actor, action, name, fields or {}))
        chain = fixture.ledger
        expected[actor] -= FEE
        expected[COLLECTOR] += FEE
        for person, delta in (changes or {}).items():
            expected[person] += delta
        escrow = check_state(chain, expected, FEE * chain.height)
        job_id = jobs[name]
        compute = chain.state["compute"]
        record = ordinary_job_archive.lookup(compute, job_id)
        if record["status"] != phase or ordinary_job_archive.has_record(compute, job_id) != retired:
            raise ValueError("a certified Job did not reach its declared terminal or interim state")
        certified.append({"height": chain.height, "action": action, "actor": actor, "case": name, "status": phase,
                          "job_escrow": record["escrow"], "all_escrow": escrow, "archived": retired,
                          "balances": expected.copy(), "state_root": chain.state_commitment()})
        wallet.write_json(root / "seals" / f"{chain.height:08d}.json", fixture.seals[-1])

    def refuse(actor, action, name, symptom, fields=None):
        chain = fixture.ledger
        start = (chain.height, chain.tip, chain.state_commitment())
        try:
            fixture.include(package(actor, action, name, fields or {}))
        except ledger.LedgerError as error:
            if symptom not in str(error):
                raise
        else:
            raise ValueError("an ineligible Job transition entered the certified history")
        if (fixture.ledger.height, fixture.ledger.tip, fixture.ledger.state_commitment()) != start:
            raise ValueError("rejected Job changed the certified checkpoint")
        check_state(fixture.ledger, expected, FEE * chain.height)
        blocked.append({"after_height": chain.height, "action": action, "actor": actor, "case": name,
                        "reason": symptom, "state_unchanged": True})

    def terms(name):
        amount, expires = JOB_TERMS[name]
        return {"spec": specs[name], "worker": WORKER, "reviewer": REVIEWER, "arbiter": ARBITER,
                "amount": amount, "expires": expires, "capture_slot": slots[name]}

    def submitted(name):
        return {"spec": specs[name], "evidence": evidence[name]}

    def reviewed(name, approve=False):
        return {**submitted(name), "verdict": approved if approve else verdicts[name], "approve": approve}

    execute(PAYER, "job_commission", "expiry", "open", terms("expiry"), {PAYER: -45})
    execute(WORKER, "job_submit", "expiry", "submitted", submitted("expiry"))
    refuse(WORKER, "job_review", "expiry", "verdict requires the named reviewer", reviewed("expiry"))
    execute(REVIEWER, "job_review", "expiry", "rejected", reviewed("expiry"))
    refuse(PAYER, "job_refund", "expiry", "not eligible for this resolution")
    execute(PAYER, "job_commission", "service", "open", terms("service"), {PAYER: -65})
    execute(WORKER, "job_submit", "service", "submitted", submitted("service"))
    execute(REVIEWER, "job_review", "service", "rejected", reviewed("service"))
    execute(PAYER, "job_refund", "expiry", "refunded", changes={PAYER: 45})
    challenge = digest("tokenogenesis-productive-challenge-v1", [scope, evidence["service"], verdicts["service"]])
    execute(WORKER, "job_dispute", "service", "disputed", {"challenge": challenge})
    refuse(REVIEWER, "job_review", "service", "verdict requires the named reviewer", reviewed("service", True))
    execute(ARBITER, "job_review", "service", "approved", reviewed("service", True))
    refuse(WORKER, "job_settle", "service", "not eligible for this resolution")
    acceptance = {**submitted("service"), "verdict": approved}
    execute(PAYER, "job_accept", "service", "accepted", acceptance)
    execute(WORKER, "job_settle", "service", "settled", changes={WORKER: 65})
    refuse(WORKER, "job_settle", "service", "Job escrow already resolved")
    for name, phase in (("expiry", "refunded"), ("service", "settled")):
        record = ordinary_job_archive.lookup(fixture.ledger.state["compute"], jobs[name])
        commitment = digest("ordinary-terminal-job-v1", [jobs[name], record])
        execute(PAYER, ordinary_job_archive.ACTION, name, phase, {"terminal_commitment": commitment}, retired=True)
    refuse(PAYER, "job_refund", "expiry", "Job escrow already resolved")
    recommission = {**terms("service"), "expires": 40, "amount": 1}
    refuse(PAYER, "job_commission", "service", "Job requires a new ID", recommission)

    chain = fixture.ledger
    terminal = chain.state["compute"][ordinary_job_archive.SECTION]
    if chain.state["compute"]["jobs"] or len(terminal) != len(JOB_TERMS):
        raise ValueError("terminal native records needed for recovery are missing")
    pin = {"scope": SCOPE, "chain_id": initial.chain_id, "height": chain.height, "tip": chain.tip,
           "state_root": chain.state_commitment(), "balances": balances(chain), "test_supply": SUPPLY,
           "terminal_job_commitment": digest("tokenogenesis-productive-terminal-jobs-v1", terminal)}
    wallet.write_json(root / "genesis.json", genesis)
    wallet.write_json(root / "checkpoint.json", pin)
    wallet.write_json(root / "jobs.json", {"scope": SCOPE, "model": scope, "jobs": jobs, "specifications": specs,
        "submissions": submissions, "terminal_records": terminal, "certified_steps": certified, "controls": blocked,
        "funded_maximum_escrow": max(row["all_escrow"] for row in certified), "worker_payment": 65, "expiry_refund": 45,
        "native_fees": expected[COLLECTOR], "test_supply": SUPPLY, "fixture_validator_count": len(validators),
        "quorum": initial.quorum, "observer_scope": "keyless archival restore", "review_scope": "scripted off-chain decisions",
        "network_scope": "isolated same-process certificates", "financial_activation": False})
    return pin


def verify(root, pin, destination):
    if pin.get("scope") != SCOPE or pin.get("test_supply") != SUPPLY:
        raise ValueError("supply and external checkpoint must be pinned to the productive TEST profile")
    genesis = wallet.read_json(root / "genesis.json")
    if (genesis.get("name") != SCOPE or genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}
            or genesis.get("native_compute") != config()):
        raise ValueError("native archive is outside the productive TEST profile")
    backend = KeylessCrypto()
    with closing(NativeHistory(genesis, pin["chain_id"], seal_reader(root / "seals"), backend=backend)) as history:
        restore(history, pin["height"], pin["tip"], destination)
    with closing(Store(destination, genesis, crypto=backend)) as observer:
        chain = observer.ledger
        records = chain.state["compute"][ordinary_job_archive.SECTION]
        observed = balances(chain)
        terminal = digest("tokenogenesis-productive-terminal-jobs-v1", records)
        if (chain.state_commitment() != pin["state_root"] or observed != pin["balances"] or sum(observed.values()) != SUPPLY
                or chain.state["compute"]["jobs"] or terminal != pin["terminal_job_commitment"]
                or observer._pinned_validator is not None):
            raise ValueError("keyless recovery disagrees with the retained native Job checkpoint")
    return {"scope": SCOPE, "verified": True, "keyless": True, "height": pin["height"], "state_root": pin["state_root"],
            "balances": observed, "test_supply": SUPPLY, "retired_jobs": len(records), "terminal_job_commitment": terminal}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    make = sub.add_parser("create")
    make.add_argument("output", type=Path)
    make.add_argument("--freeze", type=Path, required=True)
    check = sub.add_parser("verify")
    check.add_argument("archive", type=Path)
    check.add_argument("--pin", type=Path, required=True)
    check.add_argument("--restore", type=Path, required=True)
    args = parser.parse_args(argv)
    result = (create(args.output, wallet.read_json(args.freeze)) if args.action == "create" else
              verify(args.archive, wallet.read_json(args.pin), args.restore))
    print(dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
