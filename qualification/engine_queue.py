"""Certify a valueless, evidence-linked dispatch review and its rejection control."""

from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification import frontier_dispatch as dispatch
from qualification import frontier_capture_productive as meter
from qualification.frontier_capture_campaign import prove_refusal
from qualification.native_history import NativeHistory, seal_reader
from qualification.omega_commerce_gate import committee
from sovereign_compute import native_sdk, omega_campaign, proof_bundle
from sovereign_compute.batch_campaign import material

SOURCE = "3dc9812dacf9587ade1e024d2c55e30bbde80f24"
HARNESS = "0c429307fc75788a26cfe646ea9a5d1d146b2377"
PLAN = {
    "scope": "Retrospective public meter data, synthetic workloads, actual locally administered valueless native committee",
    "measure": "Raw-minute optimum and feasibility checked against retained and warm conventional schedules",
    "successor": "Replace first request ID with morning-batch-updated and duration 52 with 51; exact accepted evidence can be reused once within a two-call queue budget",
    "adverse": "Alter the first primary schedule finish by one minute, and require an actual rejected native Job and expiry refund",
    "conventional": "Same-result raw-minute review with independent exact-content memoization",
    "authority": "A retained result grants no native authority; require distinct sponsor, worker, reviewer and arbiter",
    "job_amounts": {"primary": 9, "altered": 12, "successor": 13},
    "deadlines": {"primary": 40, "altered": 10, "successor": 40},
    "native_source": SOURCE, "harness_source": HARNESS,
}
SPONSOR, WORKER, REVIEWER, ARBITER = "sponsor-0", "worker-0", "reviewer-0", "arbiter"
LABELS = ("primary", "altered", "successor")


def write(path, value):
    wallet.write_json(path, value)


