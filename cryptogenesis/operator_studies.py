"""Isolated evidence runs and advisory studies used by the operator console."""

from hashlib import sha256
from itertools import combinations
from pathlib import Path

from .catastrophe import run as run_survival
from .codec import canonical
from .modelcheck import FAMILIES, Policy, authorization_accepts
from .research import EVIDENCE_SCHEMA, PROPOSAL_SCHEMA, ResearchJournal
from .wallet import read_json, write_json


def _sha(value):
    return sha256(canonical(value)).hexdigest()


SURVIVAL_CHECKS = {
    "all_isolated_forgery_controls_matched": ("Isolated family-compromise controls passed", "Les contrôles isolés de compromission ont réussi"),
    "real_transfer_committed_by_four_processes": ("Four validators recorded a legitimate transfer", "Quatre validateurs ont inscrit un transfert légitime"),
    "family_retirement_with_one_validator_offline": ("Three validators finalize retirement with one peer offline", "Trois validateurs finalisent le retrait avec un pair hors ligne"),
    "owner_migration_committed_with_surviving_families": ("Owner migrates to surviving families", "Le propriétaire migre vers les familles intactes"),
    "post_migration_transfer_committed": ("Owner authorizes a new transfer after migration", "Le propriétaire autorise un nouveau transfert après la migration"),
    "two_nodes_cannot_finalize_a_block": ("Two validators cannot finalize a block", "Deux validateurs ne peuvent finaliser un bloc"),
    "insufficient_quorum_keeps_committed_height_unchanged": ("Without quorum, the finalized height is preserved", "Sans quorum, la hauteur finalisée est préservée"),
    "exact_proposal_retry_reuses_durable_votes": ("Retrying the same proposal reuses durable votes", "La reprise de la même proposition réutilise les votes persistants"),
    "restarted_validator_catches_up_to_identical_tip": ("A restarted validator catches up", "Un validateur redémarré rattrape le registre"),
    "balances_preserved_through_retirement_and_migration": ("Balances survive retirement and migration", "Les soldes survivent au retrait et à la migration"),
    "all_processes_recover_from_durable_storage": ("All validators restore their finalized history", "Tous les validateurs restaurent leur historique finalisé"),
    "public_archive_replays_all_real_signatures_and_transitions": ("Public archive replays all certified transitions", "L’archive publique rejoue les transitions certifiées"),
    "mismatched_external_checkpoint_rejected": ("Mismatched checkpoint is rejected", "Un point de contrôle incompatible est refusé"),
}


def survival_report(workspace):
    directory = workspace / "networks"
    summary = run_survival(directory)
    scenarios = []
    for observed in summary["scenarios"]:
        family = observed["retired_family"]
        report = read_json(directory / family / "public" / "report.json")
        scenarios.append({
            "family": family,
            "checks": [{"id": item["name"], "passed": item["passed"]} for item in report["checks"]],
            "status": "VERIFIED" if report["status"] == "passed" else "NOT VERIFIED",
            "restoration": "NOT VERIFIED",
            "details": {"remaining": [name for name in FAMILIES if name != family], "validators": 4,
                        "qualified_replacement": None, "certified_height": observed["height"],
                        "certified_tip": observed["final_tip"]},
        })
    return {"source": "Isolated loopback validator processes and replayed test archives", "scenarios": scenarios,
            "verification": {"modeled_family_retirement": summary["status"] == "passed",
                             "qualified_replacement": False, "production_readiness": False}}


def survival_view(report):
    for scenario in report["scenarios"]:
        for check in scenario["checks"]:
            name, french = SURVIVAL_CHECKS.get(check["id"], (check["id"].replace("_", " "), None))
            check.update(name=name, name_fr=french)
    return report


CUSTODY_TITLE = "Surviving credential readiness before retirement"
CUSTODY_TITLE_FR = "Vérifier les clés intactes avant un retrait"
CUSTODY_SOURCES = [
    {"title": "NIST CSWP 39 Update 1 — Considerations for Achieving Crypto Agility", "url": "https://csrc.nist.gov/pubs/cswp/39/upd1/considerations-for-achieving-cryptographic-agility/final"},
    {"title": "NIST FIPS 204 — Module-Lattice Digital Signatures", "url": "https://csrc.nist.gov/pubs/fips/204/final"},
    {"title": "NIST FIPS 205 — Stateless Hash-Based Digital Signatures", "url": "https://csrc.nist.gov/pubs/fips/205/final"},
]


def _custody_cases():
    return [{"retired": retired, "available": sorted(available)} for retired in FAMILIES
            for size in range(len(FAMILIES) + 1) for available in combinations(FAMILIES, size)]


def _custody_run(workload, *, recommend_if_available):
    policy = Policy(frozenset(FAMILIES), 2)
    outcomes = []
    for case in workload:
        retired = frozenset([case["retired"]])
        available = frozenset(case["available"])
        custody_ready = authorization_accepts(policy, available, retired)
        recommend = custody_ready if recommend_if_available else True
        outcomes.append({**case, "ready": custody_ready, "recommend": recommend})
    return outcomes


