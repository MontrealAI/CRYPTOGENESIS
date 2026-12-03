"""Offline, operator-supplied cryptographic inventory and record continuity assessment."""

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from collections import Counter, defaultdict, deque
from datetime import date
from pathlib import Path

__version__ = "0.1.0"
PREFIX = "cryptogenesis.pilot."
CHECKS = {"compatibility", "performance", "custody", "recovery", "governance"}
PURPOSES = {"signature", "key-establishment", "symmetric", "hash", "other"}
ACTIONS = {"plan-migration", "evaluate", "monitor"}
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:+-]{0,95}\Z")
HEX = re.compile(r"[a-f0-9]{64}\Z")
AMOUNT = re.compile(r"0|-?[1-9][0-9]{0,37}\Z")
MAX_DOCUMENT = 16_000_000
MAX_EVIDENCE = 2_000_000
MAX_ROWS = 20_000


def check(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(
        value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _unique_fields(pairs):
    result = {}
    for name, value in pairs:
        check(name not in result, "duplicate JSON property")
        result[name] = value
    return result


def parse(data):
    return json.loads(
        data,
        object_pairs_hook=_unique_fields,
        parse_constant=lambda _: invalid_number(),
    )


def invalid_number():
    raise ValueError("non-finite JSON number")


def read_document(path):
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_DOCUMENT + 1)
    check(len(data) <= MAX_DOCUMENT, "JSON exceeds the per-document byte limit")
    return parse(data)


def fields(value, names, label):
    check(
        type(value) is dict and set(value) == set(names.split()),
        "unexpected fields in " + label,
    )


def token(value, label):
    check(
        isinstance(value, str) and TOKEN.fullmatch(value),
        "invalid identifier in " + label,
    )


def iso(value):
    check(type(value) is str, "expected ISO calendar date")
    parsed = date.fromisoformat(value)
    check(parsed.isoformat() == value, "use YYYY-MM-DD")
    return parsed


def document(value, kind, keys):
    fields(value, "schema scope " + keys, kind)
    check(value["schema"] == PREFIX + kind + ".v1", "wrong schema for " + kind)
    token(value["scope"], "scope")


def bounded_rows(rows):
    check(type(rows) is list and len(rows) <= MAX_ROWS, "invalid row collection")
    return rows


def checked_values(values, allowed, label):
    check(
        type(values) is list and all(type(x) is str and x in allowed for x in values),
        "invalid " + label,
    )
    check(len(values) == len(set(values)), "duplicate " + label)


def subject_digest(scope, asset):
    """Bind evidence to the asset's declared operational context, excluding the evidence references themselves."""
    attributes = {k: v for k, v in asset.items() if k != "evidence"}
    attributes["depends_on"] = sorted(attributes["depends_on"])
    return digest(canonical({"scope": scope, "asset": attributes}))


def _asset_map(inventory):
    document(inventory, "inventory", "assets")
    assets = {}
    for asset in bounded_rows(inventory["assets"]):
        fields(
            asset,
            "id purpose algorithm provider custodian criticality retention_until successor depends_on evidence",
            "asset",
        )
        for key in ("id", "algorithm"):
            token(asset[key], key)
        for key in ("provider", "custodian", "successor"):
            if asset[key] is not None:
                token(asset[key], key)
        check(
            asset["purpose"] in PURPOSES
            and asset["criticality"] in ("high", "medium", "low"),
            "unknown purpose or criticality",
        )
        if asset["retention_until"] is not None:
            iso(asset["retention_until"])
        deps = asset["depends_on"]
        check(type(deps) is list and len(deps) <= 128, "invalid dependencies")
        for dep in deps:
            token(dep, "dependency")
        check(
            len(deps) == len(set(deps)) and asset["id"] not in deps,
            "duplicate or self dependency",
        )
        evidence = asset["evidence"]
        check(
            type(evidence) is dict and set(evidence) <= CHECKS, "invalid evidence kinds"
        )
        check(
            all(type(v) is str and HEX.fullmatch(v) for v in evidence.values()),
            "invalid evidence SHA-256",
        )
        check(asset["id"] not in assets, "duplicate asset ID")
        assets[asset["id"]] = asset
    check(
        all(dep in assets for asset in assets.values() for dep in asset["depends_on"]),
        "unresolved dependency",
    )
    return assets


def _policy_map(policy, scope):
    document(policy, "policy", "algorithms required_checks max_age_days")
    check(policy["scope"] == scope, "policy belongs to another scope")
    checked_values(policy["required_checks"], CHECKS, "required checks")
    check(
        type(policy["max_age_days"]) is int and 0 <= policy["max_age_days"] <= 36525,
        "invalid evidence age limit",
    )
    rules = {}
    for rule in bounded_rows(policy["algorithms"]):
        fields(rule, "purpose algorithm action", "algorithm rule")
        token(rule["algorithm"], "algorithm")
        check(
            rule["purpose"] in PURPOSES and rule["action"] in ACTIONS,
            "unknown policy rule",
        )
        key = rule["purpose"], rule["algorithm"]
        check(key not in rules, "duplicate algorithm rule")
        rules[key] = rule["action"]
    return rules


def _read_evidence(directory, pin):
    # Input pins are lowercase 64-character digests. Paths never come from an evidence body.
    path = Path(directory) / pin
    if path.is_symlink():
        return None, "non-regular"
    try:
        fd = os.open(
            path,
            os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0),
        )
    except FileNotFoundError:
        return None, "missing-bytes"
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None, "non-regular"
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(MAX_EVIDENCE + 1)
    finally:
        os.close(fd)
    if len(data) > MAX_EVIDENCE:
        return None, "over-limit"
    return (data, "matched") if digest(data) == pin else (None, "digest-mismatch")


