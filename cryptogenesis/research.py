"""Resumable, read-only research inputs and offline policy qualification."""

import argparse
import fcntl
import hashlib
import itertools
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import urlsplit

from . import codec


DEFAULT_EVIDENCE = Path(__file__).resolve().parents[1] / "research" / "standards.json"
STAGES = ("anticipate", "invent", "verify", "evolve", "compound")
MAX_FILE_BYTES = 1_048_576
SOURCE_FIELDS = {"id", "title", "url", "observation"}
ALGORITHM_FIELDS = {"algorithm", "family", "source"}
THRESHOLD = 2


def _read_bytes(path):
    with path.open("rb") as handle:
        data = handle.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError(f"research file exceeds {MAX_FILE_BYTES} bytes")
    return data


def _records(items, fields, limit):
    if not isinstance(items, list) or not 1 <= len(items) <= limit:
        raise ValueError("invalid evidence list size")
    if any(
        not isinstance(item, dict) or set(item) != fields
        or any(not isinstance(value, str) or not value.strip() or len(value) > 1000 for value in item.values())
        for item in items
    ):
        raise ValueError("invalid evidence record")
    return items


def load_evidence(path):
    raw = _read_bytes(path)
    evidence = codec.loads(raw)
    if not isinstance(evidence, dict) or set(evidence) != {"schema", "sources", "registry", "candidates"}:
        raise ValueError("invalid research evidence document")
    if type(evidence["schema"]) is not int or evidence["schema"] != 1:
        raise ValueError("unsupported research evidence schema")
    sources = _records(evidence["sources"], SOURCE_FIELDS, 32)
    registry = _records(evidence["registry"], ALGORITHM_FIELDS, 3)
    candidates = _records(evidence["candidates"], ALGORITHM_FIELDS, 32)
    source_ids = {source["id"] for source in sources}
    for source in sources:
        url = urlsplit(source["url"])
        if url.scheme != "https" or not url.hostname or url.username or url.password:
            raise ValueError("source references must be HTTPS URLs without credentials")
    if len(source_ids) != len(sources):
        raise ValueError("duplicate research source ID")
    if len({algorithm["family"] for algorithm in registry}) != 3:
        raise ValueError("the model requires three distinct genesis signature families")
    names = {algorithm["algorithm"].casefold() for algorithm in registry + candidates}
    if len(names) != len(registry) + len(candidates):
        raise ValueError("duplicate research signature algorithm")
    if any(algorithm["source"] not in source_ids for algorithm in registry + candidates):
        raise ValueError("unknown research source ID")
    return evidence, hashlib.sha256(raw).hexdigest()


def _subsets(items, max_size=None):
    ordered = sorted(items)
    limit = len(ordered) if max_size is None else max_size
    for size in range(limit + 1):
        yield from itertools.combinations(ordered, size)


def _authorized(available, active, threshold=THRESHOLD):
    return len(set(available).intersection(active)) >= threshold


def _case(name, name_fr, passed):
    return {"name": name, "name_fr": name_fr, "passed": passed}


