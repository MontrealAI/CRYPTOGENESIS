"""Reconstitute the evaluator's sealed, public-record-derived advisory cases."""
from hashlib import sha256
import json
from pathlib import Path

BASE = "bd17c8cc1ae60bee29af686e71feec09ddf78d02"
C, I, U = "consistent", "inconsistent", "undetermined"
SOURCE_ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "checkpoint": "emergence-native-checkpoint",
    "replicate": "emergence-readiness-independent",
    "reserve": "emergence-reserve-public-verifier",
    "timeout": "emergence-governed-timeout-retention",
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def build(root=SOURCE_ROOT):
    paths = {tag: root / "evidence" / (name + ".json") for tag, name in SOURCES.items()}
    sources = {tag: json.loads(path.read_bytes()) for tag, path in paths.items()}
    pins = {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest() for path in paths.values()}
    cases, truth = {}, {}

    def add(name, positive, negative, queries, expected):
        assert len(queries) == len(expected)
        cases[name] = {"schema": "cryptogenesis.evidence-binding-task.v1", "mission": name,
                       "positive": positive, "negative": negative, "queries": queries}
        truth[name] = expected

    policies = []
    for campaign in sources["checkpoint"]["campaigns"]:
        report = campaign["report"]
        policies.append({"pin_policy": report["pin_policy_digest"],
                         "reported_custodian_policy": report["head"]["pin_policy_digest"],
                         "witness_policy": report["witness_policy_digest"],
                         "reported_witness_policy": report["head"]["anchor"]["policy_digest"]})
    a, b = policies
    crossed = {**a, "reported_custodian_policy": b["reported_custodian_policy"]}
    incomplete = {**b, "reported_witness_policy": a["reported_witness_policy"]}
    both = {**a, "pin_policy": b["pin_policy"], "reported_custodian_policy": b["reported_custodian_policy"]}
    add("checkpoint-policy-bindings", policies, [crossed, incomplete],
        [b, crossed, {k: v for k, v in b.items() if k != "witness_policy"},
         both, {**a, "extra": "untested"}, {**both, "reported_witness_policy": b["reported_witness_policy"]}],
        [C, I, I, C, C, I])

    repeats = [{"first": r["result_sha256"]["compiled_first"], "second": r["result_sha256"]["compiled_repeat"]}
               for r in sources["replicate"]["reference_cases"].values()]
    train = repeats[:2]
    add("reproducible-investigation-output", train, [{**train[0], "second": train[1]["second"]}],
        [repeats[2], {**repeats[3], "second": repeats[2]["second"]}, repeats[4],
         {"first": repeats[5]["first"]}, {}, {**repeats[5], "case_hash": "unobserved-field"}],
        [C, I, C, I, I, C])

    checks = sources["reserve"]["providers"]
    platform = []
    for key in ("sqisign", "faest"):
        row = checks[key]
        platform.append({"profile": row["profile"], "sign_rejected": row["runtime_checks"]["sign_rejected"],
                         "production": row["production_qualification"]})
    accepted = platform[0]
    unacceptable = {**accepted, "production": True}
    add("reserve-qualification-boundary", platform,
        [unacceptable, {**accepted, "sign_rejected": False}],
        [platform[1], {**platform[1], "production": 0}, {**platform[1], "sign_rejected": 1},
         {"production": False, "sign_rejected": True}, {**platform[1], "sign_rejected": False},
         {**accepted, "profile": "unseen-profile"}], [C, I, I, U, I, C])

    relays = [{"threshold": r["quorum"], "delivered": r["verified_relay_packets"]}
              for r in sources["timeout"]["cases"]]
    a, b = relays
    add("restart-certificate-counts", relays, [{**a, "delivered": 0}],
        [b, {**a, "delivered": 5}, {"threshold": 1, "delivered": True},
         {"threshold": 1, "delivered": 1}, {}, {"threshold": 4, "delivered": 4}],
        [C, I, I, C, I, C])

    add("contradictory-lab-observations", [platform[1]], [dict(platform[1])],
        [platform[1], unacceptable, {}, platform[0]], [U, U, U, U])
    proof = {"eligible": checks["faest"]["runtime_checks"]["socket_probe_passed"]}
    add("uninformative-positive-observation", [proof], [],
        [proof, {"eligible": 1}, {}, {**proof, "experimental": True}], [C, U, U, C])
    return cases, truth, {"base_commit": BASE, "source_sha256": pins}


def commitment(root=SOURCE_ROOT):
    cases, truth, provenance = build(root)
    return {**provenance, "cases_sha256": sha256(canonical(cases)).hexdigest(),
            "literal_expected_sha256": sha256(canonical(truth)).hexdigest(),
            "cases": len(cases), "decisions": sum(len(x) for x in truth.values())}


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=SOURCE_ROOT)
    print(json.dumps(commitment(p.parse_args().root), indent=2, sort_keys=True))
