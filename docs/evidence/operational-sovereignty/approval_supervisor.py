"""Prewarm the original valueless R12 approval and preserve its only submission."""

from argparse import ArgumentParser
from contextlib import closing, contextmanager
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic_ns, sleep, time_ns
import fcntl
import json
import os
import shutil
import signal
import stat
import sys

from cryptogenesis import certified_time, wallet
from qualification import versioned_seals
from qualification.native_history import NativeHistory, seal_reader
from qualification.public_commerce import pins

import start_live
from observed_cold_finish import ObservedColdNetwork
from physical_hold import boot_identity, hold_bounds
from resume_existing_expiry import count_private_effects
from schedule_live import write_state

EXPIRY_PIN = "cd9d43aa9e33edf2ca4a3a5131a8a2c971a61968db9ad62ed6eb592180da80ae"
SCHEDULE = "08b23853"
SECOND = 10**9
START = 45
HEAD = 46
NEXT = HEAD + 1
REMAINING_LIMIT = 86_420
POST_DUE_LIMIT = 3_600
APPROVAL_ESCROW = 100_000_000


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest_file(path):
    return sha256(path.read_bytes()).hexdigest()


@contextmanager
def exclusive(private):
    path = private / "live-supervisor.lock"
    descriptor = os.open(path, os.O_RDWR | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as lock:
        initial = os.fstat(lock.fileno())
        require(stat.S_ISREG(initial.st_mode) and initial.st_nlink == 1 and initial.st_mode & 0o077 == 0,
                "original supervisor fence is not an ordinary private file")
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(os.path.samestat(initial, path.stat(follow_symlinks=False)),
                "original supervisor fence was replaced")
        yield


def pinned_chain(history_path, expiry_pin, launch):
    require(digest_file(expiry_pin) == EXPIRY_PIN, "independent h46 pin bytes differ")
    trusted = wallet.read_json(expiry_pin)
    require(trusted == wallet.read_json(history_path / "pins.json") and trusted["height"] == HEAD,
            "campaign current pin differs from the independently retained h46 result")
    read = seal_reader(history_path / "seals")
    native = wallet.read_json(history_path / "genesis.json")
    with closing(NativeHistory(native, trusted["chain_id"], read, retain_blocks=False)) as replay:
        before, _ = replay.advance(START, launch["tip"])
        require(pins(before) == launch, "original h45 launch checkpoint differs")
        current, _ = replay.advance(HEAD, trusted["tip"])
        require(pins(current) == trusted, "verified expiry continuation differs")
    return before, current, trusted


def disposition_is_clear(history, private, trusted):
    require(wallet.read_json(history / "pins.json") == trusted and
            not (history / "HOLD-FINISH-APPROVAL.json").exists() and
            not any(int(path.stem) > HEAD for subtree in ("attempts", "steps", "live-rounds")
                    for path in (history / subtree).glob("*.json")) and
            not any(height > HEAD for height in versioned_seals.heights(history / "seals")),
            "approval submission evidence requires reconciliation")
    return count_private_effects(private, trusted)


def load_probe(path):
    spec = spec_from_file_location("r13_live_readiness", path)
    require(spec is not None and spec.loader is not None, "readiness verification module unavailable")
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def stage_approval(history, private, start, stage):
    worked = hold_bounds(history, private, start, "approval")
    require(stage["hold"] == "approval" and stage["status"] == "scheduled" and
            "attempted_at_unix_seconds" not in stage and worked["duration_seconds"] == 86_400 and
            stage["eligible_attempt_monotonic_ns"] == worked["eligible_attempt_monotonic_ns"] and
            stage["exclusive_cutoff_unix_seconds"] == start["holds"]["approval_cutoff"] == 1796506814 and
            stage["collection_tip"] == worked["anchor"]["tip"] and
            stage["collection_boot_identity_sha256"] == worked["anchor"]["boot_identity_sha256"],
            "original approval eligibility or unspent authority differs")
    return worked


def expected_permit(trusted, start, stage, schedule_digest):
    return {"schema": "sovereign.r13.original-approval-permit.v1", "chain_id": trusted["chain_id"],
            "parent": trusted["tip"], "source": start_live.SOURCE, "schedule_sha256": schedule_digest,
            "job": start["holds"]["approval_job"], "action": "finalizeJob",
            "exclusive_cutoff_unix_seconds": stage["exclusive_cutoff_unix_seconds"],
            "eligible_attempt_monotonic_ns": stage["eligible_attempt_monotonic_ns"],
            "profile": "valueless-only"}


def read_permit(path, expectation):
    if not path.exists():
        return False
    meta = path.stat(follow_symlinks=False)
    require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and meta.st_mode & 0o077 == 0,
            "operator permit is not an ordinary private file")
    require(wallet.read_json(path) == expectation, "operator permit differs from the original approval")
    return True


