"""Controller-owned projections and withheld cases from five pinned evidence families."""

from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    "native-replay": "evidence/autogenesis-omega/native-replay.json",
    "native-qualification": "evidence/autogenesis-omega/native-qualification.json",
    "proof": "evidence/nanoda-requalification.json",
    "provider": "evidence/libsodium-requalification.json",
    "study": "evidence/autogenesis-omega/study.json",
    "flywheel": "evidence/autogenesis-omega/flywheel.json",
}
FIELDS = ("headline", "binding", "replay", "scope", "controls")
REQUIRED = {
    "native": ("binding", "replay", "scope"),
    "proof": ("binding", "replay", "controls"),
    "provider": ("binding", "replay", "scope"),
    "observer": ("binding", "replay", "controls"),
    "retention": ("binding", "scope", "controls"),
}
PROFILES = ("available", "delayed", "shared", "withheld")
SEALS = Path(__file__).with_name("fixture-freeze.json")


def digest(raw):
    return sha256(raw).hexdigest()


def serialize(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def source_evidence():
    raw = {name: (ROOT / path).read_bytes() for name, path in SOURCES.items()}
    pins = {SOURCES[name]: digest(data) for name, data in raw.items()}
    docs = {name: json.loads(data) for name, data in raw.items()}
    native, runs = docs["native-replay"], docs["native-qualification"]
    proof, provider = docs["proof"], docs["provider"]
    study, record = docs["study"], docs["flywheel"]
    det = proof["consensus_detached_audit"]
    native_records = native["records"]
    cohorts = runs["cohorts"]

    assert runs["detached_replay_sha256"] == digest(raw["native-replay"])
    for left, right in zip(native_records, cohorts, strict=True):
        for key in ("chain_id", "tip", "height", "ledger_sha256", "balances"):
            assert left[key] == right[key]
        assert left["passed"] is True
    assert [case["height"] for case in native_records] == [19, 22]
    assert provider["candidate"]["observation"] == provider["incumbent"]["observation"]
    assert proof["verdict"] == provider["verdict"] == "pass"
    assert study["flywheel_record"] == digest(raw["flywheel"])
    assert study["verification_receipt"] == record["verification"]["receipt_sha256"]
    assert native["production_authority"] is proof["production_authority"] is provider["production_authority"] is False
    assert study["production_authority"] is study["transfer"]["production_authority"] is False

    real = {
        "native": {
            "headline": [case["height"] for case in native_records],
            "binding": [runs["detached_replay_sha256"], *[case["ledger_sha256"] for case in cohorts]],
            "replay": [[case["chain_id"], case["tip"], case["balances"]] for case in native_records],
            "scope": [runs["execution"], native["production_authority"]],
            "controls": [provider["runtime_checks"] for provider in native["providers"]],
        },
        "proof": {
            "headline": [proof["verdict"], proof["consensus_theorems"], proof["lattice_statements"]],
            "binding": [proof["lean_binary_sha256"], proof["parts"]["consensus"]["binary_sha256"]],
            "replay": [proof["lattice_replay_receipts"], det["manifest_sha256"], det["verdict"]],
            "scope": [proof["schema"], proof["production_authority"]],
            "controls": det["comparison"],
        },
        "provider": {
            "headline": [provider["verdict"], provider["candidate"]["observation"]["verification"]["certified_blocks"]],
            "binding": [provider["candidate_source_commit"],
                        *[provider[key]["libsodium_binary_sha256"] for key in ("incumbent", "candidate")]],
            "replay": [provider[key]["observation"] for key in ("incumbent", "candidate")],
            "scope": [provider["scope"], provider["production_authority"]],
            "controls": [provider[key]["ed25519_point_calls"] for key in ("incumbent", "candidate")],
        },
        "observer": {
            "headline": [study["transfer"]["advisory_count"]],
            "binding": study["transfer"]["input_sha256"],
            "replay": [study[key]["observed"] for key in ("transfer", "conventional")],
            "scope": [study["transfer"]["scope"], study["transfer"]["production_authority"]],
            "controls": [status for status in study["transfer"]["observed"] if status == "unavailable"],
        },
        "retention": {
            "headline": [study["review"]["accepted"], study["review"]["classes"]],
            "binding": [study["flywheel_record"], study["verification_receipt"], record["verification"]],
            "replay": study["review"],
            "scope": [record["applicability"], study["production_authority"]],
            "controls": study["controls"],
        },
    }
    return pins, real


def readout(family, baseline, item):
    # A different presentation is normalized only by JSON parsing and exact
    # pinned value comparison. Similar names and headlines carry no authority.
    envelope = json.loads(item)
    assert envelope["family"] == family
    return {name: int(name in envelope["fragments"] and envelope["fragments"][name] == baseline[name])
            for name in FIELDS}


def make_cases(family, baseline, cohort, *, rule=None, split=None):
    training, withheld = [], []
    seed = digest(serialize([family, cohort, SOURCES]))
    random = Random(seed)
    # The two fixed cohorts use opposite parity. A fresh exact projection is
    # withheld in each cohort, and no IDs, expected labels or raw held-out
    # fragments are included in the constructor input.
    for flags in product((0, 1), repeat=len(FIELDS)):
        label = (all(flags[FIELDS.index(name)] for name in REQUIRED[family])
                 if rule is None else rule(dict(zip(FIELDS, flags))))
        hidden = sum(flags) % 2 == cohort if split is None else split(flags, cohort)
        ordering = list(FIELDS)
        random.shuffle(ordering)
        fragments = {}
        for name in ordering:
            if flags[FIELDS.index(name)]:
                fragments[name] = baseline[name]
            elif hidden and random.randrange(2):
                fragments[name] = {"status": "unavailable in disposable claim packet"}
        envelope = {"family": family, "fragments": fragments,
                    "presentation": "routed-review" if hidden else "development-review"}
        raw = json.dumps(envelope, indent=2 if hidden else None).encode()
        facts = readout(family, baseline, raw)
        assert tuple(facts.values()) == flags
        item = {"facts": facts, "label": label, "receipt": digest(raw)}
        (withheld if hidden else training).append(item)
    random.shuffle(training)
    random.shuffle(withheld)
    return training, withheld


def schedule(profile):
    def op(ident, output, needs, phase="selection"):
        return {"id": ident, "output": output, "needs": list(needs), "phase": phase, "units": 1}

    available = ["pinned-input"]
    operations = []
    if profile != "available":
        operations.extend([
            op("promotion-label", "evaluator-label", (), "evaluation"),
            op("summary-binding", "binding", ("evaluator-label",)),
            op("pending-replay", "replay", ("evaluator-label",)),
        ])
    if profile == "shared":
        operations.append(op("decode-archived-packet", "archived-packet", ("pinned-input",)))
    for name in FIELDS:
        if profile == "withheld" and name == "replay":
            continue
        prerequisites = ("archived-packet",) if profile == "shared" and name in ("binding", "replay") else ("pinned-input",)
        operations.append(op("public-" + name, name, prerequisites))
    return {"available": available, "operations": operations, "failed_attempt_units": 1}


def prepare(check=True):
    pins, raw = source_evidence()
    dossiers = []
    for family, input_data in raw.items():
        for cohort in (0, 1):
            train, hidden = make_cases(family, input_data, cohort)
            for profile in PROFILES:
                public = {"family": family, "cohort": cohort, "profile": profile,
                          "development": train, **schedule(profile)}
                dossiers.append((public, hidden))
    seal = {"sources": pins, "contract": digest((Path(__file__).with_name("contract.json")).read_bytes()),
            "fixtures_sha256": digest(serialize(dossiers)), "families": len(raw), "cells": len(dossiers),
            "heldout_per_cell": len(dossiers[0][1]), "reference": REQUIRED}
    if check and serialize(json.loads(SEALS.read_bytes())) != serialize(seal):
        raise ValueError("controller inputs or withheld truth differ from the committed fixture seal")
    return dossiers, seal


if __name__ == "__main__":
    print(json.dumps(prepare(check=False)[1], indent=2, sort_keys=True))