def _evidence_status(directory, pin, kind, subject, scope, day, max_age):
    data, status = _read_evidence(directory, pin)
    if status != "matched":
        return status
    try:
        evidence = parse(data)
        document(
            evidence,
            "evidence",
            "subject_sha256 kind observed_on method outcome artifact_sha256",
        )
        token(evidence["method"], "method")
        if (
            evidence["scope"] != scope
            or evidence["kind"] != kind
            or evidence["subject_sha256"] != subject
        ):
            return "wrong-context"
        age = (day - iso(evidence["observed_on"])).days
        if not 0 <= age <= max_age:
            return "outside-date-window"
        check(
            evidence["outcome"] in ("pass", "fail")
            and type(evidence["artifact_sha256"]) is str
            and HEX.fullmatch(evidence["artifact_sha256"]),
            "invalid evidence outcome or artifact",
        )
        _, artifact_status = _read_evidence(directory, evidence["artifact_sha256"])
        if artifact_status != "matched":
            return "artifact-" + artifact_status
        return "reported-" + evidence["outcome"]
    except (ValueError, TypeError, UnicodeError, RecursionError):
        return "malformed"


def assess(inventory, policy, evidence_dir, as_of):
    """Assess the supplied inventory and policy with local content-addressed evidence. Does not modify inputs."""
    assets = _asset_map(inventory)
    scope = inventory["scope"]
    rules = _policy_map(policy, scope)
    day = iso(as_of)
    check(Path(evidence_dir).is_dir(), "evidence directory unavailable")
    classified = {}
    findings = []
    dependants = defaultdict(set)
    by_provider = defaultdict(list)
    by_custodian = defaultdict(list)
    for ident in sorted(assets):
        asset = assets[ident]
        action = rules.get((asset["purpose"], asset["algorithm"]), "unmapped")
        classified[ident] = action
        checks = {}
        subject = subject_digest(scope, asset)
        for kind in sorted(set(policy["required_checks"]) | set(asset["evidence"])):
            pin = asset["evidence"].get(kind)
            status = (
                "unrecorded"
                if pin is None
                else _evidence_status(
                    evidence_dir, pin, kind, subject, scope, day, policy["max_age_days"]
                )
            )
            checks[kind] = status
        for dep in asset["depends_on"]:
            dependants[dep].add(ident)
        if asset["provider"] is not None:
            by_provider[asset["provider"]].append(ident)
        if asset["custodian"] is not None:
            by_custodian[asset["custodian"]].append(ident)
        gaps = [
            kind
            for kind in sorted(policy["required_checks"])
            if checks[kind] != "reported-pass"
        ]
        missing = [key for key in ("provider", "custodian") if asset[key] is None]
        if action == "plan-migration" and asset["successor"] is None:
            missing.append("successor")
        findings.append(
            {
                "asset": ident,
                "criticality": asset["criticality"],
                "action": action,
                "successor": asset["successor"],
                "retention_until": asset["retention_until"],
                "unknown_fields": missing,
                "checks": checks,
                "required_evidence_gaps": gaps,
                "subject_sha256": subject,
            }
        )
    seeds = {a for a in classified if classified[a] == "plan-migration"}
    seen = set(seeds)
    queue = deque(seeds)
    while queue:
        for parent in dependants[queue.popleft()]:
            if parent not in seen:
                seen.add(parent)
                queue.append(parent)
    return {
        "schema": PREFIX + "assessment.v1",
        "tool_version": __version__,
        "scope": scope,
        "as_of": day.isoformat(),
        "inventory_sha256": digest(canonical(inventory)),
        "policy_sha256": digest(canonical(policy)),
        "rows": findings,
        "action_counts": dict(sorted(Counter(classified.values()).items())),
        "migration_assets": sorted(seeds),
        "transitive_dependants": sorted(seen - seeds),
        "shared_providers": {
            k: v for k, v in sorted(by_provider.items()) if len(v) > 1
        },
        "shared_custodians": {
            k: v for k, v in sorted(by_custodian.items()) if len(v) > 1
        },
        "authority": "evidence-triage-only",
    }


