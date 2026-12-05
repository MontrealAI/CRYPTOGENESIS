"""Read-only planning for the unattempted first terminal stage of a fresh campaign."""

from argparse import ArgumentParser
from hashlib import sha256 as digest
import json
import os
from pathlib import Path
import re
import sqlite3
from subprocess import SubprocessError, check_output
import sys

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from qualification import versioned_seals

from prepare import SOURCE, campaign_fence, identify_runtime, prepared_campaign, require, sha256


def retained_json(path, expected):
    require(re.fullmatch(r"[0-9a-f]{64}", expected or "") and sha256(path) == expected,
            f"independently retained digest differs: {path.name}")
    return wallet.read_json(path)


def present(path):
    return path.exists() or path.is_symlink()


def require_clear_history(history, custody, head):
    message = "terminal evidence requires reconciliation before any new plan"
    require(wallet.read_json(history / "pins.json") == head, message)
    require(not any(history.glob("HOLD-FINISH-*.json"))
            and not any(history.glob("*ATTEMPT-BOUNDARY.json"))
            and not any((history.parent).glob("*ATTEMPT-BOUNDARY.json"))
            and not any(present(custody / f"live-finish-{hold}.log") for hold in ("expiry", "approval")), message)
    heights = versioned_seals.heights(history / "seals")
    require(all(height <= head["height"] for height in heights), message)
    for directory in ("attempts", "steps", "live-rounds", "seals"):
        require(all(path.stem.isdecimal() and int(path.stem) <= head["height"]
                    for path in (history / directory).glob("*.json")), message)


def stock_plan(args, history, custody, artifacts):
    clock_script = args.kit / "real-clock" / "schedule_live.py"
    env = os.environ | {"PYTHONPATH": os.pathsep.join(map(str, (args.source, args.kit / "journey"))),
                        "PYTHONNOUSERSITE": "1"}
    raw = check_output([sys.executable, "-B", str(clock_script), "--plan", "--evidence", str(history),
                        "--pin", str(args.start_pin), "--private-root", str(custody), "--artifacts", str(artifacts)],
                       env=env, timeout=1_200)
    return json.loads(raw)


def verify_stage_intervals(plan, head, record, holds, anchors):
    require(plan["schema"] == "sov.valueless-live-holds.supervisor.v1"
            and plan["source"] == SOURCE and plan["launch_pin"] == head and plan["external_receipts"] == 0
            and plan["artifact_sha256"] == record["application_artifacts_sha256"],
            "derived stock schedule differs from the funded start")
    for stage, (hold, interval, event) in zip(plan["stages"],
            (("expiry", 3_600, "assignment"), ("approval", 86_400, "approval")), strict=True):
        anchor = anchors[hold]
        cutoff = holds[hold + "_cutoff"]
        require(stage["hold"] == hold and stage["status"] == "scheduled"
                and stage["required_same_boot_elapsed_seconds"] == interval
                and stage["exclusive_cutoff_unix_seconds"] == cutoff == holds[event + "_timestamp"] + interval
                and stage["eligible_attempt_unix_seconds"] == cutoff + plan["max_clock_error_seconds"] + 2
                and stage["eligible_attempt_monotonic_ns"] ==
                    anchor["observed_after_collection_monotonic_ns"] + interval * 10**9
                and stage["projected_earliest_wall_unix_ns"] ==
                    max(stage["eligible_attempt_unix_seconds"] * 10**9,
                        anchor["observed_after_collection_wall_ns"] + interval * 10**9)
                and stage["collection_height"] == anchor["height"] == holds[event + "_height"]
                and stage["collection_tip"] == anchor["tip"]
                and stage["collection_boot_identity_sha256"] == anchor["boot_identity_sha256"] ==
                    anchors["boot_identity_sha256"],
                f"derived {hold} schedule changes the retained collection or duration")


