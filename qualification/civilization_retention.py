"""Recover a qualified operating instrument through the pinned public FRONTIER graph and Flywheel."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import time

from cryptogenesis import frontier_adapter
from cryptogenesis.research_storage import HEX, read_bounded
from sovereign_compute import omega_assets

RECORD_BYTES = 8 * 1024 * 1024


def read_record(path):
    data = read_bounded(path, RECORD_BYTES)
    return json.loads(data), hashlib.sha256(data).hexdigest()


def with_native_rights(campaign, head, account, limit):
    from qualification.civilization_native import replay

    expected, anchor = read_record(head)
    chain = replay(campaign, expected, max_blocks=limit).ledger
    charter, _ = read_record(campaign / "charter.json")
    asset, asset_hash = read_record(campaign / "asset.json")
    terms = charter["mission"]["terms"]["commerce"]
    view = omega_assets.inspect(chain, terms["asset_contract"], asset, account=account)
    if view["qualification"] != "exact-settled-job" or view["principal"]["can_operate"] is not True:
        raise ValueError("the certified asset or the requested operating right is unavailable")
    receipt, receipt_hash = read_record(campaign / "evaluations/FC-I.json")
    bound = asset["extensions"]["civilization.origin"]
    if (receipt.get("stage"), receipt.get("decision"), receipt.get("eligible")) != ("FC-I", "GO", True):
        raise ValueError("origin lacks the exact eligible technical verdict")
    if (bound["instrument_sha256"], bound["evaluation_sha256"]) != (receipt["instrument_sha256"], receipt_hash):
        raise ValueError("the supplied technical evidence differs from the registered asset")
    return {"asset": asset_hash, "native_head": anchor, "instrument": receipt["instrument_sha256"],
            "review": receipt_hash, "scope": receipt["contract_sha256"], "height": expected["height"],
            "chain_id": expected["chain_id"], "capabilities": asset["capabilities"], "owner": terms["owner"]}


def use(harness, root, work, manifest, cost, campaign, head, account, expected_record,
        manifest_pin, cost_pin, limit=256):
    start = time.perf_counter_ns()
    authority = with_native_rights(campaign, head, account, limit)
    source, manifest_hash = read_record(manifest)
    labor, cost_hash = read_record(cost)
    if (manifest_hash, cost_hash) != (manifest_pin, cost_pin) or labor.get("manifest_sha256") != manifest_hash:
        raise ValueError("the constructor manifest or cost ledger differs from the frozen evidence")
    path = Path(source["source_path"])
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("instrument path must be relative to the supplied public source")
    digest = authority["instrument"]
    if not HEX.fullmatch(digest) or source["evaluation_contract_sha256"] != authority["scope"]:
        raise ValueError("source manifest addresses a different evaluation contract")
    if labor.get("source_sha256") != digest:
        raise ValueError("cost record addresses a different instrument")
    spec = {"path": path.as_posix(), "sha256": digest}
    # The upstream source checker also rejects symlinks, inexact files and wrong target conditions.
    actual = hashlib.sha256(read_bounded(root / path, RECORD_BYTES)).hexdigest()
    if not source.get("runtime_files") or not any(row.get("sha256") == digest for row in source["runtime_files"]):
        raise ValueError("the manifest lacks the native-qualified executable")
    if actual != digest:
        raise ValueError("instrument bytes differ from the issuance verdict")
    frontier = frontier_adapter.connect(harness)
    conditions = {"asset": authority["asset"], "contract": authority["scope"], "stage": "origin"}
    target = {"schema_version": 1, "conditions": conditions}
    store = work / "flywheel"
    if expected_record is None:
        if account != authority["owner"]:
            raise ValueError("origin retention requires the certified owner")
        record = {"instrument": spec, "applicability": {**target, "assumptions": [source["operating_limits"]],
                  "uncertainty": source["invalidation"], "failures": []},
                  "generative_operator": {"language": "Python", "program": {"entrypoint": source["entrypoint"],
                                          "in_process_entrypoint": source.get("in_process_entrypoint")}},
                  "provenance": {"asset": authority["asset"], "owner_head": authority["native_head"],
                                 "manifest": manifest_hash, "chain": authority["chain_id"]},
                  "verification": {"status": "verified-in-scope", "receipt_sha256": authority["review"]},
                  "costs": {"construction_record_sha256": cost_hash}, "exposure": ["public source", "common administration"],
                  "supersedes": []}
        ident = frontier.retention.store(store, record)
    else:
        if not HEX.fullmatch(expected_record):
            raise ValueError("a separately retained capability digest is required")
        ident = expected_record
    view = frontier.retention.retrieve(store, target, root)
    found = [r for r in view["records"] if r["id"] == ident]
    if len(found) != 1 or found[0]["record"]["instrument"] != spec:
        raise ValueError("no usable retained instrument with the supplied identity")
    record = found[0]["record"]
    if (record["verification"]["receipt_sha256"] != authority["review"]
            or record["costs"]["construction_record_sha256"] != cost_hash
            or record["provenance"]["manifest"] != manifest_hash):
        raise ValueError("the retained technical, cost or manifest evidence differs")
    checks = {"qualified-asset": True, "current-operating-right": True, "recovered-source": True}
    graph = frontier.graph({"objective": "Recover a usable parent instrument at a certified operating checkpoint",
                           "workshop": {"uncertainty": source["invalidation"], "case_ids": list(checks),
                           "routes": ["retrieve a qualified parent", "build from public materials", "ordinary specialist reuse"],
                           "sources": [{"title": f"{label} {authority[label]}"} for label in ("native_head", "review", "asset")]},
                           "artifacts": {"parent": {"sha256": digest}},
                           "verification": {"checks": [{"passed": b} for b in checks.values()]},
                           "spec": {"inherited_capability": ident}},
                           {"status": "technical evidence and native right verified"}, [])
    return {"schema": "civilization.retention-receipt.v1", "scope": "recovered parent source and certified operating entitlement",
            "record": ident, "account": account, "authority": authority, "manifest_sha256": manifest_hash,
            "construction_sha256": cost_hash, "upstream": frontier.provenance(), "graph": graph,
            "source_bytes": (root / path).stat().st_size, "elapsed_ns": time.perf_counter_ns() - start}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("retain", "acquire"))
    for name in ("harness", "source", "work", "manifest", "cost", "campaign", "head", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--account", required=True)
    parser.add_argument("--record")
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--cost-sha256", required=True)
    parser.add_argument("--max-blocks", type=int, default=256)
    args = parser.parse_args()
    if (args.mode == "acquire") != (args.record is not None):
        parser.error("acquisition requires the origin record digest; retention creates it")
    try:
        result = use(args.harness, args.source, args.work, args.manifest, args.cost,
                     args.campaign, args.head, args.account, args.record,
                     args.manifest_sha256, args.cost_sha256, args.max_blocks)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except (OSError, KeyError, ValueError, TypeError) as exc:
        parser.exit(1, f"capability retrieval refused: {exc}\n")
    print(result["record"])


if __name__ == "__main__":
    main()
