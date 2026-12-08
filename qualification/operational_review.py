"""Offline English and French readback of authenticated TEST control state."""

from datetime import datetime, timezone
from html import escape

from .resilience_review import render_resilience


LABELS = {
    "en": {
        "title": "SOVEREIGN CONTINUITY Ω", "subtitle": "Authenticated TEST control journal",
        "task": "Task", "complete": "Certified completion", "assigned": "Active lease",
        "expired": "Lease expired", "waiting": "Awaiting assignment", "revision": "Journal revision",
        "epoch": "Coordinator generation", "authority": "Task and authorities", "worker": "Assigned worker",
        "workers": "Eligible workers", "coordinators": "Coordinators", "height": "Task checkpoint height",
        "completion": "Result commitment", "lease": "Lease expires", "discovery": "Certified discovery",
        "service": "Service", "kind": "Role", "domain": "Domain", "empty": "No currently valid catalog entries.",
        "catalog": "Catalog expires", "pins": "Verification anchors", "chain": "Native TEST chain",
        "checkpoint_tip": "Task checkpoint tip", "checkpoint_state": "Task checkpoint state",
        "floor": "Independently retained floor", "head": "Verified control head", "time": "Verified at",
        "journal_checkpoint": "Journal checkpoint revision", "task_id": "Task identifier",
        "operation": "Authorized capability", "verify": "Verify a native TEST checkpoint",
        "backup": "Back up and verify a native TEST checkpoint",
        "next": "Next authorized step",
        "next_complete": "Retain the verified result and prepare the next checkpoint proposal.",
        "next_assigned": "Verify the assigned checkpoint, complete the task and submit the signed result.",
        "next_waiting": "Prepare an assignment for the next eligible worker and collect quorum approval.",
        "note": "This view verifies a retained history. Current reachability, network health and backup operation require live evidence.",
    },
    "fr": {
        "title": "SOVEREIGN CONTINUITY Ω", "subtitle": "Journal de contrôle TEST authentifié",
        "task": "Tâche", "complete": "Achèvement certifié", "assigned": "Mandat actif",
        "expired": "Mandat expiré", "waiting": "En attente d’affectation", "revision": "Révision du journal",
        "epoch": "Génération de coordination", "authority": "Tâche et autorités", "worker": "Intervenant affecté",
        "workers": "Intervenants admissibles", "coordinators": "Responsables de la coordination",
        "height": "Hauteur du point de contrôle", "completion": "Empreinte du résultat", "lease": "Fin du mandat",
        "discovery": "Découverte certifiée", "service": "Service", "kind": "Rôle", "domain": "Domaine",
        "empty": "Le catalogue ne contient aucune entrée valide à cette heure.", "catalog": "Expiration du catalogue",
        "pins": "Ancrages de vérification", "chain": "Chaîne native TEST", "checkpoint_tip": "Bloc du point de contrôle",
        "checkpoint_state": "État du point de contrôle", "floor": "Ancrage conservé indépendamment",
        "head": "Tête du journal vérifiée", "time": "Heure de vérification",
        "journal_checkpoint": "Révision du point de contrôle du journal", "task_id": "Identifiant de la tâche",
        "operation": "Capacité autorisée", "verify": "Vérifier un point de contrôle natif TEST",
        "backup": "Sauvegarder et vérifier un point de contrôle natif TEST",
        "next": "Prochaine étape autorisée",
        "next_complete": "Conserver le résultat vérifié et préparer la proposition du prochain point de contrôle.",
        "next_assigned": "Vérifier le point de contrôle attribué, exécuter la tâche et soumettre le résultat signé.",
        "next_waiting": "Préparer le mandat de la prochaine personne admissible et recueillir l’approbation du quorum.",
        "note": "Cette vue vérifie l’historique conservé. La disponibilité, l’état du réseau et les sauvegardes exigent des preuves en direct.",
    },
}


