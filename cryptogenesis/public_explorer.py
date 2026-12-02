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
from .sdk import native_supply
from .submission import transaction_id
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


def _sealed_history(genesis_path, seals, pin, record):
    from qualification.native_history import NativeHistory, seal_reader
    from qualification.unified_network import verify_certified
    from .wallet import read_json

    history = NativeHistory(read_json(genesis_path), pin["chain_id"], seal_reader(seals))
    ledger = history.ledger
    record(ledger, None)
    for height in range(1, pin["height"] + 1):
        seal = history.read_seal(height)
        ledger = verify_certified(ledger, seal)
        record(ledger, seal["native_block"])
    if ledger.tip != pin["block_id"]:
        raise ValueError("native seals differ from the retained witness checkpoint")
    return ledger


def snapshot(archive_path, state, *, now, seals=None):
    pin = history_renewal.retained_checkpoint(state, at_unix=now)
    events = []
    retirements = []
    previous = {}
    previous_supply = None
    paid_fees = 0
    def record(ledger, block):
        nonlocal previous, previous_supply, paid_fees
        state = ledger.state
        balances = {name: item["balance"] for name, item in state["accounts"].items()}
        supply = native_supply(ledger)["total"]
        if block is None:
            previous, previous_supply = balances, supply
            return
        for tx in block["body"]["transactions"]:
            body = tx["body"]
            payload = body["payload"]
            identity = transaction_id(tx)
            fee = payload.get("fee", 0)
            paid_fees += fee
            payer = payload.get("fee_sponsor", {}).get("account", body["actor"])
            event = {"height": ledger.height, "block_id": ledger.tip, "id": identity, "kind": body["kind"],
                     "actor": body["actor"], "fee": str(fee), "fee_payer": payer}
            if body["kind"] == "compute":
                receipt = state["compute"]["receipts"].get(identity)
                event["action"] = payload["action"]
                if receipt:
                    event["execution"] = receipt["status"]
            for key in ("family", "algorithm", "validator", "to", "amount"):
                if key in payload:
                    event[key] = str(payload[key]) if key == "amount" else payload[key]
            events.append(event)
            if body["kind"] == "retire_family":
                retirements.append({"height": ledger.height, "family": payload["family"],
                                    "prior_accounts": len(previous), "retained_accounts": len(previous.keys() & balances.keys()),
                                    "unchanged_balances": sum(balances.get(name) == value for name, value in previous.items()),
                                    "supply_before": previous_supply, "supply_after": supply})
        previous, previous_supply = balances, supply

    if seals is None:
        ledger = archive.verify_archive(archive_path, checkpoint=pin, expected_tip=pin["block_id"], observe_state=record)
    else:
        ledger = _sealed_history(archive_path, seals, pin, record)
    if ledger.height != pin["height"]:
        raise ValueError("the public snapshot must end at the protected witness checkpoint")
    state = ledger.state
    accounts = state["accounts"]
    breakdown = native_supply(ledger)
    return {"schema": "cryptogenesis.public-explorer.v1", "network": ledger.genesis["name"],
            "native_asset": ledger.genesis.get("native_asset"), "retirements": retirements,
            "verified_at": datetime.fromtimestamp(now, timezone.utc).isoformat(),
            "chain_id": ledger.chain_id, "tip": ledger.tip, "height": ledger.height,
            "validator_count": ledger.validator_count, "quorum": ledger.quorum,
            "supply": breakdown["total"], "supply_buckets_base_units": breakdown, "fees_paid_base_units": str(paid_fees),
            "state_root": ledger.state_commitment(), "profile": "financial" if "financial_authority" in ledger.genesis else "valueless",
            "verification": "witnessed-native-round-seals" if seals is not None else "witnessed-block-certificates",
            "validator_payees": state.get("validator_payees", {}),
            "application": _application(state, ledger.height, ledger.compute_config() or {}),
            "active_algorithms": list(ledger.active_algorithms), "retired_families": ledger.state["retired_families"],
            "accounts": [{"id": name, "balance": str(record["balance"]), "policy_version": record["policy"]["version"]}
                         for name, record in sorted(accounts.items())], "events": events,
            "resilience": resilience(ledger, accounts)}


