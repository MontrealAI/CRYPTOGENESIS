#!/usr/bin/env python3
"""Independently adjudicate the frozen R17 cold-reply observation factorial."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


FREEZE_COMMIT = "c32a70af001a1e6ceaaa7e66bc1ad581bcb9a6d1"
FREEZE_SHA = "9902ebba3b58afffad14c5e50c9358003342e3ee95de2672c30906250363d10e"
TEST_SHA = "f8c60019176a05748c57da5fdfadd5169e3675792c18d8623480a32e4e32cc1c"
SOURCE_SPEC_SHA = "673ddedd53083237bcd3e1284aa81fadd11011ae6296f8f133d45b953ccf0649"
SOURCE_SPEC = Path("docs/evidence/omega-ascension/observation-frontier/sources.json")
CAPS = (1024, 2048, 4096, 8192)
PHASES = ("initial", "successor")
PLANNERS = ("exhaustive", "compiled")
MISSING = object()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode()


def unique(pairs):
    value = dict(pairs)
    require(len(value) == len(pairs), "duplicate JSON member")
    return value


def read(path, pin=None):
    raw = path.read_bytes()
    observed = digest(raw)
    require(pin is None or observed == pin, f"digest mismatch for {path.name}")
    value = json.loads(raw, object_pairs_hook=unique)
    canonical(value)
    return value, observed


def lookup(document, pointer):
    """Resolve the frozen pointer envelope without importing either study arm."""
    require(isinstance(pointer, str) and len(pointer) <= 2048, "invalid JSON pointer")
    if pointer == "":
        return document
    require(pointer.startswith("/") and not re.search(r"~(?![01])", pointer), "invalid JSON pointer")
    for part in pointer[1:].split("/"):
        name = part.replace("~1", "/").replace("~0", "~")
        if isinstance(document, dict) and name in document:
            document = document[name]
        elif isinstance(document, list) and re.fullmatch(r"0|[1-9][0-9]{0,8}", name):
            position = int(name)
            if position >= len(document):
                return MISSING
            document = document[position]
        else:
            return MISSING
    return document


def source_documents(root):
    catalog, _ = read(root / SOURCE_SPEC, SOURCE_SPEC_SHA)
    documents, pins = {}, {}
    for name, entry in catalog.items():
        path = (root / entry["path"]).resolve(strict=True)
        require(path.is_relative_to(root), "pinned source escapes its checkout")
        documents[name], pins[name] = read(path, entry["sha256"])
    return documents, pins


def direct_requirements(cases, documents):
    by_phase = {phase: {} for phase in PHASES}
    for case in cases:
        identifier = case["id"]
        require(isinstance(identifier, str) and identifier, "invalid case identifier")
        require(all(identifier not in phase for phase in by_phase.values()), f"duplicate requirement {identifier}")
        require(case["phase"] in PHASES and 1 <= len(case["checks"]) <= 8, f"invalid scope for {identifier}")
        values, keys = [], set()
        for check in case["checks"]:
            name, pointer, wanted = check["source"], check["pointer"], check["want"]
            actual = lookup(documents[name], pointer)
            keys.add((name, pointer))
            if check["test"] == "exists":
                require(type(wanted) is bool, f"invalid existence expectation for {identifier}")
                values.append((actual is not MISSING) is wanted)
            else:
                require(check["test"] == "equals" and actual is not MISSING
                        and not isinstance(actual, (dict, list)) and not isinstance(wanted, (dict, list)),
                        f"equality is not decidable from a scalar observation for {identifier}")
                values.append(canonical(actual) == canonical(wanted))
        by_phase[case["phase"]][identifier] = (all(values), keys)
    require(all(5 <= len(phase) <= 9 for phase in by_phase.values()), "invalid phase coverage")
    return by_phase


def adjudicate_phase(phase, direct):
    expected = {name: result for name, (result, _) in direct.items()}
    require(canonical(phase["exact_reference"]) == canonical(expected), "study direct reference differs")
    rows = {}
    for row in phase["rows"]:
        cap, equipped, planner = row["budget_bytes"], row["inherited_observations"], row["planner"]
        key = cap, equipped, planner
        require(type(cap) is int and cap in CAPS and type(equipped) is bool
                and planner in PLANNERS and key not in rows, "invalid or repeated factorial cell")
        answers, plan = row["answers"], row["plan"]
        require(answers.keys() == expected.keys() and all(value is None or type(value) is bool
                for value in answers.values()), "invalid answer inventory")
        selected = sorted(name for name, value in answers.items() if value is not None)
        require(plan["selected"] == selected, "answer inventory differs from planned selection")
        keys = sorted({key for name in selected for key in direct[name][1]})
        require(plan["keys"] == [list(key) for key in keys], "plan differs from the approved observation scope")
        require(type(plan["bytes"]) is int and 0 <= plan["bytes"] <= cap
                and bool(plan["bytes"]) == bool(selected), "reply-byte cap or empty selection inconsistency")
        errors = sum(answers[name] is not expected[name] for name in selected)
        require(errors == 0, "a definitive answer differs from independent source and expectation")
        totals = {"correct": len(selected), "errors": errors, "false_acceptances": 0,
                  "abstentions": len(expected) - len(selected)}
        require(all(type(row[name]) is int and row[name] == value for name, value in totals.items()),
                "reported answer counts differ from the checked answers")
        rows[key] = row
    require(len(rows) == len(CAPS) * 2 * len(PLANNERS), "incomplete registered factorial")
    for cap in CAPS:
        for equipped in (False, True):
            left, right = (rows[cap, equipped, algorithm] for algorithm in PLANNERS)
            require(left["answers"] == right["answers"] and all(left["plan"][key] == right["plan"][key]
                    for key in ("selected", "keys", "bytes")), "compiled planner differs from exact comparator")
    gains = {cap: rows[cap, True, "exhaustive"]["correct"] - rows[cap, False, "exhaustive"]["correct"]
             for cap in CAPS}
    require(all(gain >= 0 for gain in gains.values()), "equipped arm should include the unequipped option")
    costs = [dict(cap=cap, equipped=equipped, planner=planner, reply_bytes=row["plan"]["bytes"],
                  construction=row["construction"], verification=row["verification"], cache=row["quote_cache"])
             for (cap, equipped, planner), row in rows.items()]
    return gains, costs


def run(args):
    fidelity, fidelity_sha = read(args.fidelity, args.fidelity_sha256)
    required = {"status": "PASS", "source_commit": FREEZE_COMMIT, "test_sha256": TEST_SHA,
                "tests_run": 5, "failures": 0, "errors": 0}
    require(all(key in fidelity and canonical(fidelity[key]) == canonical(value) for key, value in required.items()),
            "an explicit PASS for the exact five frozen fidelity tests is required")
    requirements, requirements_sha = read(args.requirements, args.requirements_sha256)
    expected, expected_sha = read(args.expected, args.expected_sha256)
    require(set(expected) == {"verdicts"}, "invalid independently committed expectation receipt")
    documents, source_pins = source_documents(args.source_root.resolve(strict=True))
    direct = direct_requirements(requirements["requirements"], documents)
    direct_results = {name: outcome for group in direct.values() for name, (outcome, _) in group.items()}
    require(canonical(expected["verdicts"]) == canonical(direct_results),
            "independent expected and direct outcomes differ")
    report, report_sha = read(args.report)
    require(report["schema"] == "sovereign.successor-observation-study.v1" and report["production_authority"] is False
            and report["freeze_sha256"] == FREEZE_SHA and report["requirements_sha256"] == requirements_sha
            and report["phases"].keys() == direct.keys(), "report does not bind the admitted frozen campaign")
    calibration = report["calibration"]
    raw_receipt = canonical(calibration["receipt"])
    require(calibration["receipt"]["header"]["sources"] == source_pins
            and calibration["bytes"] == len(raw_receipt) and calibration["receipt_sha256"] == digest(raw_receipt),
            "calibration receipt does not bind the checked source pins and bytes")
    gains, costs = {}, {}
    for phase in PHASES:
        gains[phase], costs[phase] = adjudicate_phase(report["phases"][phase], direct[phase])
    common = [cap for cap in CAPS if all(gains[phase][cap] > 0 for phase in PHASES)]
    return {"adjudication": "PASS" if common else "FAIL", "shared_caps_with_gains": common, "coverage_gains": gains,
            "frozen_source": FREEZE_COMMIT, "report_sha256": report_sha, "requirements_sha256": requirements_sha,
            "expected_sha256": expected_sha, "fidelity_sha256": fidelity_sha, "planner_superiority": "ABSTAIN",
            "scope": "Cold compressed reply only; static, complete observation portfolios within the admitted transports.",
            "costs": {"replies": costs, "calibration": calibration, "execution": report["execution"],
                      "warm_ordinary_reuse": report["warm_ordinary_reuse"], "unpriced": report["scope"]["unpriced"],
                      "cap_exclusions": ["request bytes", "receipt/pin bootstrap", "calibration and retained setup"],
                      "complete_cost_established": False},
            "independent_calibrator_authenticated": False, "production_authority": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("report", "source-root", "requirements", "expected", "fidelity"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("expected", "fidelity"):
        parser.add_argument(f"--{name}-sha256", required=True)
    parser.add_argument("--requirements-sha256", help="Optionally verify the external requirements commitment.")
    try:
        outcome = run(parser.parse_args())
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
        print(json.dumps({"adjudication": "FAIL", "reason": str(error), "production_authority": False}, sort_keys=True))
        return 2
    print(json.dumps(outcome, indent=2, sort_keys=True))
    return 0 if outcome["adjudication"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
