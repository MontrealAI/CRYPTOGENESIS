"""Compare exact per-claim validation, checkpoint reuse and a one-replay reference."""

from argparse import ArgumentParser
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from shutil import copyfile
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

from cryptogenesis.codec import canonical, digest
from sovereign_compute import native_jobs, ordinary_job_archive

from .. import native_history
from ..tokenogenesis.native_demo import KeylessCrypto
from ..tokenogenesis.productive_native import PAYER
from .engine import evaluate, mission_id, read_document, receipt, render
from .native import METHOD, PIN_FIELDS, evaluate_native, evaluate_native_batch


EXPECTED = ("NATIVE_CHECKPOINT_VERIFIED", "NATIVE_CHECKPOINT_VERIFIED", "NATIVE_CHECKPOINT_VERIFIED",
            "JOB_MISMATCH", "JOB_MISMATCH", "JOB_MISSING")


def _job(identity, record):
    return {"id": identity, "spec": record["spec"], "evidence": record["evidence"],
            "amount": str(record["amount"]), "status": record["status"]}


def missions_for(profile, archive, trust):
    """Freeze one checkpoint and two distinct expected outcomes before testing."""
    if profile == "validation-r1":
        pins = trust["claim"]
        paid = pins["job"]
        expiry = read_document(archive / "expiry-mission.json")
        spec = mission_id(expiry)
        slot = digest("validation-test-job-slot-v1", [spec, "expiry"])[:64]
        expired = {"id": native_jobs.bound_id(PAYER, slot), "spec": spec, "status": "refunded", "amount": "19",
                   "evidence": evaluate(expiry, read_document(archive / "expiry-evidence.json"))["receipt"]}
    else:
        pins = trust
        archive_receipt = read_document(archive / "jobs.json")
        records = archive_receipt["terminal_records"]
        if digest("tokenogenesis-productive-terminal-jobs-v1", records) != trust["terminal_job_commitment"]:
            raise ValueError("older terminal Jobs differ from the retained commitment")
        paid, expired = [_job(identity, records[identity]) for identity in
                         (archive_receipt["jobs"][name] for name in ("service", "expiry"))]
    common = {key: pins[key] for key in PIN_FIELDS}

    def request(name, job=None):
        claim = {"kind": "native-checkpoint" if job is None else "native-job-settlement", **common}
        if job is not None:
            claim["job"] = job
        return {"version": 1, "id": name, "purpose": "Check one prescribed claim against retained TEST evidence.",
                "claim": claim}

    absent = native_jobs.bound_id("absent", digest("validation-trial-unregistered-slot-v1", common)[:64])
    return [request("terminal-checkpoint"), request("settled-payment", paid), request("expired-refund", expired),
            request("different-amount", {**paid, "amount": str(int(paid["amount"]) + 1)}),
            request("different-evidence", {**expired, "evidence": common["chain_id"]}),
            request("absent-job", {**paid, "id": absent})]


def _one_replay_reference(missions, archive):
    """Specialist baseline that hoists the replay, terminal digest and state read."""
    claims = [mission["claim"] for mission in missions]
    first = claims[0]
    genesis = read_document(archive / "genesis.json")
    with closing(native_history.NativeHistory(genesis, first["chain_id"], native_history.seal_reader(archive / "seals"),
                                              retain_blocks=False, backend=KeylessCrypto())) as history:
        chain, _ = history.advance(first["height"], first["tip"])
        checkpoint = {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip,
                      "state_root": chain.state_commitment()}
        if any(c[key] != checkpoint[key] for c in claims for key in PIN_FIELDS):
            raise ValueError("reference workload requires a matched checkpoint")
        jobs = ordinary_job_archive.records(chain.state["compute"])
        results = []
        for mission, claim in zip(missions, claims, strict=True):
            reason, status = "NATIVE_CHECKPOINT_VERIFIED", "PASS"
            observed = checkpoint.copy()
            if "job" in claim:
                expectation = claim["job"]
                actual = jobs.get(expectation["id"])
                if actual is None:
                    reason, status = "JOB_MISSING", "FAIL"
                else:
                    observed["job"] = _job(expectation["id"], actual)
                    if observed["job"] != expectation or actual["escrow"]:
                        reason, status = "JOB_MISMATCH", "FAIL"
            results.append(receipt(mission_id(mission), METHOD, status, reason, observed, observed))
    return results


