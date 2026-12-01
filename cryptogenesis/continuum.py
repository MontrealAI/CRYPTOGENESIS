"""Run a bounded offline pass over the public source observer's durable log."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sqlite3

from . import assurance_requalification, continuity_program, frontier_change, source_monitor
from .codec import canonical, loads
from .continuity_research import Task
from .continuum_missions import evaluator_identity, run_selected
from .frontier_replay import replay
from .historical_compat import DEFAULT_FIXTURES
from .research_quarantine import FILE_LIMIT, PROGRAM_KIND, construct_candidate, continuity_candidate, stage_candidate
from .research_storage import HEX, read_bounded, retain, retained, sha256


CURSOR = "cryptogenesis.research.continuum-cursor.v1"
SEGMENT = "cryptogenesis.research.continuum-segment.v1"
CYCLE = "cryptogenesis.research.continuum-cycle.v1"
SEGMENT_LIMIT = 32


def _receipt(value):
    return type(value) is str and HEX.fullmatch(value) is not None


def _optional_receipt(value):
    return value is None or _receipt(value)


def specialist_generator_digest():
    source = read_bounded(Path(continuity_program.__file__), FILE_LIMIT)
    return sha256(canonical({"program_sha256": sha256(source), "method": "exact-conventional"}))


def construct_specialist(state, task_file, pin, policy_pin, *, parent_cycle=None):
    if not _receipt(pin) or not _receipt(policy_pin):
        raise ValueError("construction needs independent SHA-256 task and policy pins")
    source = read_bounded(task_file, FILE_LIMIT)
    if sha256(source) != pin:
        raise ValueError("construction task differs from its authorized SHA-256 pin")
    task = Task.read(loads(source))
    payload, explored = continuity_program.conventional_program(task)
    candidate = continuity_candidate(payload, kind=PROGRAM_KIND, generator_sha256=specialist_generator_digest(),
                                     policy_sha256=policy_pin)
    staged = stage_candidate(state, candidate, parent_cycle=parent_cycle)
    return {**staged, "construction_task_sha256": pin, "task_sha256": task.sha256,
            "explored_states": explored, "program_nodes": len(payload["nodes"])}


def show_cycle(state, receipt):
    result = retained(Path(state) / "cycles", receipt)
    if (type(result) is not dict or result.get("schema") != CYCLE
            or result.get("approval_authority") is not False):
        raise ValueError("receipt does not identify a public research cycle")
    return {**result, "cycle_receipt": receipt}


def _cursor(state):
    try:
        result = loads(read_bounded(state / "cursor.json", 4096))
    except FileNotFoundError:
        return {"schema": CURSOR, "observation": None, "cycle": None, "batch": None}
    if (type(result) is not dict or set(result) != {"schema", "observation", "cycle", "batch"}
            or result["schema"] != CURSOR or not _optional_receipt(result["observation"])
            or not _optional_receipt(result["cycle"])):
        raise ValueError("invalid Continuum cursor")
    if result["cycle"] is not None:
        show_cycle(state, result["cycle"])
    batch = result["batch"]
    if batch is not None and (
        type(batch) is not dict or set(batch) != {"target", "next_scan", "segment", "offset"}
        or not _receipt(batch["target"]) or not _optional_receipt(batch["next_scan"])
        or not _optional_receipt(batch["segment"]) or type(batch["offset"]) is not int
        or not 0 <= batch["offset"] < SEGMENT_LIMIT or batch["segment"] is None
        or (batch["next_scan"] is not None and batch["offset"] != 0)
    ):
        raise ValueError("invalid Continuum backlog")
    return result


def _prior(observation):
    if "prior_receipt" not in observation or not _optional_receipt(observation["prior_receipt"]):
        raise ValueError("invalid observer receipt ancestry")
    return observation["prior_receipt"]


def _scan(observer, state, cursor):
    """Write one newest-to-oldest page. Each earlier page points to the next."""
    batch = cursor["batch"]
    boundary = cursor["observation"]
    pending = batch["next_scan"]
    page = []
    while pending != boundary and len(page) < SEGMENT_LIMIT:
        if pending is None:
            raise ValueError("observer history diverges from the processed receipt")
        page.append(pending)
        pending = _prior(source_monitor.checked_receipt(observer, pending))
    if pending is None and boundary is not None:
        raise ValueError("observer history diverges from the processed receipt")
    if page:
        segment = {"schema": SEGMENT, "newest_first": page, "next": batch["segment"]}
        batch["segment"] = retain(state / "segments", segment)
    batch["next_scan"] = None if pending == boundary else pending
    source_monitor.save_cursor(state, cursor)


def _segment(state, receipt, offset):
    segment = retained(state / "segments", receipt)
    if (type(segment) is not dict or set(segment) != {"schema", "newest_first", "next"}
            or segment["schema"] != SEGMENT or type(segment["newest_first"]) is not list
            or not offset < len(segment["newest_first"]) <= SEGMENT_LIMIT
            or not all(map(_receipt, segment["newest_first"])) or not _optional_receipt(segment["next"])):
        raise ValueError("invalid Continuum backlog segment")
    return segment


def _dispatch(observer, state, cursor, observation, advisory, fixtures):
    route = replay(observer, state, advisory)
    checks = run_selected(route["objectives"], fixtures)
    report = {
        "schema": CYCLE, "approval_authority": False,
        "observation": observation, "advisory_receipt": advisory,
        "replay_receipt": route["replay_receipt"], "previous_cycle": cursor["cycle"],
        "portfolio_sha256": route["portfolio_sha256"], "evaluator_sources": evaluator_identity(),
        "changed_sources": sorted(route["changes"]), "missions": checks,
        "source_experiment": frontier_change.analyze(observer, state, route["changes"]),
        "source_experiment_files": {m.__name__: sha256(read_bounded(Path(m.__file__), 65536))
                                    for m in (frontier_change, frontier_change.evidence_binding)},
        "review_status": "publisher-and-dependency-review-required",
    }
    return retain(state / "cycles", report)


def _drain(observer, state, cursor, fixtures):
    """Consume oldest-first and execute at most one changed-source dispatch."""
    batch = cursor["batch"]
    consumed = 0
    latest_cycle = None
    requalifications = []
    while batch["segment"] is not None and consumed < SEGMENT_LIMIT:
        segment = _segment(state, batch["segment"], batch["offset"])
        ordered = segment["newest_first"][::-1]
        offset = batch["offset"]
        for receipt in ordered[offset:]:
            if consumed == SEGMENT_LIMIT:
                break
            record = source_monitor.checked_receipt(observer, receipt)
            if _prior(record) != cursor["observation"]:
                raise ValueError("observer receipt does not extend the processed history")
            proposed = source_monitor.review_advisory(observer, {**record, "receipt_sha256": receipt})
            if proposed and latest_cycle is not None:
                break
            requalifications.extend(assurance_requalification.queue_observation(observer, state, receipt, record))
            if proposed:
                advisory = sha256(canonical(proposed))
                latest_cycle = _dispatch(observer, state, cursor, receipt, advisory, fixtures)
                cursor["cycle"] = latest_cycle
            cursor["observation"] = receipt
            batch["offset"] += 1
            consumed += 1
        if batch["offset"] < len(ordered):
            break
        batch["segment"] = segment["next"]
        batch["offset"] = 0
    if batch["segment"] is None:
        if cursor["observation"] != batch["target"]:
            raise ValueError("processed receipts do not reach the observed head")
        cursor["batch"] = None
    source_monitor.save_cursor(state, cursor)
    return {"status": "dispatched" if latest_cycle else "advanced", "completed_observation": cursor["observation"],
            "new_cycle": latest_cycle, "latest_cycle": cursor["cycle"], "backlog": cursor["batch"] is not None,
            "consumed_observations": consumed, "requalifications": requalifications}


def advance(observer_state, state, *, fixtures=DEFAULT_FIXTURES):
    observer, output, fixtures = Path(observer_state), Path(state), Path(fixtures)
    if (observer.is_symlink() or output.resolve().is_relative_to(observer.resolve())
            or observer.resolve().is_relative_to(output.resolve())):
        raise ValueError("use separate observer and Continuum state directories")
    root = source_monitor.private_state(output)
    with source_monitor.lock(root):
        cursor = _cursor(root)
        observed = source_monitor.load_cursor(observer)
        if observed is None and (cursor["observation"] is not None or cursor["batch"] is not None):
            raise ValueError("the established observer cursor is missing")
        latest = observed["observation"] if observed else None
        batch = cursor["batch"]
        if batch is None:
            if latest == cursor["observation"]:
                return {"status": "idle", "completed_observation": latest, "latest_cycle": cursor["cycle"],
                        "new_cycle": None, "backlog": False, "consumed_observations": 0}
            batch = {"target": latest, "next_scan": latest, "segment": None, "offset": 0}
            cursor["batch"] = batch
        if batch["next_scan"] is not None:
            _scan(observer, root, cursor)
            if batch["next_scan"] is not None:
                return {"status": "scanning", "completed_observation": cursor["observation"],
                        "latest_cycle": cursor["cycle"], "new_cycle": None, "backlog": True,
                        "consumed_observations": 0}
        return _drain(observer, root, cursor, fixtures)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--observer-state", type=Path, help="read-only source-monitor state")
    action.add_argument("--show-cycle", metavar="SHA256", help="retrieve an already committed research cycle")
    action.add_argument("--construct-candidate", type=Path, metavar="TASK", help="build and stage a pinned defensive program")
    action.add_argument("--construct-specialist", type=Path, metavar="TASK", help="build an exact conventional program")
    action.add_argument("--stage-candidate", type=Path, metavar="JSON", help="stage a typed defensive candidate from outside the worker")
    parser.add_argument("--task-sha256", metavar="SHA256")
    parser.add_argument("--review-policy-sha256", metavar="SHA256")
    parser.add_argument("--parent-cycle", metavar="SHA256", help="link a recorded local cycle to the candidate")
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES, help="checkout of the pinned public archives")
    args = parser.parse_args(argv)
    pins = (args.task_sha256, args.review_policy_sha256)
    construction = args.construct_specialist or args.construct_candidate
    if construction and not all(pins):
        parser.error("construction needs --task-sha256 and --review-policy-sha256")
    if not construction and any(pins):
        parser.error("construction pins belong with a construction action")
    if args.parent_cycle and not (construction or args.stage_candidate):
        parser.error("--parent-cycle belongs with a candidate action")
    try:
        if args.parent_cycle:
            show_cycle(args.state, args.parent_cycle)
        if construction:
            constructor = construct_specialist if args.construct_specialist else construct_candidate
            result = constructor(args.state, construction, *pins, parent_cycle=args.parent_cycle)
        elif args.stage_candidate:
            result = stage_candidate(args.state, loads(read_bounded(args.stage_candidate, FILE_LIMIT)),
                                     parent_cycle=args.parent_cycle)
        elif args.show_cycle:
            result = show_cycle(args.state, args.show_cycle)
        else:
            result = advance(args.observer_state, args.state, fixtures=args.fixtures)
    except source_monitor.MonitorBusy:
        result = {"status": "already-running"}
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.exit(1, f"continuum: {error}\n")
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
