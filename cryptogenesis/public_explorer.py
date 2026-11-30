"""Export a witnessed ledger to a standalone bilingual static explorer."""

import argparse
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import tempfile
import time

from . import archive, history_renewal
from .threat_graph import INCIDENTS, ThreatGraph

LABELS = {
    "en": ("Certified ledger", "Historical snapshot", "Height", "Validators", "Quorum", "Valueless units",
           "Ownership", "Account", "Balance", "Policy version", "Certified history", "Block", "Action",
           "Details", "Admissible algorithms", "Retired families", "None", "Verified at", "Evidence",
           "Genesis commitment", "Certified head", "Snapshot data", "French"),
    "fr": ("Registre certifié", "Instantané historique", "Hauteur", "Validateurs", "Quorum", "Unités sans valeur",
           "Propriété", "Compte", "Solde", "Version de politique", "Historique certifié", "Bloc", "Opération",
           "Détails", "Algorithmes admissibles", "Familles retirées", "Aucune", "Vérifié le", "Preuves",
           "Engagement de genèse", "Dernier bloc certifié", "Données de l’instantané", "English"),
}
ACTIONS = {
    "transfer": ("Transfer", "Transfert"), "register": ("Registration", "Inscription"),
    "rotate": ("Account key rotation", "Rotation des clés du compte"),
    "rotate_validator": ("Validator key rotation", "Rotation des clés du validateur"),
    "retire_family": ("Family retirement", "Retrait d’une famille"),
    "admit_reserve": ("Reserve admission", "Admission d’une réserve"),
    "clear_recovery": ("Remove recovery keys", "Retrait des clés de secours"),
    "set_recovery": ("Recovery enrollment", "Inscription de clés de secours"),
    "recover": ("Account recovery", "Récupération du compte"),
}
RESILIENCE_INCIDENTS = {
    "correlated-classical-compromise": ("Correlated classical compromise", "Compromission classique corrélée"),
    "module-lattice-compromise": ("Module-lattice signature failure", "Défaillance des signatures sur réseaux modulaires"),
    "hash-signature-compromise": ("Hash-based signature failure", "Défaillance des signatures à base de hachage"),
    "shared-signing-service-unavailable": ("Shared signing service outage", "Panne du service de signature partagé"),
}
STYLE = """
:root{color-scheme:dark;background:#140f21;color:#f9f4e9;font:17px/1.5 system-ui,sans-serif}
*{box-sizing:border-box}body{margin:0}main{max-width:1040px;margin:auto;padding:2rem 1rem 4rem}
a{color:#f4cf83}header{display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #625572;padding-bottom:.7rem}
h1,h2{font-family:Georgia,serif;line-height:1.12}h1{font-weight:normal;font-size:clamp(2.5rem,7vw,5rem);margin:.2em 0}
h2{font-size:1.65rem;margin:1.25em 0 .5em}p{margin:.45em 0}.eyebrow{color:#f4cf83;margin-top:2.8rem}
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:1rem;margin:2rem 0}
.metric{border-top:2px solid #827099;padding:.55rem 0}.metric b{display:block;font:2.1rem Georgia,serif}
table{border-collapse:collapse;width:100%;text-align:left;overflow-wrap:anywhere}th,td{padding:.5rem;border-bottom:1px solid #4a4056}
code,td{overflow-wrap:anywhere}code{font-size:.8rem;color:#d8cedf}.note{color:#d4c9da}.actions{padding-left:0;list-style:none}
.resilience{margin:2rem 0;padding:1px 1.1rem 1.1rem;border:1px solid #625572;background:#1e162c}
.resilience h2{margin-top:.75em}.resilience td:last-child{font-variant-numeric:tabular-nums}
@media(max-width:500px){main{padding:.85rem}.metrics{grid-template-columns:1fr 1fr}th,td{padding:.3rem}}
"""