def _financial_rows(snapshot):
    document(snapshot, "records", "records")
    rows = {}
    for row in bounded_rows(snapshot["records"]):
        fields(
            row,
            "id owner rights unit amount_minor obligation_state",
            "financial record",
        )
        for field in ("id", "owner", "rights", "unit", "obligation_state"):
            token(row[field], field)
        check(
            type(row["amount_minor"]) is str and AMOUNT.fullmatch(row["amount_minor"]),
            "invalid exact minor-unit amount",
        )
        check(row["id"] not in rows, "duplicate financial record ID")
        rows[row["id"]] = row
    return rows


def _record_digest(scope, rows):
    return digest(
        canonical(
            {
                "schema": PREFIX + "records.v1",
                "scope": scope,
                "records": [rows[i] for i in sorted(rows)],
            }
        )
    )


def _totals(rows):
    totals = defaultdict(int)
    for row in rows.values():
        totals[row["unit"]] += int(row["amount_minor"])
    return {key: str(total) for key, total in sorted(totals.items())}


def compare_records(before, after, expected_before_sha256=None):
    """Compare two quiescent snapshots over the same authorized scope. Record order may differ."""
    left = _financial_rows(before)
    right = _financial_rows(after)
    scope = before["scope"]
    check(scope == after["scope"], "record scopes differ")
    root = _record_digest(scope, left)
    if expected_before_sha256 is not None:
        check(
            type(expected_before_sha256) is str
            and HEX.fullmatch(expected_before_sha256)
            and root == expected_before_sha256,
            "pre-transition snapshot differs from the supplied pin",
        )
    added = sorted(right.keys() - left.keys())
    missing = sorted(left.keys() - right.keys())
    changed = []
    for identity in sorted(left.keys() & right.keys()):
        different = sorted(
            k for k in left[identity] if left[identity][k] != right[identity][k]
        )
        if different:
            changed.append({"id": identity, "fields": different})
    return {
        "schema": PREFIX + "continuity.v1",
        "tool_version": __version__,
        "scope": scope,
        "before_sha256": root,
        "after_sha256": _record_digest(scope, right),
        "baseline_pin": "matched"
        if expected_before_sha256 is not None
        else "not-supplied",
        "before_count": len(left),
        "after_count": len(right),
        "added": added,
        "missing": missing,
        "changed": changed,
        "before_totals": _totals(left),
        "after_totals": _totals(right),
        "status": "different" if (added or missing or changed) else "equal",
        "authority": "snapshot-comparison-only",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    subs = parser.add_subparsers(dest="command", required=True)
    inv = subs.add_parser("assess")
    inv.add_argument("inventory")
    inv.add_argument("--policy", required=True)
    inv.add_argument("--evidence-dir", required=True)
    inv.add_argument("--as-of", required=True)
    cont = subs.add_parser("continuity")
    cont.add_argument("before")
    cont.add_argument("after")
    cont.add_argument("--expected-before-sha256")
    args = parser.parse_args(argv)
    try:
        if args.command == "assess":
            result = assess(
                read_document(args.inventory),
                read_document(args.policy),
                args.evidence_dir,
                args.as_of,
            )
        else:
            result = compare_records(
                read_document(args.before),
                read_document(args.after),
                args.expected_before_sha256,
            )
    except (ValueError, OSError, TypeError, UnicodeError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True, indent=2))
    return 2 if result.get("status") == "different" else 0


if __name__ == "__main__":
    raise SystemExit(main())