def file_hash(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def heads(chain):
    return {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip, "root": chain.state_commitment()}


def workloads():
    policy = json.loads(meter._read_pin(meter.INPUT / "dispatch-policy.json", dispatch.POLICY_SHA256))
    first = {key: policy[key] for key in ("import_limit_watts", "jobs")}
    followup = deepcopy(first)
    if followup["jobs"][0]["duration"] != 52:
        raise ValueError("published source workload differs from the prospective successor")
    followup["jobs"][0].update(id="morning-batch-updated", duration=51)
    return {"primary": first, "altered": first, "successor": followup}


def decisions(measurement):
    return {date: {key: row[key] for key in ("source_sha256", "schedule", "declined")}
            for date, row in measurement["days"].items()}


def measure(output):
    index = output / "transfer-index.json"
    _, timing = dispatch.observed(lambda: dispatch.rebuild_index(index))
    write(output / "index-rebuild.json", {"sha256": file_hash(index), "wall_cpu_ns": timing})
    dates = meter._policy()["transfer_dates"]
    for label, queue in workloads().items():
        if label == "altered":
            report = deepcopy(wallet.read_json(output / "primary.json"))
            report["days"][dates[0]]["schedule"][0]["end"] += 1
        else:
            report = dispatch.dispatch(index, queue, dates, repetitions=11)
        write(output / f"{label}.json", report)


def review(output, harness):
    sys.path.insert(0, str(harness))
    from bridge.genesis_next import EvidenceIndex, require_current_source, select_experiments

    checker_source = require_current_source()
    queues, pins = workloads(), dispatch.sources()[1]
    dates = meter._policy()["transfer_dates"]
    deps = {"dispatch": file_hash(dispatch.__file__), "protocol": file_hash(__file__),
            "harness": checker_source["genesis_next.py"], "index": dispatch.INDEX_SHA256}
    specimens = {}
    for label, queue in queues.items():
        measurement = wallet.read_json(output / f"{label}.json")
        specimens[label] = {"queue": queue, "pinned_days": {date: pins[date] for date in dates},
                            "report_sha256": file_hash(output / f"{label}.json"), "report": measurement}

    def raw(spec):
        queue, record = spec["queue"], spec["report"]
        try:
            dispatch.validate_queue(queue)
            if set(record["days"]) != set(dates) or record["index_sha256"] != deps["index"]:
                raise ValueError("wrong dates or retained index")
            queue_hash = sha256(canonical(queue)).hexdigest()
            if record["queue_sha256"] != queue_hash:
                raise ValueError("wrong queue commitment")
            for date, row in record["days"].items():
                readings = meter.readings(meter._raw_date(date, pins)[0], date)
                if row["source_sha256"] != spec["pinned_days"][date]:
                    raise ValueError("raw-source commitment differs")
                schedule = [(entry["id"], entry["start"], entry["end"]) for entry in row["schedule"]]
                dispatch.verify_schedule(readings, queue, schedule)
                served = {entry[0] for entry in schedule}
                if (row["declined"] != [job["id"] for job in queue["jobs"] if job["id"] not in served]
                        or row["modeled_workload_minutes"] != sum(end - start for _, start, end in schedule)):
                    raise ValueError("queue accounting differs")
            claimed = {"queue_sha256": queue_hash, "index_sha256": deps["index"], "days": decisions(record)}
            if sha256(canonical(claimed)).hexdigest() != record["decision_sha256"]:
                raise ValueError("decision commitment differs")
        except ValueError as exc:
            return {"accepted": False, "reason": str(exc), "measurement_sha256": spec["report_sha256"]}
        return {"accepted": True, "decision_sha256": record["decision_sha256"],
                "measurement_sha256": spec["report_sha256"]}

    items = [{"id": label, "priority": priority, "spec": specimens[label], "dependencies": deps}
             for priority, label in enumerate(("altered", "successor", "primary"), 1)]
    index = EvidenceIndex("public-raw-minute-queue-review-v1")
    primary = index.check(specimens["primary"], deps, lambda: raw(specimens["primary"]))
    if not primary["accepted"]:
        raise ValueError("the commissioned primary did not pass its raw evaluation")
    retained, retained_cost = dispatch.observed(lambda: select_experiments(index, items, 2, raw))
    reset, reset_cost = dispatch.observed(lambda: select_experiments(EvidenceIndex(index.checker_id), items, 2, raw))
    transported = EvidenceIndex(index.checker_id)
    importer = transported.import_archive(index.export())
    if not transported.needs_verification(specimens["primary"], deps):
        raise ValueError("an imported archive incorrectly grants review authority")

    def conventional():
        def key(spec):
            return sha256(canonical({"complete_spec": spec, "dependencies": deps})).hexdigest()
        cache = {key(specimens["primary"]): raw(specimens["primary"])}
        outcomes = {}
        calls = 0
        for item in reversed(items):
            spec = item["spec"]
            identity = key(spec)
            if identity not in cache:
                calls += 1
                cache[identity] = raw(spec)
            outcomes[item["id"]] = cache[identity]
        return {"outcomes": outcomes, "successor_calls": calls}

    ordinary, ordinary_cost = dispatch.observed(conventional)
    results = {row["id"]: row["result"] for row in retained["outcomes"]}
    if (results != ordinary["outcomes"] or retained["verification_calls"] != 2 or retained["unresolved"]
            or ordinary["successor_calls"] != 2 or reset["unresolved"] != ["altered"]
            or [results[name]["accepted"] for name in LABELS] != [True, False, True]):
        raise ValueError("retained evidence, raw controls or ordinary comparator differs from the frozen contract")
    return {"results": results, "primary_training_calls": 1, "dependencies": deps,
            "retained": retained, "reset": reset, "ordinary": ordinary, "transfer": importer,
            "timings_wall_cpu_ns": {"retained_followup": retained_cost, "reset_followup": reset_cost,
                                    "ordinary_training_and_followup": ordinary_cost},
            "public_authority": "advisory-only; no wallet or signing interfaces in review subprocess"}


def certify(output, harness, *, review_script=None):
    output.mkdir(mode=0o700)
    (output / "seals").mkdir()
    write(output / "plan.json", PLAN | {"driver_sha256": file_hash(__file__), "public_policy_sha256": dispatch.POLICY_SHA256})
    specs = {name: digest("engine-queue-spec-v1", {"plan": wallet.read_json(output / "plan.json"), "job": name,
                                                 "queue": queue}) for name, queue in workloads().items()}
    crypto, seats, keys, genesis = material()
    omega_campaign.policies(genesis)
    write(output / "genesis.json", genesis)
    trace, refusals = [], []
    timer = perf_counter_ns()
    with committee(crypto, seats, keys, genesis, True) as (chain, include):
        def prepare(actor, action, data):
            proposal = native_sdk.proposal(chain(), actor, action, data)
            body = chain().transaction("compute", actor, proposal["payload"], valid_for=1)
            return ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))

        def execute(actor, action, data):
            packet = prepare(actor, action, data)
            height = chain().height + 1
            seal = include(packet)
            write(output / f"seals/{height:08}.json", seal)
            tx = transaction_id(packet)
            row = chain().state["compute"]["receipts"][tx]
            if row["status"] != "committed" or sdk.native_supply(chain())["total"] != supply:
                raise ValueError("native execution or supply verification failed")
            trace.append({"height": height, "actor": actor, "action": action, "job": data["job"],
                          "tx": tx, "fee": row["fee"]})

        def refuse(label, actor, action, data, reason):
            packet = prepare(actor, action, data)
            prove_refusal(chain(), packet, reason)
            refusals.append({"case": label, "height": chain().height, "packet": packet, "reason": reason})

        supply = sdk.native_supply(chain())["total"]
        for name in LABELS:
            execute(SPONSOR, "job_commission", {"job": name, "spec": specs[name], "worker": WORKER,
                    "reviewer": REVIEWER, "arbiter": ARBITER, "amount": PLAN["job_amounts"][name],
                    "expires": PLAN["deadlines"][name]})
        write(output / "funded-checkpoint.json", heads(chain()))
        run = subprocess.run([sys.executable, "-B", __file__, "measure", str(output), str(harness)],
                             capture_output=True, check=True, timeout=20)
        require = json.loads(run.stdout)
        if require != {"measurement": "complete"}:
            raise ValueError("measurement process did not finish")
        reviewer = __file__ if review_script is None else str(review_script)
        run = subprocess.run([sys.executable, "-B", reviewer, "review", str(output), str(harness)],
                             capture_output=True, check=True, timeout=30)
        evaluation = json.loads(run.stdout)
        write(output / "review.json", evaluation)
        submissions = {name: {"job": name, "spec": specs[name],
                       "evidence": digest("engine-queue-output-v1", wallet.read_json(output / f"{name}.json"))}
                       for name in LABELS}
        for name in LABELS:
            execute(WORKER, "job_submit", submissions[name])
        verdicts = {name: digest("engine-queue-verdict-v1", evaluation["results"][name]) for name in LABELS}
        good = submissions["primary"] | {"verdict": verdicts["primary"], "approve": True}
        refuse("worker-cannot-review", WORKER, "job_review", good, "named reviewer")
        refuse("changed-evidence-cannot-be-reviewed", REVIEWER, "job_review", good | {"evidence": submissions["altered"]["evidence"]}, "exact Job evidence")
        for name in LABELS:
            execute(REVIEWER, "job_review", submissions[name] | {"verdict": verdicts[name],
                    "approve": evaluation["results"][name]["accepted"]})
        refuse("rejected-job-cannot-be-accepted", SPONSOR, "job_accept", submissions["altered"] | {"verdict": verdicts["altered"]}, "exact approved evidence")
        refuse("rejected-escrow-refund-too-early", SPONSOR, "job_refund", {"job": "altered"}, "not eligible")
        execute(SPONSOR, "job_accept", submissions["primary"] | {"verdict": verdicts["primary"]})
        execute(SPONSOR, "job_refund", {"job": "altered"})
        execute(WORKER, "job_settle", {"job": "primary"})
        refuse("settled-reward-cannot-repeat", WORKER, "job_settle", {"job": "primary"}, "already resolved")
        execute(SPONSOR, "job_accept", submissions["successor"] | {"verdict": verdicts["successor"]})
        execute(WORKER, "job_settle", {"job": "successor"})
        write(output / "pins.json", heads(chain()))
    write(output / "trace.json", trace)
    write(output / "refusal-controls.json", refusals)
    write(output / "resources.json", {"wall_ns": perf_counter_ns() - timer, "validators": len(seats),
          "seal_bytes": sum(path.stat().st_size for path in (output / "seals").glob("*.json")),
          "transport": "four local mTLS validator processes", "external_cash": 0})
    return verify(output, harness, output / "pins.json")


