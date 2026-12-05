#!/usr/bin/env python3
"""Check the frozen R18 calibration inheritance trial from pinned raw evidence."""

import argparse
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


REVISION = "a8ddcb2e73d6e1bfc4dcd6f615d36f811bc27bcd"
FREEZE_SHA = "a38fa006827ef8ac0e4c1d168988874fa05fb560ca9bdb55f846b3623f8a75c7"
TEST_SHA = "5e2c3753d6796e988c1939f817615abc5e4d3cf90aeb9617c0db93adeb62129e"
SOURCE_SPEC_SHA = "4b4bbbe525a63953869c822530c78fc658e01ceaf8125d3308ed788ce570c20f"
SOURCE_SPEC = Path("docs/evidence/omega-ascension/calibration-inheritance/sources.json")
CATALOG_PINS = {
    "initial": "523ebbc46f70ad900e0136ecce6748cb5e9f48e6063d12fa65965c6299a93bee",
    "successor": "36729ea9d1f4c513b185782ddb2f608ccbdfabc9c17e8d4a69594a8f0aa7dce1",
}
PHASES = ("initial", "successor")
MISSING = object()
PAD = sha256(b"sovereign.observation.empty.v1").digest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode()


def unique(pairs):
    value = dict(pairs)
    require(len(value) == len(pairs), "duplicate JSON member")
    return value


def read(path, pin=None):
    raw = path.read_bytes()
    require(pin is None or digest(raw) == pin, f"digest mismatch for {path.name}")
    value = json.loads(raw, object_pairs_hook=unique)
    canonical(value)
    return raw, value


def lookup(document, pointer):
    """Evaluate bounded JSON pointers directly, with an explicit missing sentinel."""
    require(isinstance(pointer, str) and len(pointer) <= 2048, "invalid JSON pointer")
    if pointer == "":
        return document
    require(pointer.startswith("/") and not re.search(r"~(?![01])", pointer), "invalid JSON pointer")
    for token in pointer[1:].split("/"):
        member = token.replace("~1", "/").replace("~0", "~")
        if isinstance(document, dict) and member in document:
            document = document[member]
        elif isinstance(document, list) and re.fullmatch(r"0|[1-9][0-9]{0,8}", member):
            index = int(member)
            if index >= len(document):
                return MISSING
            document = document[index]
        else:
            return MISSING
    return document


def materials(root):
    _, definitions = read(root / SOURCE_SPEC, SOURCE_SPEC_SHA)
    require(set(definitions) == set(PHASES), "invalid two-phase source list")
    raw, documents, pins = {}, {}, {}
    for phase in PHASES:
        raw[phase], documents[phase], pins[phase] = {}, {}, {}
        for name, entry in definitions[phase].items():
            path = (root / entry["path"]).resolve(strict=True)
            require(path.is_relative_to(root), "pinned source escapes its checkout")
            raw[phase][name], documents[phase][name] = read(path, entry["sha256"])
            pins[phase][name] = entry["sha256"]
        parent = None if phase == "initial" else CATALOG_PINS["initial"]
        catalog = {"schema": "sovereign.calibration-catalog.v1", "scope": "read-only engineering observations",
                   "revision": phase, "previous_catalog": parent, "sources": pins[phase]}
        require(digest(canonical(catalog)) == CATALOG_PINS[phase], f"catalogue pin mismatch for {phase}")
    return raw, documents, pins


def evaluate(cases, documents):
    verdicts = {phase: {} for phase in PHASES}
    pointers = {phase: set() for phase in PHASES}
    require(8 <= len(cases) <= 16, "invalid requirement count")
    seen = set()
    for case in cases:
        phase, name, check = case["phase"], case["id"], case["check"]
        require(set(case) == {"id", "phase", "check"} and phase in PHASES
                and isinstance(name, str) and name and name not in seen, "invalid or repeated requirement")
        seen.add(name)
        op = check["op"]
        require(op in {"equal", "literal", "present"}
                and set(check) == {"op", "left", "right" if op == "equal" else "want"}, "invalid requirement operation")

        def resolve(reference):
            require(isinstance(reference, list) and len(reference) == 2, "invalid observation reference")
            source, pointer = reference
            require(source in documents[phase], "reference falls outside its phase's admitted sources")
            result = lookup(documents[phase][source], pointer)
            pointers[phase].add((source, pointer))
            return result

        left = resolve(check["left"])
        if op == "present":
            require(type(check["want"]) is bool, "presence needs a boolean expectation")
            verdict = (left is not MISSING) is check["want"]
        else:
            right = resolve(check["right"]) if op == "equal" else check["want"]
            require(all(value is not MISSING and not isinstance(value, (dict, list)) for value in (left, right)),
                    f"claim {name} has no complete scalar observation")
            verdict = canonical(left) == canonical(right)
        verdicts[phase][name] = verdict
    require(all(verdicts.values()), "each phase needs independently evaluated requirements")
    return verdicts, pointers


