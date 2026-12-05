#!/usr/bin/env python3
"""Derive exact R18 input and conventional transfer byte counts from pinned material."""

import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import runpy


PINS = {
    "calibration/adjudicate.py": "3c2de57813b67afd35e17352a86a714e6053a71eee8e6653931c95f5d0dfa59c",
    "calibration/adjudication.json": "7cfca95afbef354c91c2cc445b7cb5830df37af3b8150050a0b1899ad31f19d6",
    "calibration/results.json": "263ddb5867ef1e4f853c74b61037e5a6d167ab7818de888a5e8f635318aa2e81",
    "selector/requirements.json": "3f3d876fffbb3aa8a659683a9ffc728653a7ac8910912eb7c4c6e1e460776eca",
}
PHASES = ("initial", "successor")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode()


def compressed_sources(raw, ids):
    ordered = sorted(ids)
    if not ordered:
        return 0
    metadata = canonical({item: len(raw[item]) for item in ordered}) + b"\n"
    return len(gzip.compress(metadata + b"".join(raw[item] for item in ordered), compresslevel=9, mtime=0))


def derive(evidence_root, source_root):
    exact = {name: (evidence_root / name).read_bytes() for name in PINS}
    if any(sha256(raw).hexdigest() != PINS[name] for name, raw in exact.items()):
        raise ValueError("R18 evidence pins differ")
    adjudicated = json.loads(exact["calibration/adjudication.json"])
    results = json.loads(exact["calibration/results.json"])
    if adjudicated["adjudication"] != "PASS" or adjudicated["report_sha256"] != PINS["calibration/results.json"]:
        raise ValueError("R18 report does not match the independent adjudication")
    # Run the independently audited, already-pinned R18 code without importing the
    # producing study, relying on its source validation and snapshot reconstruction.
    methods = runpy.run_path(str(evidence_root / "calibration/adjudicate.py"))
    raw, documents, pins = methods["materials"](source_root.resolve(strict=True))
    verdicts, requests = methods["evaluate"](json.loads(exact["selector/requirements.json"])["requirements"], documents)
    if verdicts != adjudicated["verdicts"]:
        raise ValueError("direct verdicts differ from R18 adjudication")
    changed = {name for name in pins["successor"] if pins["initial"].get(name) != pins["successor"][name]}
    source_ids = {phase: {name for name, _ in requests[phase]} for phase in PHASES}
    needed = {name for name in source_ids["successor"]
              if name not in source_ids["initial"] or name in changed}
    instruments = {}
    previous = None
    for phase in PHASES:
        sources = {name: methods["calibrate"](name, pin, documents[phase][name]) for name, pin in pins[phase].items()}
        snapshot = methods["snapshot"](phase, sources, previous)
        previous = sha256(snapshot).hexdigest()
        catalogue = canonical({"schema": "sovereign.calibration-catalog.v1", "scope": "read-only engineering observations",
                               "revision": phase, "previous_catalog": methods["CATALOG_PINS"]["initial"]
                               if phase == "successor" else None, "sources": pins[phase]})
        instruments[phase] = {
            "catalogue_payload_bytes": len(catalogue),
            "snapshot_bytes": len(snapshot),
            "authority_index_bytes": sum(len(canonical({"receipt": item.receipt.decode(), "rows": item.rows}))
                                         for item in sources.values()),
            "authority_raw_bytes": sum(map(len, raw[phase].values())),
            "requested_source_ids": sorted(source_ids[phase]),
            "requested_raw_bytes": sum(len(raw[phase][name]) for name in source_ids[phase]),
            "requested_compressed_bytes": compressed_sources(raw[phase], source_ids[phase]),
            "cold_reply": adjudicated["views"][phase]["wire"],
            "measured_query": {name: adjudicated["views"][phase][name] for name in
                               ("construction", "receiver_verification", "direct_receiver_verification")},
        }
        if instruments[phase]["requested_compressed_bytes"] != instruments[phase]["cold_reply"]["whole_sources"]:
            raise ValueError("ordinary cold frame differs from the R18 measurement")
    costs = adjudicated["measured_calibration"]
    if previous != adjudicated["snapshot_sha256"] or instruments["initial"]["authority_index_bytes"] != costs["retained_index_bytes"]:
        raise ValueError("reconstructed snapshot or retained bytes differ from R18")
    return {"schema": "sovereign.r19.lifecycle-measurements.v1", "pins": PINS,
            "r18_freeze_sha256": results["freeze_sha256"], "r18_snapshot_sha256": previous,
            "phases": instruments, "measured_calibration": costs,
            "ordinary_warm_transition": {"changed_source_ids": sorted(changed), "needed_source_ids": sorted(needed),
                                         "all_changed_raw_bytes": sum(len(raw["successor"][name]) for name in changed),
                                         "needed_raw_bytes": sum(len(raw["successor"][name]) for name in needed),
                                         "needed_compressed_bytes": compressed_sources(raw["successor"], needed)},
            "limits": {"cpu": "Only R18 timings quoted as measurements.",
                       "bytes": "Reply, storage and unsigned catalogue byte counts derived from exact source files. "
                                "Local read bytes are not observed network traffic."}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--r18", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(derive(args.r18, args.source_root), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