def resilience(ledger, accounts):
    selected = min((name for name, entry in accounts.items() if entry["balance"]), default=min(accounts))
    graph = ThreatGraph(ledger, selected)
    rows = {}
    for name in RESILIENCE_INCIDENTS:
        result = graph.assess(INCIDENTS[name])["current"]
        rows[name] = {"ownership_bound": result["scoped_accounts_outside_ownership_bound"] == 0,
                      "available_validator_count": result["available_validator_count"]}
    return {"scope": "conditional-model-at-witnessed-checkpoint", "incidents": rows}


def snapshot(archive_path, state, *, now):
    pin = history_renewal.retained_checkpoint(state, at_unix=now)
    events = []
    retirements = []
    previous = {}
    def record(ledger, block):
        nonlocal previous
        balances = {name: item["balance"] for name, item in ledger.state["accounts"].items()}
        if block is None:
            previous = balances
            return
        for tx in block["body"]["transactions"]:
            body = tx["body"]
            payload = body["payload"]
            event = {"height": ledger.height, "kind": body["kind"], "actor": body["actor"]}
            for key in ("family", "algorithm", "validator", "to", "amount"):
                if key in payload:
                    event[key] = str(payload[key]) if key == "amount" else payload[key]
            events.append(event)
            if body["kind"] == "retire_family":
                retirements.append({"height": ledger.height, "family": payload["family"],
                                    "prior_accounts": len(previous), "retained_accounts": len(previous.keys() & balances.keys()),
                                    "unchanged_balances": sum(balances.get(name) == value for name, value in previous.items()),
                                    "supply_before": str(sum(previous.values())), "supply_after": str(sum(balances.values()))})
        previous = balances
    ledger = archive.verify_archive(archive_path, checkpoint=pin, expected_tip=pin["block_id"], observe_state=record)
    if ledger.height != pin["height"]:
        raise ValueError("the public snapshot must end at the protected witness checkpoint")
    accounts = ledger.state["accounts"]
    return {"schema": "cryptogenesis.public-explorer.v1", "network": ledger.genesis["name"],
            "native_asset": ledger.genesis.get("native_asset"), "retirements": retirements,
            "verified_at": datetime.fromtimestamp(now, timezone.utc).isoformat(),
            "chain_id": ledger.chain_id, "tip": ledger.tip, "height": ledger.height,
            "validator_count": ledger.validator_count, "quorum": ledger.quorum,
            "supply": str(sum(a["balance"] for a in accounts.values())),
            "active_algorithms": list(ledger.active_algorithms), "retired_families": ledger.state["retired_families"],
            "accounts": [{"id": name, "balance": str(record["balance"]), "policy_version": record["policy"]["version"]}
                         for name, record in sorted(accounts.items())], "events": events,
            "resilience": resilience(ledger, accounts)}


