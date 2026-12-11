"""Replay immutable public archives from the prior GENESIS and REGENESIS releases."""

from __future__ import annotations

import argparse
from gzip import GzipFile
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import os
import stat
from tempfile import TemporaryDirectory
import zlib

from .archive import verify_archive
from .codec import digest, loads
from .wallet import write_json

SCHEMA = "cryptogenesis.historical-compat-fixtures.v1"
SOURCES = {
    "genesis": {"commit": "914ed08e01526f2f318e4f7eed0fe412a7250034", "workflow_run": 46512991844,
                "artifact_id": 15423927756,
                "artifact_sha256": "ee8df598d907390ec1a8c078ad152949d9bcfd3aa8122078f9a0357cc88a0003"},
    "regenesis": {"commit": "795be81ea89e6ea37a8a0eba515bff799ac220a0", "workflow_run": 46516310656,
                  "artifact_id": 15426247312,
                  "artifact_sha256": "2038ad986ad21dfe4d1b87478b7ce79a22c3e607bf0eb2eea07ce93d340bd6b6"},
}
SCENARIOS = {
    "genesis": ("elliptic-curve", "hash-based", "lattice"),
    "regenesis": ("elliptic-curve--hash-based", "elliptic-curve--lattice"),
}
MAX_GZIP = 3 * 1024 * 1024
MAX_ARCHIVE = 4 * 1024 * 1024
MAX_REPORT = 128 * 1024
RESERVE = "rsa-pss-3072-sha384"
DEFAULT_FIXTURES = Path("tests/fixtures/historical")


