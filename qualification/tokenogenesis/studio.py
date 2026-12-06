"""Build an accessible offline report from the verified exact simulation results."""

from html import escape
import json


TEXT = {
    "en": {"scope": "Local simulation. All credits are valueless and the report uses no wallet.",
           "scenarios": "Confirmation cases", "defer": "No viable offer", "case": "Scenario", "budget": "Funding",
           "family": "Mechanism", "status": "Result", "reservation": "Maximum exposure",
           "download": "Download exact JSON", "rule": "Open a scenario to compare the evaluated offers.",
           "labels": ("RC.12 fee share", "Uniform proof bonus", "Role-specific proof bonus", "Retainer and proof",
                      "Conventional service")},
    "fr": {"scope": "Simulation locale. Tous les crédits sont sans valeur et le rapport n’utilise aucun portefeuille.",
           "scenarios": "Cas de confirmation", "defer": "Aucune offre viable", "case": "Scénario", "budget": "Financement",
           "family": "Mécanisme", "status": "Résultat", "reservation": "Engagement maximal",
           "download": "Télécharger le JSON exact", "rule": "Ouvrez un scénario pour comparer les offres évaluées.",
           "labels": ("Partage des frais RC.12", "Prime uniforme sur preuve", "Prime par rôle sur preuve", "Forfait et preuve",
                      "Service conventionnel")},
}


def render(results, language):
    terms = TEXT[language]
    cases = []
    for case in results["scenarios"]:
        lines = []
        for label, row in zip(terms["labels"], case["alternatives"], strict=True):
            result = escape(row["status"])
            maximum = escape(str(row.get("max_expense", "—")))
            lines.append(f'<tr><th scope="row">{escape(label)}</th><td>{result}</td><td>{maximum}</td></tr>')
        summary = f'<b>{escape(case["scenario"])}</b><span>{terms["budget"]} {case["budget"]}</span>'
        table = (f'<table><thead><tr><th scope="col">{terms["family"]}</th><th scope="col">{terms["status"]}</th>'
                 f'<th scope="col">{terms["reservation"]}</th></tr></thead><tbody>{"".join(lines)}</tbody></table>')
        cases.append(f'<details><summary>{summary}</summary>{table}</details>')
    payload = json.dumps(results, ensure_ascii=False, sort_keys=True, indent=2).replace("<", "\\u003c")
    return f'''<!doctype html>
<html lang="{language}">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TOKENOGENESIS Ω Studio</title>
<style>
:root {{ color-scheme: light; --ink:#221b3e; --border:#d9d4e8; --accent:#513c81; font: 1rem/1.55 system-ui; }}
body {{ margin:0; background:#f7f5fc; color:var(--ink); }}
main {{ margin:auto; max-width:58rem; padding:clamp(1.3rem,5vw,4rem); }}
h1 {{ font-size:clamp(2rem,6vw,3.4rem); line-height:1.08; letter-spacing:-.04em; }}
button {{ font:inherit; padding:.55rem .9rem; color:#fff; background:var(--accent); border:0; border-radius:.3rem; }}
details {{ background:#fff; border:1px solid var(--border); border-radius:.4rem; margin:.6rem 0; }}
summary {{ cursor:pointer; padding:.8rem 1rem; }} summary span {{ margin-inline-start:1em; color:#503f70; }}
table {{ width:100%; border-collapse:collapse; }} td, th {{ text-align:start; padding:.4rem .7rem; border-top:1px solid var(--border); }}
:focus-visible {{ outline:3px solid #805bc0; outline-offset:3px; }}
</style>
<main><h1>TOKENOGENESIS Ω Studio</h1><p>{terms['scope']}</p>
<p><strong>{results['case_count']}</strong> {terms['scenarios']} · <strong>{results['decline_count']}</strong> {terms['defer'].lower()}</p>
<button type="button" id="export">{terms['download']}</button><p>{terms['rule']}</p>
{''.join(cases)}</main>
<script type="application/json" id="report">{payload}</script>
<script>
document.querySelector('#export').addEventListener('click', () => {{
  const url = URL.createObjectURL(new Blob([document.querySelector('#report').textContent], {{type:'application/json'}}));
  const link = document.createElement('a');
  link.href = url; link.download = 'tokenogenesis-confirmation.json'; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}});
</script>
</html>'''