@dataclass(frozen=True)
class SourceCalibration:
    record: dict
    receipt: bytes
    rows: list
    keys: list
    layers: list

    def proof(self, queries):
        positions = set()
        for key in queries:
            at = bisect_left(self.keys, key)
            if at < len(self.keys):
                positions.add(at)
            if at > 0 and (at == len(self.keys) or self.keys[at] != key):
                positions.add(at - 1)
        entries = [[index, self.rows[index]] for index in sorted(positions)]
        siblings = []
        for layer in self.layers[:-1]:
            siblings.extend(layer[index ^ 1].hex() for index in sorted(positions) if index ^ 1 not in positions)
            positions = {index // 2 for index in positions}
        return {"entries": entries, "siblings": siblings}


def calibrate(name, pin, document):
    rows, pending = [], [("", document)]
    while pending:
        pointer, node = pending.pop()
        if isinstance(node, (dict, list)):
            kind = "object" if isinstance(node, dict) else "array"
            rows.append([name, pointer, kind, len(node)])
            children = node.items() if kind == "object" else enumerate(node)
            for key, child in children:
                encoded = str(key).replace("~", "~0").replace("/", "~1")
                pending.append((f"{pointer}/{encoded}", child))
        else:
            rows.append([name, pointer, "scalar", node])
    rows.sort(key=lambda row: row[1])
    require(0 < len(rows) <= 65_536, "source outside the calibrated row envelope")
    bottom = [sha256(b"\x00" + canonical(row)).digest() for row in rows]
    columns = 1 << (len(bottom) - 1).bit_length()
    layers = [bottom + [PAD] * (columns - len(bottom))]
    while len(layers[-1]) > 1:
        layer = layers[-1]
        layers.append([sha256(b"\x01" + layer[i] + layer[i + 1]).digest() for i in range(0, len(layer), 2)])
    header = {"format": "sovereign.calibrated-json-observation.v1", "sources": {name: pin},
              "count": len(rows), "root": layers[-1][0].hex()}
    receipt = canonical({"method": "whole-source-observation-calibration-v1", "header": header})
    return SourceCalibration({"source_sha256": pin, "calibration_sha256": digest(receipt)}, receipt, rows,
                             [tuple(row[:2]) for row in rows], layers)


def snapshot(phase, inputs, previous=None):
    return canonical({"schema": "sovereign.calibration-snapshot.v1", "catalog": CATALOG_PINS[phase],
                      "previous_snapshot": previous, "sources": {name: value.record for name, value in inputs.items()}})


def compare_view(reported, verdicts, pointers, raw, inputs, snapshot_bytes):
    require(canonical(reported["verdicts"]) == canonical(verdicts) and reported["views_identical"] is True,
            "scored verdicts differ from the pinned direct and independently selected outcomes")
    require(reported["source_count"] == len(raw), "scored source count differs")
    ordered = sorted(pointers)
    require(reported["request_sha256"] == digest(canonical(ordered)), "scored request commitment differs")
    by_source = defaultdict(list)
    for key in ordered:
        by_source[key[0]].append(key)
    original = canonical({name: len(raw[name]) for name in by_source}) + b"\n"
    original += b"".join(raw[name] for name in by_source)
    projected = {name: {"receipt": inputs[name].receipt.decode(), "proof": inputs[name].proof(keys)}
                 for name, keys in by_source.items()}
    packet = canonical({"snapshot": digest(snapshot_bytes), "sources": projected})
    wire = {"whole_sources": len(gzip.compress(original, compresslevel=9, mtime=0)),
            "proof_and_snapshot": len(gzip.compress(snapshot_bytes + b"\n" + packet, compresslevel=9, mtime=0))}
    require(reported["cold_reply_bytes"] == wire, "reported compressed reply byte counts differ from reconstruction")
    return {"wire": wire, "proof_minus_direct_reply_bytes": wire["proof_and_snapshot"] - wire["whole_sources"],
            "construction": reported["construction"], "receiver_verification": reported["receiver_verification"],
            "direct_receiver_verification": reported["direct_receiver_verification"]}


def work(raw, names, reuse, retired):
    return {"reused": sorted(reuse), "recalibrated": sorted(names), "retired": sorted(retired),
            "source_bytes_recalibrated": sum(len(raw[name]) for name in names)}


def run(args):
    _, controls = read(args.controls, args.controls_sha256)
    required = {"status": "PASS", "source_commit": REVISION, "test_sha256": TEST_SHA,
                "tests_run": 5, "failures": 0, "errors": 0}
    require(all(key in controls and canonical(controls[key]) == canonical(value) for key, value in required.items()),
            "explicit PASS for the exact frozen fidelity tests is required")
    _, requirements = read(args.requirements, args.requirements_sha256)
    _, expected = read(args.expected, args.expected_sha256)
    require(set(expected) == {"verdicts"}, "invalid independently committed expectation receipt")
    raw, documents, pins = materials(args.source_root.resolve(strict=True))
    verdicts, requests = evaluate(requirements["requirements"], documents)
    direct = {name: value for group in verdicts.values() for name, value in group.items()}
    require(canonical(direct) == canonical(expected["verdicts"]), "independent expected verdict differs from direct source")
    report_raw, report = read(args.report)
    require(report["schema"] == "sovereign.calibration-inheritance-study.v1" and report["freeze_sha256"] == FREEZE_SHA
            and report["requirements_sha256"] == args.requirements_sha256, "report does not bind the exact frozen trial")

    def build(phase, names):
        return {name: calibrate(name, pins[phase][name], documents[phase][name]) for name in names}

    shared = {name for name in pins["successor"] if pins["successor"][name] == pins["initial"].get(name)}
    changed, retired = set(pins["successor"]) - shared, set(pins["initial"]) - set(pins["successor"])
    require(shared and changed, "trial must exercise both reusable and changed sources")
    earlier = build("initial", pins["initial"])
    initial_snapshot = snapshot("initial", earlier)
    full = build("successor", pins["successor"])
    incremental = {name: earlier[name] for name in shared} | build("successor", changed)
    full_snapshot = snapshot("successor", full, digest(initial_snapshot))
    retained_snapshot = snapshot("successor", incremental, digest(initial_snapshot))
    portable = report["portable_snapshot"]
    require(full_snapshot == retained_snapshot == canonical(portable["snapshot"])
            and portable["sha256"] == digest(full_snapshot) and portable["matches_full_recalibration"] is True,
            "successor snapshot differs from a full or incremental independent reconstruction")
    costs = report["costs"]
    require(costs["full_work"] == work(raw["successor"], full, (), retired)
            and costs["incremental_work"] == work(raw["successor"], changed, shared, retired),
            "reported recalibration work differs from the committed source transitions")
    retained_bytes = sum(len(canonical({"receipt": source.receipt.decode(), "rows": source.rows}))
                         for source in earlier.values())
    warm_bytes = sum(map(len, raw["initial"].values()))
    changed_bytes = sum(len(raw["successor"][name]) for name in changed)
    require(costs["retained_index_bytes"] == retained_bytes and costs["ordinary_warm_raw_bytes"] == warm_bytes
            and costs["ordinary_warm_changed_source_bytes"] == changed_bytes, "incorrect retained or ordinary warm bytes")
    views = {phase: compare_view(report[phase], verdicts[phase], requests[phase], raw[phase], inputs, seal)
             for phase, inputs, seal in (("initial", earlier, initial_snapshot), ("successor", full, full_snapshot))}
    return {"adjudication": "PASS", "frozen_source": REVISION, "report_sha256": digest(report_raw),
            "requirements_sha256": args.requirements_sha256, "expected_sha256": args.expected_sha256,
            "controls_sha256": args.controls_sha256, "verdicts": verdicts, "snapshot_sha256": digest(full_snapshot),
            "full_and_incremental_snapshots_identical": True, "views": views, "measured_costs": costs,
            "warm_comparison": {"calibrated_changed_source_bytes": changed_bytes,
                                "ordinary_changed_source_bytes": changed_bytes,
                                "index_minus_raw_persisted_bytes": retained_bytes - warm_bytes,
                                "superiority": "ABSTAIN"},
            "scope": "Pinned historical observations. Cold replies exclude request and catalogue authentication. "
                     "Reported timing is from the measured trial, and personnel, electricity and external assurance remain unpriced.",
            "complete_cost_established": False, "production_authority": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("report", "source-root", "requirements", "expected", "controls"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("requirements", "expected", "controls"):
        parser.add_argument(f"--{name}-sha256", required=True)
    try:
        outcome = run(parser.parse_args())
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
        print(json.dumps({"adjudication": "FAIL", "reason": str(error), "production_authority": False}, sort_keys=True))
        return 2
    print(json.dumps(outcome, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