def verify(output, harness, pins_path):
    pins = wallet.read_json(pins_path)
    genesis = wallet.read_json(output / "genesis.json")
    initial = NativeHistory(genesis, pins["chain_id"], seal_reader(output / "seals"))
    opening = initial.ledger.state["accounts"]
    expected = {"primary": ("settled", 9), "altered": ("refunded", 12), "successor": ("settled", 13)}
    saved_review = wallet.read_json(output / "review.json")
    rerun = review(output, harness)
    if rerun["results"] != saved_review["results"]:
        raise ValueError("fresh reviewer disagrees with the certified assessment")
    trace = wallet.read_json(output / "trace.json")
    controls = wallet.read_json(output / "refusal-controls.json")
    for control in sorted(controls, key=lambda row: row["height"]):
        height = control["height"]
        seal = wallet.read_json(output / f"seals/{height:08}.json")
        tip = ledger.block_id(seal["native_block"]["body"])
        current, _ = initial.advance(height, tip)
        prove_refusal(current, control["packet"], control["reason"])
    current, _ = initial.advance(pins["height"], pins["tip"])
    if heads(current) != pins or len(trace) != pins["height"]:
        raise ValueError("unexpected certified head or transaction count")
    witness = proof_bundle.load_history(output, pins)
    if witness.state_commitment() != current.state_commitment():
        raise ValueError("second installed replay path differs")
    fees = {SPONSOR: 0, WORKER: 0, REVIEWER: 0}
    for index, entry in enumerate(trace, 1):
        packet, = tuple(initial.blocks[index - 1]["body"]["transactions"])
        if (entry["height"] != index or entry["tx"] != transaction_id(packet) or entry["actor"] != packet["body"]["actor"]
                or entry["action"] != packet["body"]["payload"]["action"] or entry["job"] != packet["body"]["payload"]["input"]["job"]
                or entry["fee"] != current.state["compute"]["receipts"][entry["tx"]]["fee"]):
            raise ValueError("trace differs from signed transactions")
        fees[entry["actor"]] += entry["fee"]
    for name, (status, amount) in expected.items():
        row = current.state["compute"]["jobs"][name]
        evidence = digest("engine-queue-output-v1", wallet.read_json(output / f"{name}.json"))
        verdict = digest("engine-queue-verdict-v1", rerun["results"][name])
        spec = digest("engine-queue-spec-v1", {"plan": wallet.read_json(output / "plan.json"),
                                             "job": name, "queue": workloads()[name]})
        if (row["status"], row["amount"], row["escrow"], row["evidence"], row["verdict"], row["spec"]) != (
                status, amount, 0, evidence, verdict, spec):
            raise ValueError("settlement differs from the independently verified evidence")
    closing = current.state["accounts"]
    deltas = {name: closing[name]["balance"] - opening[name]["balance"] for name in (*fees, "collector")}
    if deltas != {SPONSOR: -22 - fees[SPONSOR], WORKER: 22 - fees[WORKER], REVIEWER: -fees[REVIEWER],
                  "collector": sum(fees.values())}:
        raise ValueError("complete native funds reconciliation differs")
    funded = wallet.read_json(output / "funded-checkpoint.json")
    earlier, _ = NativeHistory(genesis, funded["chain_id"], seal_reader(output / "seals")).advance(
        funded["height"], funded["tip"])
    if (heads(earlier) != funded or
            sum(row["escrow"] for row in earlier.state["compute"]["jobs"].values()) != sum(PLAN["job_amounts"].values())):
        raise ValueError("earlier escrow cannot be independently reconstructed")
    return {"status": "PASS_CONTROLLED_PUBLIC_VALUELESS_QUEUE", "pins": pins, "funded_checkpoint": funded,
            "settled_test": 22, "refunded_test": 12, "unresolved_escrow_test": 0, "fees_test": fees,
            "balance_deltas_test": deltas, "replayed_refusals": [item["case"] for item in controls],
            "validator_count": 4, "external_commercial_cash": 0, "native_review_process_common_admin": True,
            "causal_advantage_over_conventional": "NOT ESTABLISHED", "full_three_engine_qualification": "NOT ESTABLISHED"}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("measure", "review", "live", "verify"))
    parser.add_argument("output", type=lambda x: Path(x).resolve())
    parser.add_argument("harness", type=lambda x: Path(x).resolve())
    parser.add_argument("--pins", type=Path)
    run = parser.parse_args()
    if run.action == "measure":
        measure(run.output)
        result = {"measurement": "complete"}
    elif run.action == "review":
        result = review(run.output, run.harness)
    elif run.action == "live":
        result = certify(run.output, run.harness)
    else:
        if run.pins is None:
            parser.error("supply separate trusted pins for independent verification")
        result = verify(run.output, run.harness, run.pins)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