def custody_study(journal_path):
    """Record an evaluated custody recommendation in the incumbent research journal."""
    journal = ResearchJournal(journal_path)
    workload = _custody_cases()
    policy = _sha({"families": list(FAMILIES), "threshold": 2})
    source_sha256 = sha256(Path(__file__).read_bytes()).hexdigest()
    artifacts = {role: {"artifact_sha256": _sha({"source_sha256": source_sha256, "role": role}),
                        "security_policy_sha256": policy} for role in ("baseline", "candidate")}
    proposal = {"schema": PROPOSAL_SCHEMA, "title": CUSTODY_TITLE,
        "hypothesis": "Checking both surviving credentials will eliminate false-ready recommendations in the finite custody model.",
        "baseline_rationale": "Compare scheduling a previously authorized retirement without a separate custody rehearsal.",
        **artifacts, "workload_sha256": _sha(workload),
        "acceptance": {"objective": {"metric": "false_ready", "direction": "lower", "min_improvement_bps": 10000},
                       "guardrails": [{"metric": "false_not_ready", "direction": "lower", "max_regression_bps": 0}],
                       "required_security_cases": ["fixed_threshold"]}}
    entry = journal.create(proposal)
    logs = {}
    for role in artifacts:
        results = _custody_run(workload, recommend_if_available=role == "candidate")
        log_digest = _sha(results)
        log_path = Path(journal_path).parent / "research-artifacts" / (log_digest + ".json")
        if not log_path.exists():
            try:
                write_json(log_path, results)
            except FileExistsError:
                pass
        if _sha(read_json(log_path)) != log_digest:
            raise ValueError("retained custody log does not match its digest")
        fixed_threshold = all(item["ready"] == (len(set(item["available"]) - {item["retired"]}) >= 2)
                              for item in results)
        logs[role] = {**artifacts[role], "workload_sha256": proposal["workload_sha256"],
                      "environment_sha256": _sha({"source": source_sha256, "environment": "deterministic finite custody model"}),
                      "run_log_sha256": log_digest, "measurement_kind": "observed", "security_cases": {"fixed_threshold": fixed_threshold},
                      "metrics": {"false_ready": sum(item["recommend"] and not item["ready"] for item in results),
                                  "false_not_ready": sum(item["ready"] and not item["recommend"] for item in results)}}
    evidence = {"schema": EVIDENCE_SCHEMA, "proposal_id": entry["proposal_id"], **logs,
                "notes": "Counts are observations from an exhaustive finite model. They are not network measurements or independent assurance."}
    checked = journal.evaluate(entry["proposal_id"], evidence)
    return {"proposal_id": entry["proposal_id"], "evaluation_id": checked["record_id"], "cases": len(workload)}


def research_view(journal_path, study):
    records = ResearchJournal(journal_path).inspect()
    latest = next((item for item in reversed(records) if item["kind"] == "proposal"), None)
    if latest is None:
        return {"stage": None, "complete": False, "proposal": None, "verification": None}
    if study:
        latest = next((item for item in records if item["proposal_id"] == study["proposal_id"] and item["kind"] == "proposal"), latest)
    evaluation = next((item for item in reversed(records) if item["proposal_id"] == latest["proposal_id"] and item["kind"] == "evaluation"
                       and (not study or item["record_id"] == study["evaluation_id"])), None)
    decision = evaluation["payload"]["decision"] if evaluation is not None else None
    proposal = {"title": latest["payload"]["title"], "qualification": decision["status"] if decision is not None else "awaiting evidence",
                "recommendation": [latest["payload"]["hypothesis"]], "sources": [], "model_evidence_sha256": evaluation["record_id"] if evaluation else None}
    verification = None if decision is None else {"checks": [{"name": row["metric"], "passed": row["satisfied"] is True} for row in decision["comparisons"]]}
    if study and latest["proposal_id"] == study["proposal_id"] and decision:
        row = decision["comparisons"][0]
        baseline, candidate, cases = row["baseline"], row["candidate"], study["cases"]
        proposal.update(title_fr=CUSTODY_TITLE_FR, qualification="Review-ready within the finite model" if decision["status"] == "review-ready" else decision["status"],
            qualification_fr="Prêt pour examen dans le modèle borné" if decision["status"] == "review-ready" else "En attente de qualification",
            recommendation=["Rehearse both surviving credentials before scheduling retirement. Publish any expected loss of access and keep the existing authorization threshold."],
            recommendation_fr=["Répéter l’utilisation des deux clés intactes avant de prévoir le retrait. Publier toute perte d’accès prévue et maintenir le seuil d’autorisation existant."],
            sources=CUSTODY_SOURCES, restoration="No replacement family was qualified by this study.",
            restoration_fr="Cette étude n’a qualifié aucune famille de remplacement.")
        verification["checks"][0].update(name=f"False-ready recommendations in {cases} cases: {baseline} to {candidate}",
                                           name_fr=f"Préparations surestimées, sur {cases} cas : de {baseline} à {candidate}")
    return {"stage": "evaluated" if decision is not None else "proposed", "complete": decision is not None,
            "proposal": proposal, "verification": verification}
