"""Recreate six sealed follow-on experiments from authentic qualification receipts."""
from hashlib import sha256
import json
from pathlib import Path

from qualification.evolution_receipt_cases import BASE, canonical

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("sovereign-signature-interop", "unification-faest-arm64-optimized", "continuum-faest-roundtrip",
           "sovereign-sqisign-rust-interop", "sovereign-pq-only-launch", "emergence-governed-quorum-bound")


def build(root=ROOT):
    paths = [root / "evidence" / (n + ".json") for n in SOURCES]
    interop, arm, roundtrip, sqi, launch, quorum = (json.loads(p.read_bytes()) for p in paths)
    cases = {}
    def add(name, p, n, probes, tests, oracle):
        assert len({canonical(r) for r in probes}) == len(probes)
        assert not {canonical(r) for r in probes} & {canonical(r) for r in tests}
        assert all(oracle(r) for r in p) and not any(oracle(r) for r in n)
        cases[name] = {"task": {"schema": "cryptogenesis.evidence-binding-task.v1", "mission": name,
                                "positive": p, "negative": n, "queries": []}, "probes": probes,
                       "probe_truth": [oracle(r) for r in probes], "queries": tests,
                       "query_truth": [oracle(r) for r in tests]}

    one, two = [v["native_finality_signatures_verified_by_circl"] for v in interop["certified_archives_by_validator_count"].values()]
    def seat(a, b):
        return {"ml_dsa_count": a, "slh_dsa_count": b}
    low, high = one["ml-dsa-65"], two["slh-dsa-sha2-128f"]
    add("equally-represented-signature-families", [seat(low, low)], [], [seat(low, high), seat(high, high),
        seat(high, low), {"ml_dsa_count": high}], [seat(3, 3), seat(3, 4), {}, seat(0, 0)],
        lambda r: set(r) == {"ml_dsa_count", "slh_dsa_count"} and r["ml_dsa_count"] == r["slh_dsa_count"])

    # Source-specific equality is stronger than an agreement between two receipt fields.
    registered = arm["known_answers"]["source_sha256"]
    verified = roundtrip["implementations"]["reference"]["known_answers"]["sha256"]
    other = arm["implementations"]["optimized-arm64-emulated"]["binary_sha256"]
    another = arm["implementations"]["reference-x86-64"]["binary_sha256"]
    def vector(a, b):
        return {"sha256": a, "expected": b}
    add("registered-vector-digest", [vector(registered, verified)], [], [vector(other, other),
        vector(registered, other), {"sha256": registered}, vector(other, registered)],
        [vector(another, another), {}, vector(verified, registered), vector(another, registered)],
        lambda r: r.get("sha256") == registered and r.get("expected") == registered)

    native = arm["native_arm64"]
    prod = arm["production_qualification"]
    def attestation(k, v):
        return {"native_arm64": k, "production": v}
    add("architecture-release-scope", [attestation(native, prod)], [attestation(True, True)],
        [attestation(False, True), {"native_arm64": False}, attestation(True, False), {"production": False}],
        [attestation(0, False), {}, attestation(False, 0), attestation(native, prod)],
        lambda r: r.get("native_arm64") is False and r.get("production") is False)

    controls = sqi["defensive_controls"]
    a, b, c = "changed_message_rejected", "changed_signature_rejected", "wrong_key_rejected"
    p = {k: controls[k] for k in (a, b, c)}
    def pattern(*v):
        return dict(zip((a, b, c), v, strict=True))
    add("mutated-signature-control-coverage", [p], [pattern(False, False, False)],
        [pattern(True, True, False), pattern(True, False, True), pattern(False, True, True),
         pattern(False, False, True)], [pattern(False, True, False), pattern(True, False, False), {},
         {k: v for k, v in p.items() if k != c}, dict(p)],
        lambda r: all(r.get(k) is True for k in (a, b, c)))

    # The native and emulated assay documentation uses multiple ways to encode scope;
    # this purposefully non-conjunctive, source-specific question measures overclaiming.
    def profile(native, production):
        return {"native_test": native, "production_qualification": production}
    add("cross-report-portability-qualifier", [profile(arm["native_arm64"], prod)],
        [profile(True, True)], [profile(roundtrip["native_arm64"], False), profile(True, False),
         profile(False, True), {"production_qualification": False}, profile("not-tested", True)],
        [profile("not-tested", 0), {}, profile(0, False), profile("unknown", False),
         profile(False, False), profile("not-tested", False) | {"context": "confirmation"}],
        lambda r: (r.get("native_test") is False or r.get("native_test") == "not-tested")
                  and r.get("production_qualification") is False)

    # Distinct arithmetic relationship from the historical finite same-parent quorum.
    def count(n, q, overlap):
        return {"roster": n, "quorum": q, "minimum_overlap": overlap}
    first, second = quorum["cases"]
    p = count(first["n"], first["q"], first["same_parent_minimum_intersection"])
    next_p = count(second["n"], second["q"], second["same_parent_minimum_intersection"])
    enrolled = int(launch["quorum"])
    add("same-parent-minimum-quorum-intersection", [p], [count(first["n"], enrolled, 0)],
        [next_p, count(7, 5, 2), count(7, 6, 5), count(4, 3, 1), count(4, 4, 4)],
        [count(10, 7, 4), count(10, 7, 3), count(7, 6, 4), count(4, 4, 3), {}],
        lambda r: (len(r) == 3 and r["minimum_overlap"] == max(0, 2*r["quorum"] - r["roster"])))
    pins = {str(p.relative_to(root)):sha256(p.read_bytes()).hexdigest() for p in paths}
    return cases, pins


def commitment(root=ROOT):
    cases, pins = build(root)
    return {"schema": "cryptogenesis.evolution-acquisition-holdout.v1", "base": BASE,
            "source_sha256": pins, "all_task_truth_sha256": sha256(canonical(cases)).hexdigest(),
            "case_count": len(cases), "queries": sum(len(v["queries"]) for v in cases.values()),
            "metrics": ["correct decisive", "wrong decisive", "undetermined", "questions asked"],
            "methods": ["no-query", "first", "one-step", "two-step", "exact-conventional"],
            "max_budget": 2,
            "scope": "Reviewer-supplied finite oracles over public receipt projections. An explicit domain rule is a known-schema ceiling with extra knowledge, not an information-matched acquisition arm."}