def _measure(procedure, missions, archive):
    count = 0
    original = native_history.verify_certified

    def verify(*args, **kwargs):
        nonlocal count
        count += 1
        return original(*args, **kwargs)

    with patch.object(native_history, "verify_certified", verify):
        start, cpu = perf_counter_ns(), process_time_ns()
        checked = procedure(missions, archive)
        result = canonical(checked)
        stats = {"elapsed_ns": perf_counter_ns() - start, "process_cpu_ns": process_time_ns() - cpu,
                 "verified_seals": count, "receipts": len(checked)}
    return checked, result, stats


def _controls(missions, archive, passed):
    incorrect = deepcopy(missions)
    for row in incorrect:
        row["claim"]["state_root"] = row["claim"]["chain_id"]
    different = evaluate_native_batch(incorrect, archive)
    if any(r["status"] != "FAIL" or r["reason"] != "CHECKPOINT_MISMATCH" for r in different):
        raise ValueError("a mismatched state pin admitted a batch")

    with TemporaryDirectory() as tmp:
        partial = Path(tmp)
        seals = partial / "seals"
        seals.mkdir()
        copyfile(archive / "genesis.json", partial / "genesis.json")
        for height in range(1, missions[0]["claim"]["height"]):
            name = f"{height:08d}.json"
            copyfile(archive / "seals" / name, seals / name)
        interrupted = evaluate_native_batch(missions, partial)
    if any(r["status"] != "ABSTAIN" or r["reason"] != "NATIVE_EVIDENCE_UNAVAILABLE" for r in interrupted):
        raise ValueError("incomplete evidence acquired a batch verdict from earlier work")
    if canonical(evaluate_native_batch(missions, archive)) != passed:
        raise ValueError("retry changed a fully checked result")
    return {"wrong_state_pin": "FAIL", "missing_last_seal": "ABSTAIN", "complete_retry": "MATCH"}


def study(profile, archive, trust, repetitions):
    missions = missions_for(profile, archive, trust)
    methods = {
        "separate_checks": lambda batch, folder: [evaluate_native(mission, folder) for mission in batch],
        "batch_verifier": evaluate_native_batch,
        "one_replay_reference": _one_replay_reference,
    }
    samples = {name: [] for name in methods}
    canonical_reference = None
    order = list(methods)
    height = missions[0]["claim"]["height"]
    expected_work = dict.fromkeys(methods, height)
    expected_work["separate_checks"] *= len(missions)
    for repetition in range(repetitions):
        for name in order[repetition % len(order):] + order[:repetition % len(order)]:
            checked, encoded, timings = _measure(methods[name], missions, archive)
            if tuple(row["reason"] for row in checked) != EXPECTED or timings["verified_seals"] != expected_work[name]:
                raise ValueError(f"{profile}: outcome or replay work changed for {name}")
            if canonical_reference is None:
                canonical_reference = encoded
            elif encoded != canonical_reference:
                raise ValueError(f"{profile}: receipt bytes changed for {name}")
            samples[name].append(timings)
    return {"profile": profile, "height": height, "contracts": len(missions), "outcomes": list(EXPECTED),
            "receipt_payload": digest("native-batch-campaign-receipts-v1", checked), "identical_receipts": True,
            "samples": samples, "controls": _controls(missions, archive, canonical_reference),
            "median_elapsed_ns": {name: int(median(row["elapsed_ns"] for row in rows)) for name, rows in samples.items()}}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--pin", type=Path, required=True)
    parser.add_argument("--profile", required=True, choices=("validation-r1", "productive-r2"))
    parser.add_argument("--repetitions", type=int, choices=range(1, 11), default=3)
    args = parser.parse_args(argv)
    print(render(study(args.profile, args.archive, read_document(args.pin), args.repetitions)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