def verify_policy(families):
    """Enumerate authorization, custody, and fixed-set quorum assumptions."""
    if len(families) != 3 or len(set(families)) != 3:
        raise ValueError("the model requires exactly three distinct families")
    initial = [
        {
            "controlled_families": list(controlled),
            "single_family_baselines": {
                family: _authorized(controlled, [family], 1) for family in sorted(families)
            },
            "genesis_authorizes": _authorized(controlled, families),
        }
        for controlled in _subsets(families)
    ]
    custody = []
    for retired in sorted(families):
        survivors = set(families) - {retired}
        for available in _subsets(families):
            usable = set(available) & survivors
            custody.append({
                "retired_family": retired,
                "available_families": list(available),
                "usable_families": sorted(usable),
                "retirement_gate_satisfied": _authorized(available, survivors),
                "post_retirement_authorizes": _authorized(available, survivors),
            })

    # A quorum includes three of four validators. An honest validator persists
    # one vote per height. Up to one identity can violate that assumption.
    validators = range(4)
    quorums = list(itertools.combinations(validators, 3))
    honest_intersections = [
        len(set(left).intersection(right) - set(faulty))
        for left, right in itertools.product(quorums, repeat=2)
        for faulty in _subsets(validators, 1)
    ]
    readiness = [
        {
            "ready_validators": list(ready),
            "vote_quorum_available": len(ready) >= 3,
            "scheduled_retirement_ready": 0 in ready and len(ready) >= 3,
        }
        for ready in _subsets(validators)
    ]
    checks = [
        _case("single-family capability authorizes its matching baseline only", "Une seule famille suffit uniquement dans la référence correspondante", all(
            row["single_family_baselines"][row["controlled_families"][0]] and not row["genesis_authorizes"]
            for row in initial if len(row["controlled_families"]) == 1
        )),
        _case("two-family capability reaches the genesis threshold", "Deux familles satisfont le seuil de genèse", all(
            row["genesis_authorizes"]
            for row in initial if len(row["controlled_families"]) == 2
        )),
        _case("a retired family cannot count towards authorization", "Une famille retirée ne participe plus à l’autorisation", all(
            row["retired_family"] not in row["usable_families"] for row in custody
        )),
        _case("both surviving families are required to authorize retirement", "Le retrait exige les deux familles intactes", all(
            row["retirement_gate_satisfied"] == (len(row["usable_families"]) == 2) for row in custody
        )),
        _case("both surviving families are required to authorize after retirement", "Après le retrait, les deux familles intactes sont requises", all(
            row["post_retirement_authorizes"] == (len(row["usable_families"]) == 2) for row in custody
        )),
        _case("loss of one remaining family halts the affected authorization", "La perte d’une famille intacte bloque l’autorisation concernée", all(
            not row["post_retirement_authorizes"] for row in custody if len(row["usable_families"]) == 1
        )),
        _case("each pair of quorums intersects in an honest validator", "Deux quorums quelconques partagent un validateur honnête", min(honest_intersections) >= 1),
        _case("planned retirement readiness requires leader and vote quorum", "Préparer un retrait planifié exige le validateur principal et un quorum", all(
            row["scheduled_retirement_ready"] == (
                0 in row["ready_validators"] and row["vote_quorum_available"]
            ) for row in readiness
        )),
    ]
    return {
        "method": "Finite sets of signature-family capabilities, credential availability and validator identities.",
        "checks": checks,
        "genesis_capabilities": initial,
        "retirement_custody": custody,
        "validator_readiness": readiness,
        "quorum": {
            "validators": len(validators),
            "required_votes": 3,
            "maximum_byzantine_identities": 1,
            "enumerated_pairs_with_fault_sets": len(honest_intersections),
            "minimum_honest_intersection": min(honest_intersections),
        },
        "limitations": [
            "This is an abstract, bounded model. The result assumes the cryptography, validation and durable voting rules implement its premises.",
            "Shared software, hashing, entropy, key custody and validator hosts can invalidate family or validator independence.",
            "Quorum intersection covers safety in the stated fixed-set model. It gives no liveness or historical synchronization guarantee.",
        ],
    }


def _anticipate(evidence, _records):
    return {
        "sources": evidence["sources"],
        "registry": evidence["registry"],
        "question": "How can we retire exactly one modeled signature family and preserve owner control when both surviving credentials are available?",
        "dependencies_to_review": ["hashing", "entropy", "OpenSSL provider", "hosts", "custody", "persistent consensus locks"],
    }


def _invent(evidence, _records):
    families = {algorithm["family"] for algorithm in evidence["registry"]}
    return {
        "candidate": "Require demonstrated custody of both survivors before a scheduled retirement proceeds.",
        "alternatives": [
            {"route": "Keep 2-of-3 until more custody evidence is available", "tradeoff": "Preserves an extra authorization route while the suspect family remains eligible to count."},
            {"route": "Retire immediately and accept degraded availability", "tradeoff": "Removes the suspect family's eligibility. Owners missing either surviving credential cannot authorize new activity."},
        ],
        "replacement_assessment": [
            {
                **candidate,
                "verdict": "shares a genesis family" if candidate["family"] in families else "distinct family on paper; qualification pending",
            }
            for candidate in evidence["candidates"]
        ],
    }


def _verify(evidence, _records):
    families = [algorithm["family"] for algorithm in evidence["registry"]]
    return verify_policy(families)


def _evolve(_evidence, records):
    verification = records["verify"]["result"]
    passed = all(check["passed"] for check in verification["checks"])
    return {
        "title": "Surviving credential readiness before signature-family retirement",
        "title_fr": "Vérifier les clés intactes avant de retirer une famille de signatures",
        "qualification": "verified in a bounded model" if passed else "blocked by a bounded-model counterexample",
        "qualification_fr": "vérifié dans un modèle borné" if passed else "bloqué par un contre-exemple dans le modèle borné",
        "authority": "reviewable recommendation requiring separate governance approval",
        "recommendation": [
            "Rehearse custody and recovery for both surviving families with separate signers before scheduling a retirement.",
            "Verify both council credentials and surviving credentials for the fixed leader plus enough validators to satisfy quorum. Publish account readiness separately, and flag dormant or unreachable accounts.",
            "During emergency retirement, publish which parties may lose availability. Preserve the two-family threshold and treat insufficient surviving credentials as a halt for the affected authorization.",
            "Keep qualified replacement status open until independent review covers the cryptographic assumption, implementation, custody, protocol upgrade and migration evidence.",
        ],
        "recommendation_fr": [
            "Répéter les procédures de garde et de récupération des deux familles intactes avec des signataires distincts avant de planifier un retrait.",
            "Vérifier les deux clés du conseil et celles du validateur principal et du quorum. Publier l’état de préparation des comptes séparément, en signalant les comptes dormants ou injoignables.",
            "En cas de retrait d’urgence, indiquer qui pourrait perdre l’accès. Maintenir le seuil à deux familles et suspendre toute autorisation pour laquelle les clés intactes sont insuffisantes.",
            "Soumettre tout remplacement à un examen indépendant de ses hypothèses, de son implémentation, de la garde des clés et des preuves de migration.",
        ],
        "restoration": "No candidate in this evidence run has qualified to restore three-family redundancy.",
        "restoration_fr": "Cette étude n’a qualifié aucun candidat pour rétablir la redondance à trois familles.",
        "source_ids": [source["id"] for source in records["anticipate"]["result"]["sources"]],
        "model_evidence_sha256": records["verify"]["sha256"],
        "scope": "Applies to the declared model. No proposal is submitted, signed or activated by this process.",
    }


