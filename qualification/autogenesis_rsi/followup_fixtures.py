"""Withhold a second pair of evidence domains before successor nomination."""

import json
from pathlib import Path

from .fixtures import ROOT, PROFILES, digest, make_cases, schedule, serialize

SOURCES = {
    "checkpoint": "evidence/emergence-native-checkpoint.json",
    "unattended": "evidence/evolution-unattended-replay.json",
}
FREEZE = Path(__file__).with_name("followup-freeze.json")


def source_fragments():
    raw = {name: (ROOT / path).read_bytes() for name, path in SOURCES.items()}
    checkpoint, unattended = (json.loads(raw[name]) for name in SOURCES)
    assert checkpoint["production_qualification"] is False
    assert unattended["distinct_certified_blocks"] == 160
    rows = checkpoint["campaigns"]
    replay = unattended["campaigns"]
    return {SOURCES[name]: digest(data) for name, data in raw.items()}, {
        "checkpoint": {
            "headline": [item["report"]["passed"] for item in rows],
            "binding": [checkpoint["public_evidence_archive"]["sha256"],
                        *[item["source_files_sha256"] for item in rows]],
            "replay": [item["separate_cli_live_recovery"] for item in rows],
            "scope": [checkpoint["scope"], checkpoint["production_qualification"]],
            "controls": [item["separate_cli_historical_audit"] for item in rows],
        },
        "unattended": {
            "headline": unattended["distinct_certified_blocks"],
            "binding": [unattended["source_commit"], unattended["source_tree"]],
            "replay": [item["pins"] for item in replay.values()],
            "scope": [[replay[name]["validator_count"] if "validator_count" in replay[name]
                       else replay[name]["validators"], replay[name]["quorum"]]
                      for name in ("continuous-four", "continuous-seven")],
            "controls": unattended["negative_controls"],
        },
    }


def checkpoint_rule(facts):
    return bool(facts["binding"] and facts["scope"] and (facts["controls"] or facts["replay"]))


def unattended_rule(facts):
    return bool(facts["binding"] and facts["replay"] and (facts["scope"] or facts["controls"]))


def prepare(check=True):
    pins, raw = source_fragments()
    rules = {"checkpoint": checkpoint_rule, "unattended": unattended_rule}
    dossiers = []
    for family, fragments in raw.items():
        for cohort in (0, 1):
            # Change the split from the first study. Half the hidden
            # combinations can look identical with respect to status headlines.
            train, withheld = make_cases(family, fragments, cohort, rule=rules[family],
                                         split=lambda flags, group: sum(flags[1:]) % 2 == group)
            for profile in PROFILES:
                public = {"family": family, "profile": profile, "cohort": cohort,
                          "development": train, **schedule(profile)}
                dossiers.append((public, withheld))
    result = {"fixtures_sha256": digest(serialize(dossiers)), "sources": pins,
              "contract_sha256": digest(Path(__file__).with_name("followup-contract.json").read_bytes()),
              "cells": len(dossiers), "heldout_per_cell": len(dossiers[0][1]),
              "scope": "Prospective transfer to alternative-evidence propositions using public sources."}
    if check and serialize(result) != serialize(json.loads(FREEZE.read_bytes())):
        raise ValueError("successor transfer differs from its committed fixtures")
    return dossiers, result


if __name__ == "__main__":
    print(json.dumps(prepare(check=False)[1], sort_keys=True, indent=2))