def stage_health(public, status, trusted=None, **fields):
    report = {"schema": "sovereign.r13.operational-health.v1", "status": status, "wall_unix_ns": time_ns(),
              "monotonic_ns": monotonic_ns(), "head": trusted, **fields}
    wallet.write_json(public / "HEALTH.json", report, replace=True)
    return report


def append_journal(public, report):
    encoded = json.dumps(report, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    with (public / "HEALTH-EVENTS.jsonl").open("ab") as journal:
        journal.write(encoded)
        journal.flush()
        os.fsync(journal.fileno())


def guarded_attempt(history, private, public, network, probe, stage, start, trusted, journey, initial_digest):
    elapsed = stage_approval(history, private, start, stage)
    status = probe.observe(network)
    require(status["preconditions_met"] and elapsed["observed_elapsed_ns"] >= 86_400 * SECOND and
            time_ns() // SECOND >= stage["eligible_attempt_unix_seconds"],
            "original elapsed-time, network or conservative clock gate is closed")
    require(digest_file(history / "HOLD-SCHEDULE.json") == initial_digest,
            "approval schedule changed before dispatch")
    disposition_is_clear(history, private, trusted)
    permit = expected_permit(trusted, start, stage, initial_digest)
    require(read_permit(private / "r13-approval-permit.json", permit), "exact operator permit absent")
    job = start["holds"]["approval_job"]
    require(journey.amount("preflight-challenge", "challengePeriodAfterApproval") == 86_400 and
            journey.amount("preflight-escrow", "lockedEscrow") == APPROVAL_ESCROW and
            journey.query("preflight-job", "getJobCore", (job,))[5] is False,
            "outstanding approval application state differs")
    schedule = wallet.read_json(history / "HOLD-SCHEDULE.json")
    schedule["stages"][1].update(status="attempting", attempted_at_unix_seconds=time_ns() // SECOND,
                                 attempted_at_monotonic_ns=monotonic_ns())
    wallet.write_json(public / "APPROVAL-ATTEMPT-BOUNDARY.json", permit | {"head": trusted})
    write_state(history, schedule)
    applied = journey.call("live-hold-approval", "finalizeJob", (job,), actor=start_live.EMPLOYER, gas=900_000)
    cutoff = stage["exclusive_cutoff_unix_seconds"]
    stamp = journey.timestamp()
    require(stamp > cutoff and applied["outcome"] == "success" and
            journey.query("terminal-hold", "getJobCore", (job,))[5] is True,
            "the original approval has no verified terminal effect")
    terminal = pins(journey.chain)
    require(terminal["height"] == NEXT, "approval did not yield the exact next block")
    report = {"status": "CERTIFIED_AFTER_LIVE_ELAPSE", "head": terminal, "hold": "approval",
              "timestamp": stamp, "seconds_after_cutoff": stamp - cutoff, "original_duration_seconds": 86_400,
              "same_boot_observed_elapsed_ns_before_submission": elapsed["observed_elapsed_ns"],
              "collection_anchor": elapsed["anchor"], "outcome": applied["outcome"],
              "peers": start_live.clock_handoff(journey, private),
              "liabilities_micro_units": {name: journey.amount(name, name) for name in start_live.LIABILITIES}}
    require(not any(report["liabilities_micro_units"].values()), "unexpected outstanding application liabilities")
    result = history / "HOLD-FINISH-APPROVAL.json"
    wallet.write_json(result, report)
    wallet.write_json(public / "APPROVAL-TERMINAL-PIN.json", terminal)
    schedule["stages"][1].update(status="certificate_retained", finished_at_unix_seconds=time_ns() // SECOND,
                                 exit_code=0, receipt_sha256=digest_file(result))
    write_state(history, schedule)
    return terminal


def supervise(args):
    history, private, public = (value.resolve() for value in (args.history, args.private_root, args.evidence))
    require(private.is_dir() and private.stat().st_mode & 0o077 == 0 and
            not history.is_relative_to(private) and not public.is_relative_to(private),
            "operator custody must stay on its private volume")
    require(start_live.verify_source() == start_live.SOURCE, "unexpected signed-domain source")
    public.mkdir(mode=0o700, exist_ok=True)
    with exclusive(private):
        start = wallet.read_json(history / "HOLD-START.json")
        current_schedule = history / "HOLD-SCHEDULE.json"
        initial_digest = digest_file(current_schedule)
        require(initial_digest == args.schedule_sha256, "retained post-expiry schedule SHA-256 differs")
        scheduled = wallet.read_json(current_schedule)
        expiry, stage = scheduled["stages"]
        require(scheduled["launch_pin"] == start["head"] and expiry["status"] == "certificate_retained" and
                expiry["receipt_sha256"] == digest_file(history / "HOLD-FINISH-EXPIRY.json") and
                start["artifact_sha256"] == digest_file(args.artifacts) and start["external_receipts"] == 0,
                "prior expiry or exact application artifacts differ")
        stage_approval(history, private, start, stage)
        append_journal(public, stage_health(public, "VERIFYING_CERTIFIED_HISTORY"))
        before, current, trusted = pinned_chain(history, args.expiry_pin, start["head"])
        peer_stores = disposition_is_clear(history, private, trusted)
        genesis, fixture_pin, fixture, _ = start_live.restore(private / "fixture", private / "wallets.json")
        require(fixture_pin["fixture"] == "disposable" and genesis["native_asset"]["symbol"] == "TEST" and
                "financial_authority" not in genesis and fixture.ledger.chain_id == trusted["chain_id"] and
                current.genesis == genesis and len(fixture.roles) == 4,
                "original valueless fixture identity or scope differs")
        application = start_live.artifacts(args.artifacts)
        require(shutil.disk_usage(private).free >= 16 * 1024**2, "operator storage headroom below 16 MiB")
        append_journal(public, stage_health(public, "PREWARMING_VALIDATORS", trusted, stores=peer_stores))
        start_live.RestartableLiveNetwork = ObservedColdNetwork
        with start_live.peer_network(private, fixture, current) as network:
            probe_module = load_probe(args.probe)
            clock = certified_time.LiveClock()
            probe = probe_module.ReadinessProbe(before, trusted, stage, clock=clock, boot_identity=boot_identity)
            fixture.ledger = current
            journey = start_live.LiveJourney(history, fixture, application, network)
            journey.addresses = start["addresses"]
            require(journey.amount("opening-approval-escrow", "lockedEscrow") == APPROVAL_ESCROW,
                    "original one-day escrow differs from the h46 certified liability")
            expected = expected_permit(trusted, start, stage, initial_digest)
            wallet.write_json(public / "EXPECTED-OPERATOR-PERMIT.json", expected, replace=True)
            status_key = None
            deadline = stage["eligible_attempt_monotonic_ns"] + POST_DUE_LIMIT * SECOND
            restarts = set()
            while monotonic_ns() <= deadline:
                require(digest_file(current_schedule) == initial_digest, "retained schedule changed while observing")
                require(boot_identity() == stage["collection_boot_identity_sha256"], "original boot identity changed")
                for name, process in tuple(network.members.items()):
                    if not process.is_alive():
                        require(name not in restarts, "peer exhausted its single idle recovery")
                        disposition_is_clear(history, private, trusted)
                        network.stop(name)
                        network.start((name,))
                        restarts.add(name)
                        append_journal(public, stage_health(public, "IDLE_PEER_RECOVERED", trusted, peer=name))
                report = probe.observe(network)
                require(shutil.disk_usage(private).free >= 16 * 1024**2, "operator storage headroom below 16 MiB")
                permitted = read_permit(private / "r13-approval-permit.json", expected)
                key = (report["network_ready"], report["clock_ready"], report["temporally_eligible"], permitted)
                state = "WAITING_ORIGINAL_DEADLINE" if report["network_ready"] and report["clock_ready"] else "NOT_READY"
                if report["temporally_eligible"]:
                    state = "ELIGIBLE_WAITING_OPERATOR" if not permitted else "ELIGIBLE_CHECKING_DISPATCH"
                heartbeat = stage_health(public, state, trusted, readiness=report, permit_present=permitted,
                                         recovered_peers=sorted(restarts),
                                         cutoff_unix_seconds=stage["exclusive_cutoff_unix_seconds"])
                if key != status_key:
                    append_journal(public, heartbeat)
                    print(state, flush=True)
                    status_key = key
                if permitted and report["preconditions_met"]:
                    terminal = guarded_attempt(history, private, public, network, probe, stage, start, trusted,
                                               journey, initial_digest)
                    append_journal(public, stage_health(public, "CERTIFICATE_RETAINED_REPLAY_REQUIRED", terminal))
                    return
                remaining = (stage["eligible_attempt_monotonic_ns"] - monotonic_ns() + SECOND - 1) // SECOND
                require(remaining <= REMAINING_LIMIT, "retained duration exceeds the bounded campaign")
                sleep(min(45, max(2, remaining)) if remaining > 0 else 15)
            raise ValueError("bounded finalization window closed with no certified settlement")


def main():
    parser = ArgumentParser(description=__doc__)
    for field in ("history", "private-root", "evidence", "artifacts", "expiry-pin", "probe"):
        parser.add_argument("--" + field, required=True, type=Path)
    parser.add_argument("--schedule-sha256", required=True)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("operator requested orderly stop"))
    try:
        supervise(args)
    except (ValueError, OSError) as exc:
        print(f"Operator reconciliation required: {exc}", file=sys.stderr, flush=True)
        raise


if __name__ == "__main__":
    main()