def audit(args):
    evidence, custody, artifacts, record = prepared_campaign(args.root, args.prepared_sha256)
    history = evidence / "history"
    with campaign_fence(custody, read_only=True):
        require(history.is_dir() and not history.is_symlink(), "funded campaign history is unavailable")
        funded_path = evidence / "FUNDED-START.json"
        funded = retained_json(funded_path, args.funded_start_sha256)
        head = retained_json(args.start_pin, args.start_pin_sha256)
        require(head["chain_id"] == record["chain_id"] and type(head["height"]) is int and head["height"] > 0
                and funded["status"] == "FUNDED_START_AWAITING_INDEPENDENT_PIN"
                and funded["prepared_sha256"] == args.prepared_sha256 and funded["head"] == head,
                "funded receipt and independent start differ from the prepared campaign")
        intent = wallet.read_json(evidence / "STARTUP-INTENT.json")
        require(intent["prepared_sha256"] == args.prepared_sha256 and intent["chain_id"] == head["chain_id"]
                and intent["source"] == SOURCE, "startup intent differs from the prepared campaign")
        start = retained_json(history / "HOLD-START.json", funded["hold_start_sha256"])
        anchors = retained_json(history / "HOLD-COLLECTION-ANCHORS.json", funded["collection_anchors_sha256"])
        holds = start["holds"]
        require(start["head"] == anchors["head"] == head and start["source"] == SOURCE
                and start["artifact_sha256"] == record["application_artifacts_sha256"]
                and holds == funded["holds"] and holds["duration_seconds"] == 3_600
                and holds["original_challenge_seconds"] == 86_400,
                "retained start or collection anchors differ from the funded campaign")
        require(sha256(history / "genesis.json") == record["genesis_sha256"]
                and sha256(history / "fixture-pins.json") == record["genesis_pins_sha256"],
                "public genesis or application pins differ from preparation")
        require_clear_history(history, custody, head)

        existing = history / "HOLD-SCHEDULE.json"
        schedule = None
        if present(existing):
            schedule = retained_json(existing, args.schedule_sha256)
            require(all(stage["status"] == "scheduled" for stage in schedule["stages"]),
                    "retained terminal schedule requires reconciliation")
        else:
            require(args.schedule_sha256 is None, "retained schedule is absent")

        plan = stock_plan(args, history, custody, artifacts)
        verify_stage_intervals(plan, head, record, holds, anchors)
        if schedule is not None:
            metadata = {"supervisor_pid", "enrolled_at_unix_seconds"}
            require({key: value for key, value in schedule.items() if key not in metadata} == plan
                    and sha256(existing) == args.schedule_sha256,
                    "retained schedule differs from the unattempted derived plan")
        else:
            require(not present(existing), "schedule appeared during the readback")
        require_clear_history(history, custody, head)
    return {"schema": "sovereign.r12.prospective-terminal-plan.v1", "status": "READ_ONLY_PLAN_VERIFIED",
            "authorization": "NONE", "live_quorum_and_signer_journals_observed": False,
            "prepared_sha256": args.prepared_sha256, "funded_start_sha256": args.funded_start_sha256,
            "start_pin_sha256": args.start_pin_sha256, "retained_schedule_sha256": args.schedule_sha256,
            "derived_plan_sha256": digest(canonical(plan) + b"\n").hexdigest(), "plan": plan}


def main():
    cli = ArgumentParser(description=__doc__)
    for name in ("root", "kit", "source", "start-pin"):
        cli.add_argument("--" + name, type=Path, required=True)
    for name in ("prepared", "funded-start", "start-pin", "schedule"):
        cli.add_argument("--" + name + "-sha256", required=name != "schedule")
    args = cli.parse_args()
    args.root = args.root.absolute()
    try:
        args.source = args.source.resolve(strict=True)
        args.kit = args.kit.resolve(strict=True)
        identify_runtime(args.source, args.kit)
        plan = audit(args)
    except (KeyError, OSError, TypeError, ValueError, sqlite3.Error, SubprocessError) as error:
        cli.exit(2, f"terminal preflight blocked: {error}\n")
    print(json.dumps(plan, sort_keys=True))


if __name__ == "__main__":
    main()