def render(data, language):
    (title, subtitle, height, validators, quorum, units, ownership, account, balance, version, chain, block,
     action, details, active, retired, none, verified, evidence, genesis, tip, download, alternate) = LABELS[language]
    def e(value):
        return escape(str(value), quote=True)
    def table(headings, rows):
        cols = "".join(f'<th scope="col">{e(s)}</th>' for s in headings)
        body = "".join("<tr>" + "".join(f"<td>{e(s)}</td>" for s in row) + "</tr>" for row in rows)
        return f"<table><thead><tr>{cols}</tr></thead><tbody>{body}</tbody></table>"
    link = "fr.html" if language == "en" else "index.html"
    metrics = "".join(f'<div class="metric"><b>{e(data[key])}</b>{label}</div>' for label, key in
                      ((height, "height"), (validators, "validator_count"), (quorum, "quorum"), (units, "supply")))
    accounts = table((account, balance, version), ((a["id"], a["balance"], a["policy_version"]) for a in data["accounts"]))
    resilience_panel = ""
    if data.get("resilience"):
        if language == "en":
            section, hypothesis, bound, signing = "Modeled resilience", "Incident", "Ownership bound", "Signing quorum"
            caption = "Uses the enrollments at this witnessed checkpoint. Availability assumes healthy transport and compatible validator locks."
            within, outside = "Within bound", "Outside bound"
        else:
            section, hypothesis, bound, signing = "Résilience modélisée", "Incident", "Préservation de la propriété", "Quorum de signature"
            caption = "Le calcul utilise les inscriptions à ce point de contrôle attesté. Il suppose un réseau fonctionnel et des verrous compatibles."
            within, outside = "Dans les limites", "Hors limites"
        incident_rows = table((hypothesis, bound, signing), (
            (RESILIENCE_INCIDENTS[name][language == "fr"], within if row["ownership_bound"] else outside,
             f'{row["available_validator_count"]} / {data["quorum"]}')
            for name, row in data["resilience"]["incidents"].items()
        ))
        resilience_panel = f'<section class="resilience"><h2>{section}</h2><p class="note">{caption}</p>{incident_rows}</section>'
    rows = []
    for tx in reversed(data["events"][-60:]):
        label = ACTIONS.get(tx["kind"], (tx["kind"], tx["kind"]))[language == "fr"]
        detail = [tx["actor"]]
        if "to" in tx:
            detail.append(f'→ {tx["to"]} ({tx["amount"]})')
        detail.extend(str(tx[k]) for k in ("validator", "family", "algorithm") if k in tx)
        rows.append((tx["height"], label, " ".join(detail)))
    events = table((block, action, details), rows)
    milestones = ""
    if data["retirements"]:
        if language == "en":
            section, family, retained, unchanged = ("Ownership through retirement", "Retired family", "Accounts preserved", "Balances unchanged")
            explanation = "Counts compare certified states immediately before and after each retirement block."
        else:
            section, family, retained, unchanged = ("Propriété après un retrait", "Famille retirée", "Comptes préservés", "Soldes inchangés")
            explanation = "Les comptes et les soldes sont comparés immédiatement avant et après chaque bloc de retrait certifié."
        milestones = f"<h2>{section}</h2><p>{explanation}</p>" + table(
            (block, family, retained, unchanged),
            ((r["height"], r["family"], f'{r["retained_accounts"]}/{r["prior_accounts"]}',
              f'{r["unchanged_balances"]}/{r["prior_accounts"]}') for r in data["retirements"]))
    return f"""<!doctype html><html lang="{language}"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; base-uri 'none'; form-action 'none'">
<title>{title} · CRYPTOGENESIS Ω</title><link rel="stylesheet" href="explorer.css"><main>
<header><b>CRYPTOGENESIS Ω</b><a href="{link}">{alternate}</a></header>
<p class="eyebrow">{subtitle}</p><h1>{title}</h1><p>{e(data['network'])}</p>
<p class="note">{verified} <time>{e(data['verified_at'])}</time></p><div class="metrics">{metrics}</div>
{resilience_panel}{milestones}<h2>{ownership}</h2>{accounts}<h2>{chain}</h2>{events}
<h2>{evidence}</h2><p>{active} · {e(", ".join(data["active_algorithms"]))}</p>
<p>{retired} · {e(", ".join(data["retired_families"]) or none)}</p>
<p>{genesis}<br><code>{e(data['chain_id'])}</code></p><p>{tip}<br><code>{e(data['tip'])}</code></p>
<p><a href="snapshot.json" download>{download}</a></p></main></html>"""


def publish(archive_path, state, destination, *, now=None):
    data = snapshot(archive_path, state, now=int(time.time()) if now is None else now)
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError("choose a new snapshot directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as stage:
        ready = Path(stage) / "site"
        ready.mkdir()
        for name, content in (("index.html", render(data, "en")), ("fr.html", render(data, "fr")),
                              ("explorer.css", STYLE), ("snapshot.json", json.dumps(data, ensure_ascii=False, indent=2))):
            (ready / name).write_text(content + "\n", encoding="utf-8")
        os.rename(ready, destination)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--trust-state", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    data = publish(args.archive, args.trust_state, args.output)
    print(f"Published witnessed height {data['height']} in {args.output}")


if __name__ == "__main__":
    main()