def _read(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
            raise ValueError("historical fixture must be a bounded regular file")
        raw = stream.read(limit + 1)
    if len(raw) != info.st_size or len(raw) > limit:
        raise ValueError("historical fixture changed while reading")
    return raw


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _inflate(root, item):
    packed = _read(root / item["archive"], MAX_GZIP)
    _require(len(packed) == item["gzip_bytes"] and sha256(packed).hexdigest() == item["gzip_sha256"],
             "stored gzip differs from the pinned historical fixture")
    expected_size = item["archive_bytes"]
    _require(type(expected_size) is int and 0 < expected_size <= MAX_ARCHIVE,
             "historical manifest exceeds the allowed archive size")
    try:
        with GzipFile(fileobj=BytesIO(packed)) as stream:
            public = stream.read(expected_size + 1)
    except (OSError, EOFError, zlib.error) as exc:
        raise ValueError("historical archive compression is invalid") from exc
    _require(len(public) == expected_size and sha256(public).hexdigest() == item["archive_sha256"],
             "expanded archive differs from the original CI member bytes")
    _require(b"PRIVATE KEY" not in public and b"private_pem" not in public,
             "historical archive contains material outside the allowed public export")
    return public


def _report(root, item):
    raw = _read(root / item["report"], MAX_REPORT)
    _require(sha256(raw).hexdigest() == item["report_sha256"], "origin report checksum differs")
    report = loads(raw)
    _require(report["status"] == "passed", "origin report does not record a successful release")
    if item["release"] == "genesis":
        network = report["network"]
        expected = (network["chain_id"], network["final_tip"], network["final_height"],
                    network["retired_families"], network["balances"])
        observed = (item["chain_id"], item["tip"], item["height"], item["retirements"], item["balances"])
    else:
        expected = (report["chain_id"], report["tip"], report["height"], report["sequence"],
                    report["reserve"], report["archive_bytes"])
        observed = (item["chain_id"], item["tip"], item["height"], item["retirements"],
                    RESERVE, item["archive_bytes"])
    _require(expected == observed, "historical replay expectations differ from the original CI report")


def verify_fixture(root, item):
    _report(root, item)
    public = _inflate(root, item)
    events, reserve_blocks, reserve_approvals, certificate_algorithms = [], [], [], []

    def record(ledger, block):
        if block is None:
            return
        for tx in block["body"]["transactions"]:
            body = tx["body"]
            payload = body["payload"]
            event = {"height": ledger.height, "kind": body["kind"], "actor": body["actor"]}
            event.update({field: payload[field] for field in ("family", "validator", "algorithm", "to", "amount")
                          if field in payload})
            events.append(event)
            if (body["kind"] == "retire_family" and tx["approvals"]
                    and all(RESERVE in signatures for signatures in tx["approvals"].values())):
                reserve_approvals.append(ledger.height)
        algorithms = sorted({name for signatures in block["certificate"].values() for name in signatures})
        if all(RESERVE in signatures for signatures in block["certificate"].values()):
            reserve_blocks.append(ledger.height)
        certificate_algorithms.append(algorithms)

    with TemporaryDirectory(prefix="cryptogenesis-historical-") as work:
        path = Path(work) / "public.jsonl"
        path.write_bytes(public)
        ledger = verify_archive(path, expected_chain_id=item["chain_id"],
                                expected_tip=item["tip"], observe_state=record)
    state = ledger.state
    balances = {name: account["balance"] for name, account in state["accounts"].items()}
    _require(sorted(ledger.genesis) == item["genesis_fields"] and ledger.height == item["height"],
             "legacy genesis fields or historical height change under current replay")
    _require(digest("state", state) == item["final_state_root"] and balances == item["balances"],
             "historical final state or valueless allocation changes under current replay")
    _require(state["retired_families"] == sorted(item["retirements"]) and events == item["events"],
             "historical governance, account continuity, or migration order differs")
    _require(certificate_algorithms[-1] == item["final_certificate_algorithms"],
             "historical finality portfolio differs")
    if item["release"] == "regenesis":
        _require(reserve_blocks == [10, 11, 12] and reserve_approvals == [11],
                 "the admitted reserve did not authorize the historical second retirement and terminal consensus")
        _require(all(policy["version"] == 2 and RESERVE in policy["keys"]
                     for policy in state["validators"].values()),
                 "historical validator migrations were not retained")
        _require(all(account["policy"]["version"] == 2 and RESERVE in account["policy"]["keys"]
                     for account in state["accounts"].values()),
                 "historical account migrations were not retained")
    else:
        _require(not reserve_blocks and RESERVE not in ledger.active_algorithms,
                 "a later reserve unexpectedly entered a GENESIS history")
    return {"fixture": item["name"], "source": item["release"], "archive_sha256": item["archive_sha256"],
            "chain_id": ledger.chain_id, "terminal_tip": ledger.tip, "height": ledger.height,
            "balances": balances, "retirements": item["retirements"],
            "reserve_certificate_heights": reserve_blocks, "reserve_retirement_approval_heights": reserve_approvals}


def verify_pack(root=DEFAULT_FIXTURES, names=None, *, manifest_sha256=None):
    root = Path(root)
    raw = _read(root / "manifest.json", MAX_REPORT)
    if manifest_sha256 is not None:
        _require(sha256(raw).hexdigest() == manifest_sha256,
                 "historical fixture manifest differs from its independently retained SHA-256")
    manifest = loads(raw)
    _require(manifest["schema"] == SCHEMA and manifest["sources"] == SOURCES,
             "unknown historical fixture manifest")
    expected = {f"{release}-{scenario}": release for release, scenarios in SCENARIOS.items() for scenario in scenarios}
    entries = manifest["archives"]
    _require(len(entries) == len(expected) and {item["name"] for item in entries} == set(expected),
             "historical fixture pack is incomplete or reports unknown archive names")
    for item in entries:
        name = item["name"]
        release = expected[name]
        prefix = "runs/ci" if release == "genesis" else "runs/ci-regeneration"
        location = f"{prefix}/{name.removeprefix(release + '-')}/public"
        _require(release == item["release"] and item["archive"] == name + ".jsonl.gz"
                 and item["report"] == name + ".origin.json"
                 and item["archive_member"] == f"{location}/ledger.jsonl"
                 and item["report_member"] == f"{location}/report.json",
                 "historical manifest contains foreign or ambiguous archive paths")
    selected = set(expected) if names is None else set(names)
    _require(bool(selected) and selected <= set(expected), "unknown historical archive selection")
    results = [verify_fixture(root, item) for item in entries if item["name"] in selected]
    return {"status": "passed", "archive_count": len(results), "certified_blocks": sum(r["height"] for r in results),
            "origin": {r["source"]: manifest["sources"][r["source"]] for r in results}, "fixtures": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    parser.add_argument("--fixture", action="append", help="select a named archive, defaulting to all five")
    parser.add_argument("--output", type=Path, help="new JSON evidence file")
    args = parser.parse_args(argv)
    try:
        result = verify_pack(args.fixtures, args.fixture)
        if args.output is None:
            print(json.dumps(result, indent=2, sort_keys=True))
        else:
            write_json(args.output, result)
    except (KeyError, TypeError, OSError, ValueError) as exc:
        parser.exit(2, f"Historical replay refused: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
