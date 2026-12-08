"""English and French presentation for the offline continuity assessment."""

from html import escape


LABELS = {
    "en": {
        "title": "SOVEREIGN RESILIENCE Ω",
        "scope": "Planning assumptions and synthetic TEST scenarios. The journal above is verified historical evidence.",
        "unavailable": "Live evidence unavailable",
        "health": "Operational health and dependencies",
        "recovery": "Backup freshness and recovery resources",
        "custody": "Production authority and custody",
        "funding": "Financial sustainability",
        "incidents": "Open incidents",
        "risk": "Residual risk acceptance",
        "genesis": "Genesis requirements awaiting verified evidence",
        "service": "Critical function", "owner": "Responsible authority", "action": "Evidence required",
        "scenarios": "Synthetic stress scenarios",
        "scenario": "Scenario", "suspended": "Suspended functions", "runway": "Full months covered",
        "shortfall": "Immediate CAD shortfall", "zero-draw": "No recurring draw in model",
        "none": "None", "register": "Retained register commitment",
    },
    "fr": {
        "title": "SOVEREIGN RESILIENCE Ω",
        "scope": "Hypothèses de planification et scénarios TEST synthétiques. Le journal ci-dessus constitue une preuve historique vérifiée.",
        "unavailable": "Preuve en direct indisponible",
        "health": "État opérationnel et dépendances",
        "recovery": "Fraîcheur des sauvegardes et ressources de relève",
        "custody": "Autorité et garde en production",
        "funding": "Viabilité financière",
        "incidents": "Incidents ouverts",
        "risk": "Acceptation des risques résiduels",
        "genesis": "Exigences Genesis en attente de preuves vérifiées",
        "service": "Fonction critique", "owner": "Autorité responsable", "action": "Preuve requise",
        "scenarios": "Scénarios de crise synthétiques",
        "scenario": "Scénario", "suspended": "Fonctions suspendues", "runway": "Mois complets couverts",
        "shortfall": "Déficit immédiat en CAD", "zero-draw": "Aucun prélèvement récurrent dans le modèle",
        "none": "Aucune", "register": "Empreinte conservée du registre",
    },
}

SERVICES = {
    "finality": ("Native finality", "Finalité native"),
    "obligations": ("Economic obligations", "Obligations économiques"),
    "authority": ("Founder Authority", "Autorité du Fondateur"),
    "institutional-custody": ("Institutional custody", "Garde institutionnelle"),
    "independent-observation": ("Independent observation", "Observation indépendante"),
    "verified-restoration": ("Verified restoration", "Restauration vérifiée"),
    "protected-publication": ("Protected publication", "Publication protégée"),
    "funded-operation": ("Funded operations", "Exploitation financée"),
    "task-control": ("Task coordination", "Coordination des tâches"),
    "wallet-distribution": ("Wallet distribution", "Distribution du portefeuille"),
    "ai-assistance": ("AI assistance", "Assistance par IA"),
    "capacity-expansion": ("Capacity expansion", "Augmentation de capacité"),
}

OWNERS = {
    "consensus": ("Certified validators", "Validateurs certifiés"),
    "economics": ("Owners and budget governance", "Titulaires et gouvernance budgétaire"),
    "founding": ("Founder and enrolled founding quorum", "Fondateur et quorum fondateur inscrit"),
    "operations": ("Enrolled operators and observers", "Opérateurs et observateurs inscrits"),
    "evolution": ("Governance and release authorities", "Gouvernance et responsables de publication"),
}

GENESIS_EVIDENCE = {
    "finality": ("Signed seat enrollment and certified progress", "Inscription signée des sièges et progression certifiée"),
    "obligations": ("Exact supply and liability reconciliation", "Rapprochement exact de l’offre et des obligations"),
    "authority": ("Protected enrollment, tested succession and adoption",
                  "Inscription protégée, relève éprouvée et adoption"),
    "institutional-custody": ("Five segregated allocations and approved mandates",
                              "Cinq allocations distinctes et mandats approuvés"),
    "independent-observation": ("A separately administered observer's signed acceptance",
                                "Acceptation signée d’un observateur sous administration distincte"),
    "verified-restoration": ("Clean restore verified against an independent checkpoint",
                             "Restauration vérifiée par un point de contrôle indépendant"),
    "protected-publication": ("Enrolled quorum, staging and exact-source readback",
                              "Quorum inscrit, prépublication et vérification de la révision exacte"),
    "funded-operation": ("Verified external funding and approved contingency budget",
                         "Financement externe vérifié et budget de contingence approuvé"),
}