def _application(state, height, profile):
    if "compute" not in state:
        return None
    from sovereign_compute import assets, omega_assets, omega_protocol, open_collections

    compute = state["compute"]
    owners = {record["compute_id"]: name for name, record in state["accounts"].items()}
    contracts = []
    for identity, item in sorted(compute["contracts"].items()):
        row = {"id": identity, "code": item["code"], "epoch": str(item["epoch"]),
               "native_balance": str(item["balance"]), "deployer": owners[item["owner"]], "kind": "contract"}
        commitment = omega_protocol.descriptor(item["module"])
        if commitment and profile.get("omega_assets") == omega_protocol.PROFILE and item["epoch"] == 1:
            view = omega_assets._view(item, height)
            row.update(kind="omega-asset", metadata=commitment, owner=owners[view["owner_id"]], retired=view["retired"])
            principals = sorted((key - 34) // 4 for word in item["words"]
                                if (key := int(word)) >= 38 and (key - 34) % 4 == 0 and (key - 34) // 4 in owners)
            row["licences"] = []
            for principal in principals:
                terms = omega_assets._view(item, height, principal)["principal"]
                if terms["licence_active"]:
                    row["licences"].append({"holder": owners[principal], "rights": terms["licence"]["rights"],
                                           "expires": str(terms["licence"]["expires"])})
        else:
            catalogue = open_collections.catalogue_descriptor(item)
            if catalogue:
                row.update(kind="open-collection-v2", catalogue=catalogue)
            elif item["code"] == assets.CODE and item["epoch"] == 1:
                row["kind"] = "multi-asset"
        if row["kind"] in ("multi-asset", "open-collection-v2"):
            balances = {}
            for slot, quantity in item["words"].items():
                number, holder = divmod(int(slot) - 4096, 65536)
                if quantity and 1 <= number <= 1024 and holder in owners:
                    balances.setdefault(number, {})[owners[holder]] = str(quantity)
            row["items"] = [{"id": str(number), "kind": assets.KINDS[item["words"][str(1024 + number)]],
                             "cap": str(item["words"][str(number)]), "issued": str(item["words"].get(str(3072 + number), 0)),
                             "outstanding": str(item["words"].get(str(2048 + number), 0)), "holders": balances.get(number, {})}
                            for number in sorted(int(key) for key in item["words"] if 1 <= int(key) <= 1024)]
        contracts.append(row)
    jobs = [{"id": name, "sponsor": job["sponsor"], "worker": job["worker"], "escrow": str(job["escrow"]),
             "amount": str(job["amount"]), "status": job["status"]} for name, job in sorted(compute["jobs"].items())]
    return {"contracts": contracts, "jobs": jobs}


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
    if data.get("profile") == "financial":
        units = "Native base units" if language == "en" else "Unités de base natives"
    metrics = "".join(f'<div class="metric"><b>{e(data[key])}</b>{label}</div>' for label, key in
                      ((height, "height"), (validators, "validator_count"), (quorum, "quorum"), (units, "supply")))
    accounts = table((account, balance, version), ((a["id"], a["balance"], a["policy_version"]) for a in data["accounts"]))
    monetary_panel = ""
    buckets = data.get("supply_buckets_base_units")
    if buckets:
        labels = (("Native units by custody", "Account balances", "Contract balances", "Job escrow", "Network fees paid")
                  if language == "en" else ("Répartition des unités natives", "Soldes des comptes", "Soldes des contrats",
                                            "Séquestre des travaux", "Frais du réseau payés"))
        monetary_panel = f"<h2>{labels[0]}</h2>" + table(labels[1:], [
            (buckets["accounts"], buckets["contracts"], buckets["job_escrow"], data["fees_paid_base_units"])])
    application_panel = ""
    if data.get("application"):
        apps = data["application"]
        labels = (("Contracts", "Kind", "Deployer", "Native balance", "Escrow", "Status", "Sponsor", "Amount locked")
                  if language == "en" else ("Contrats", "Type", "Déployeur", "Solde natif", "Séquestres", "État", "Parrain", "Montant bloqué"))
        application_panel = f"<h2>{labels[0]}</h2>" + table(("ID", *labels[1:4]), (
            (r["id"], r["kind"], r["deployer"], r["native_balance"]) for r in apps["contracts"]))
        nouns = (("Collection items", "Collection", "Item", "Class", "Outstanding", "Holdings", "Operating licences",
                  "Asset", "Holder", "Rights", "Expiry height") if language == "en" else (
                  "Éléments des collections", "Collection", "Élément", "Type", "En circulation", "Soldes",
                  "Licences d’exploitation", "Actif", "Titulaire", "Droits", "Hauteur d’expiration"))
        collections = [(r["id"], item["id"], item["kind"], item["outstanding"],
                        ", ".join(f"{name} ({amount})" for name, amount in sorted(item["holders"].items())))
                       for r in apps["contracts"] for item in r.get("items", [])]
        if collections:
            application_panel += f"<h2>{nouns[0]}</h2>" + table(nouns[1:6], collections)
        licences = [(r["id"], item["holder"], ", ".join(item["rights"]), item["expires"])
                    for r in apps["contracts"] for item in r.get("licences", [])]
        if licences:
            application_panel += f"<h2>{nouns[6]}</h2>" + table(nouns[7:], licences)
        application_panel += f"<h2>{labels[4]}</h2>" + table(("ID", *labels[5:]), (
            (r["id"], r["status"], r["sponsor"], r["escrow"]) for r in apps["jobs"]))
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
        if "action" in tx:
            detail.extend([tx["action"], tx.get("execution", "")])
        if "fee" in tx:
            detail.append(("fee" if language == "en" else "frais") + f' {tx["fee"]} ({tx["fee_payer"]})')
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
{monetary_panel}{application_panel}{resilience_panel}{milestones}<h2>{ownership}</h2>{accounts}<h2>{chain}</h2>{events}
<h2>{evidence}</h2><p>{active} · {e(", ".join(data["active_algorithms"]))}</p>
<p>{retired} · {e(", ".join(data["retired_families"]) or none)}</p>
<p>{genesis}<br><code>{e(data['chain_id'])}</code></p><p>{tip}<br><code>{e(data['tip'])}</code></p>
<p><a href="snapshot.json" download>{download}</a></p></main></html>"""


def publish(archive_path, state, destination, *, now=None, seals=None):
    data = snapshot(archive_path, state, now=int(time.time()) if now is None else now, seals=seals)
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
    parser.add_argument("archive", type=Path, help="certified archive, or genesis JSON when using --seals")
    parser.add_argument("--seals", type=Path, help="replay numbered native round certificates through the witnessed head")
    parser.add_argument("--trust-state", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    data = publish(args.archive, args.trust_state, args.output, seals=args.seals)
    print(f"Published witnessed height {data['height']} in {args.output}")


if __name__ == "__main__":
    main()