def _compound(_evidence, records):
    return {
        "retained_artifacts": {stage: record["sha256"] for stage, record in records.items()},
        "retained_negative_results": [
            "Two controlled active families satisfy the initial threshold.",
            "Loss of either survivor makes 2-of-2 authorization unavailable for an affected signer.",
            "Family labels cannot establish protection from common-mode failures.",
        ],
        "successor_experiment": "Measure surviving-credential readiness and assess a distinct-family candidate in a separate qualified implementation and custody review.",
    }


_OPERATIONS = dict(zip(STAGES, (_anticipate, _invent, _verify, _evolve, _compound), strict=True))


def _record(stage, result, previous):
    entry = {"stage": stage, "result": result, "previous_sha256": previous}
    return {**entry, "sha256": codec.digest(entry)}


def _validate_state(state, evidence_sha256):
    if not isinstance(state, dict) or set(state) != {"schema", "evidence_sha256", "journal"}:
        raise ValueError("invalid research journal")
    if type(state["schema"]) is not int or state["schema"] != 1:
        raise ValueError("unsupported research journal schema")
    if state["evidence_sha256"] != evidence_sha256:
        raise ValueError("research evidence changed; choose a fresh journal path")
    journal = state["journal"]
    if not isinstance(journal, list) or len(journal) > len(STAGES):
        raise ValueError("invalid research journal length")
    previous = evidence_sha256
    for stage, entry in zip(STAGES, journal):
        if not isinstance(entry, dict) or not isinstance(entry.get("result"), dict):
            raise ValueError(f"invalid research journal entry for {stage}")
        if entry != _record(stage, entry["result"], previous):
            raise ValueError(f"invalid research journal digest for {stage}")
        previous = entry["sha256"]


def read_journal(path):
    """Read public local research artifacts after checking journal consistency."""
    state = codec.loads(_read_bytes(Path(path)))
    evidence_digest = state.get("evidence_sha256") if isinstance(state, dict) else None
    if (not isinstance(evidence_digest, str) or len(evidence_digest) != 64
            or any(char not in "0123456789abcdef" for char in evidence_digest)):
        raise ValueError("invalid evidence digest in research journal")
    _validate_state(state, evidence_digest)
    return state


def _save_state(path, state):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".research-", delete=False) as handle:
        temp_path = Path(handle.name)
        try:
            handle.write(codec.canonical(state) + b"\n")
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            temp_path.unlink(missing_ok=True)
            raise
    try:
        temp_path.replace(path)
        dir_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    finally:
        temp_path.unlink(missing_ok=True)


def run_cycle(state_path, evidence_path=DEFAULT_EVIDENCE, steps=len(STAGES)):
    """Run up to five bounded stages and atomically commit each completed stage."""
    if type(steps) is not int or not 1 <= steps <= len(STAGES):
        raise ValueError("research steps must be between 1 and 5")
    state_path = Path(state_path).resolve()
    evidence_path = Path(evidence_path).resolve()
    lock_path = state_path.with_name(state_path.name + ".lock")
    if evidence_path in {state_path, lock_path.resolve()}:
        raise ValueError("research evidence and journal paths must differ")
    evidence, evidence_sha256 = load_evidence(evidence_path)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = {"schema": 1, "evidence_sha256": evidence_sha256, "journal": []}
        if state_path.exists():
            state = codec.loads(_read_bytes(state_path))
        _validate_state(state, evidence_sha256)
        journal = state["journal"]
        records = {entry["stage"]: entry for entry in journal}
        previous = journal[-1]["sha256"] if journal else evidence_sha256
        for stage in STAGES[len(journal):][:steps]:
            result = _OPERATIONS[stage](evidence, records)
            entry = _record(stage, result, previous)
            journal.append(entry)
            records[stage] = entry
            previous = entry["sha256"]
            _save_state(state_path, state)
        return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=Path(".genesis/research-state.json"))
    parser.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE)
    parser.add_argument("--steps", type=int, choices=range(1, len(STAGES) + 1), default=len(STAGES))
    args = parser.parse_args()
    try:
        state = run_cycle(args.state, args.evidence, args.steps)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"research: {exc}\n")
    print(json.dumps(state, indent=2, ensure_ascii=False, sort_keys=True))
    report = next((entry["result"] for entry in state["journal"] if entry["stage"] == "verify"), None)
    return int(report is not None and not all(check["passed"] for check in report["checks"]))


if __name__ == "__main__":
    raise SystemExit(main())