SCENARIOS = {
    "baseline": ("Baseline", "Référence"),
    "machine-loss": ("Machine loss", "Perte d’une machine"),
    "regional-interruption": ("Regional interruption", "Interruption régionale"),
    "prolonged-provider-loss": ("Prolonged provider loss", "Perte prolongée d’un fournisseur"),
    "provider-and-recovery-loss": ("Provider and recovery loss", "Perte du fournisseur et de la relève"),
    "crypto-trust-hold": ("Cryptographic trust hold", "Suspension de la confiance cryptographique"),
    "founder-access-loss": ("Founder access loss", "Perte d’accès du Fondateur"),
    "custody-and-mandate-loss": ("Custody and mandate loss", "Perte de garde et de mandat"),
    "publisher-loss": ("Publisher loss", "Perte de l’instance de publication"),
    "ai-provider-withdrawal": ("AI provider withdrawal", "Retrait du fournisseur d’IA"),
    "no-fees-or-conversion": ("No fees or conversion", "Absence de frais et de conversion"),
    "productive-revenue-loss-and-cost-rise": ("Revenue loss and cost increase", "Perte de revenus et hausse des coûts"),
    "concentrated-revenue-and-validator-departure": ("Revenue concentration and validator departure",
                                                       "Concentration des revenus et départ d’un validateur"),
    "reserve-depletion-and-combined-disruption": ("Reserve depletion and combined disruption",
                                                   "Épuisement des réserves et perturbation combinée"),
}


def _table(heading, rows):
    headers = "".join(f'<th scope="col">{escape(value)}</th>' for value in heading)
    body = []
    for name, *values in rows:
        cells = "".join(f"<td>{escape(str(value))}</td>" for value in values)
        body.append(f'<tr><th scope="row">{escape(name)}</th>{cells}</tr>')
    return f"<table><thead><tr>{headers}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def render_resilience(register, report, lang):
    labels = LABELS[lang]
    locale = 0 if lang == "en" else 1

    def label(value, names):
        return names.get(value, (value, value))[locale]

    unknown = "".join(f'<dt>{labels[key]}</dt><dd>{labels["unavailable"]}</dd>'
                      for key in ("health", "recovery", "custody", "funding", "incidents", "risk"))
    critical = []
    for key in report["genesis_findings"]:
        service = register["services"][key]
        critical.append((label(key, SERVICES), label(service["owner"], OWNERS),
                         label(key, GENESIS_EVIDENCE)))
    stress = []
    for key, row in report["scenarios"].items():
        suspended = ", ".join(label(name, SERVICES) for name, outcome in row["services"].items()
                              if outcome["mode"] == "safely-suspended")
        runway = row["funding"]["full_months_covered"]
        dollars, cents = divmod(row["funding"]["immediate_shortfall_cad_cents"], 100)
        separator = "." if lang == "en" else ","
        stress.append((label(key, SCENARIOS), suspended or labels["none"],
                       labels["zero-draw"] if runway is None else runway, f"{dollars}{separator}{cents:02d}"))
    genesis = _table([labels[key] for key in ("service", "owner", "action")], critical)
    scenarios = _table([labels[key] for key in ("scenario", "suspended", "runway", "shortfall")], stress)
    return f"""
    <section aria-labelledby="resilience-title">
      <h2 id="resilience-title">{labels["title"]}</h2>
      <p>{labels["scope"]}</p>
      <dl>{unknown}</dl>
      <h3>{labels["genesis"]}</h3>
      {genesis}
      <details><summary>{labels["scenarios"]}</summary>{scenarios}</details>
      <dl><dt>{labels["register"]}</dt><dd>{escape(report["register_pin"])}</dd></dl>
    </section>"""