def _time(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat() if timestamp else "—"


def _text(value):
    return escape(str(value)) if value is not None else "—"


def _rows(values):
    return "".join(f"<dt>{_text(name)}</dt><dd>{_text(value)}</dd>" for name, value in values)


def render(report, checkpoint, floor, now, lang, *, resilience_register=None):
    labels = LABELS[lang]
    if report["result"] is not None:
        task_state = "complete"
    elif report["worker"] is not None:
        task_state = "assigned"
    else:
        task_state = "expired" if report["lease_until"] else "waiting"

    summary = _rows(((labels["task"], labels[task_state]), (labels["epoch"], report["epoch"]),
                     (labels["revision"], report["revision"])))
    authority = [(labels["worker"], report["worker"]), (labels["lease"], _time(report["lease_until"])),
                 (labels["workers"], ", ".join(report["eligible_workers"])),
                 (labels["coordinators"], ", ".join(report["coordinators"])),
                 (labels["height"], checkpoint["height"]), (labels["completion"], report["result"])]
    anchors = [(labels["chain"], checkpoint["chain_id"]), (labels["checkpoint_tip"], checkpoint["tip"]),
               (labels["checkpoint_state"], checkpoint["state_root"]), (labels["floor"], floor),
               (labels["head"], report["head"])]
    if report.get("checkpoint_revision"):
        operation = "backup" if report["task_id"] is not None else "verify"
        next_step = "next_waiting" if task_state == "expired" else "next_" + task_state
        authority.extend([(labels["operation"], labels[operation]), (labels["task_id"], report["task_id"]),
                          (labels["next"], labels[next_step])])
        anchors.append((labels["journal_checkpoint"], report["checkpoint_revision"]))
    entries = "".join(f'<tr><th scope="row">{_text(name)}</th><td>{_text(item["kind"])}</td>'
                      f'<td>{_text(item["domain"])}</td></tr>' for name, item in sorted(report["services"].items()))
    if entries:
        catalog = (f'<table aria-labelledby="discovery"><thead><tr><th scope="col">{labels["service"]}</th>'
                   f'<th scope="col">{labels["kind"]}</th><th scope="col">{labels["domain"]}</th></tr></thead>'
                   f'<tbody>{entries}</tbody></table><dl>{_rows(((labels["catalog"], _time(report["catalog_until"])),))}</dl>')
    else:
        catalog = f'<p>{labels["empty"]}</p>'

    resilience = render_resilience(resilience_register, report["resilience"], lang) if resilience_register else ""
    return f'''<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
  <title>{labels["title"]}</title>
  <style>
    :root {{ color-scheme:dark; color:#f1f4f7; background:#101921; font:1rem/1.55 system-ui,sans-serif; }}
    * {{ box-sizing:border-box; }}
    main {{ max-width:68rem; margin:auto; padding:clamp(1rem,5vw,4rem); }}
    header {{ padding-bottom:1.2rem; border-bottom:1px solid #415866; }}
    h1,h2,p {{ margin:0 0 .6rem; }}
    h1 {{ font-size:clamp(1.85rem,5vw,3.2rem); line-height:1.12; letter-spacing:-.03em; }}
    h2,summary {{ font-size:1.15rem; font-weight:700; }}
    header p,dt,.note {{ color:#b7cad3; }}
    .accent {{ color:#a6e3d1; }}
    .summary {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:.4rem 1rem; }}
    .summary dt {{ grid-row:1; }}
    .summary dd {{ font-size:1.2rem; font-weight:650; }}
    .panels {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:.85rem; margin:1.4rem 0; }}
    section,details {{ border:1px solid #415866; border-radius:.5rem; background:#17252f; padding:1rem; }}
    dl {{ display:grid; grid-template-columns:minmax(7rem,1fr) minmax(0,1.45fr); gap:.4rem .65rem; margin:.8rem 0 0; }}
    dd {{ margin:0; overflow-wrap:anywhere; }}
    table {{ border-collapse:collapse; width:100%; overflow-wrap:anywhere; }}
    th,td {{ padding:.35rem .3rem; text-align:left; border-bottom:1px solid #415866; }}
    tbody th {{ font-weight:500; }}
    summary {{ cursor:pointer; }}
    summary:focus-visible {{ outline:2px solid #a6e3d1; outline-offset:.25rem; }}
    .note {{ margin:1rem 0 0; }}
    @media (max-width:46rem) {{ .panels {{ grid-template-columns:1fr; }} }}
    @media (max-width:25rem) {{ .summary {{ grid-template-columns:1fr; }} .summary dt {{ grid-row:auto; }} }}
  </style>
</head>
<body><main>
  <header>
    <p class="accent">{labels["subtitle"]}</p>
    <h1>{labels["title"]}</h1>
    <dl class="summary">{summary}</dl>
  </header>
  <div class="panels">
    <section aria-labelledby="authority"><h2 id="authority">{labels["authority"]}</h2><dl>{_rows(authority)}</dl></section>
    <section aria-labelledby="discovery"><h2 id="discovery">{labels["discovery"]}</h2>{catalog}</section>
  </div>
  <details><summary>{labels["pins"]}</summary><dl>{_rows(anchors)}</dl></details>
  {resilience}
  <p class="note">{labels["time"]} <time datetime="{_time(now)}">{_time(now)}</time>. {labels["note"]}</p>
</main></body>
</html>'''
