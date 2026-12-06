"""Run the productive study, evaluate a proposed cash path or build the offline Foundry."""

from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
from html import escape
from importlib.resources import files
from pathlib import Path

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded

from .construction import Project
from .productive_study import compare, confirm, freeze


COPY = {
    "en": {
        "heading": "Can a shared project fund itself?",
        "intro": "Test whether signed purchase terms would cover construction and every bill when it comes due.",
        "scope": "Hypothetical USD models. Native TEST records have no financial value. This page works offline.",
        "calculator": "Try the four-buyer model", "buyers": "Buyers", "setup": "Shared setup cost (USD)",
        "capital": "Available working cash (USD)", "charge": "Route cost per delivery (USD)",
        "chance": "Qualification probability (%)", "staged": "Buyers pay each earned invoice before the next delivery",
        "terms": "Each modeled buyer pays 300,000 USD after acceptance. Delivery costs 75,000 USD per buyer before route costs.",
        "calculate": "Check cash and margin", "expected": "Expected contribution", "funding": "Minimum working cash",
        "gap": "Funding gap", "fits": "Fits the modeled funding and margin tests",
        "decline": "Decline under these assumptions", "cases": "Tested cases", "case": "Case", "assessment": "Result",
        "modeled": "Viable in the model", "declined": "Abstain", "unchosen": "None eligible",
        "download": "Download the complete evidence (JSON)", "language": "Français", "links": "Evidence and source",
        "jobs": "Signed native TEST Job history", "restore": "Keyless recovery receipt", "source": "Implementation mandate",
        "comparator": "An exhaustive conventional optimizer tied both qualified plans and declined the same five cases.",
        "names": ["Profitable estimate with an unfunded interval", "Earned invoices fund the next delivery", "Customer deposits stay restricted",
                  "Different buyers, partial acceptance and support costs", "Shared-use rights unavailable", "Dispute cash exceeds available funding",
                  "A buyer declines at the proposed price"],
    },
    "fr": {
        "heading": "Un projet mutualisé peut-il se financer?",
        "intro": "Vérifiez si les engagements d’achat couvriraient la construction et chaque paiement à son échéance.",
        "scope": "Modèles hypothétiques en dollars américains. Les unités TEST n’ont aucune valeur financière. Cette page fonctionne hors ligne.",
        "calculator": "Essayez le modèle à quatre acheteurs", "buyers": "Acheteurs", "setup": "Coût de mise en place commun (USD)",
        "capital": "Trésorerie disponible (USD)", "charge": "Coût de coordination par livraison (USD)",
        "chance": "Probabilité de qualification (%)", "staged": "Chaque facture acquise est encaissée avant la livraison suivante",
        "terms": "Chaque acheteur fictif paie 300 000 USD après acceptation. La livraison coûte 75 000 USD par acheteur, avant les frais de coordination.",
        "calculate": "Vérifier la trésorerie et la marge", "expected": "Contribution attendue", "funding": "Trésorerie minimale",
        "gap": "Fonds manquants", "fits": "Le financement et la marge satisfont les critères du modèle",
        "decline": "Renoncer selon ces hypothèses", "cases": "Scénarios vérifiés", "case": "Scénario", "assessment": "Résultat",
        "modeled": "Viable dans le modèle", "declined": "Renoncer", "unchosen": "Aucun plan admissible",
        "download": "Télécharger le dossier de preuves (JSON)", "language": "English", "links": "Preuves et sources",
        "jobs": "Historique signé des contrats de service TEST", "restore": "Reçu de restauration sans clés", "source": "Mandat de mise en œuvre",
        "comparator": "Un optimiseur conventionnel exhaustif a trouvé les deux mêmes plans viables et a écarté les cinq mêmes scénarios.",
        "names": ["Marge positive et manque temporaire de trésorerie", "Les factures encaissées financent la livraison suivante", "Les dépôts des clients restent sous séquestre",
                  "Acheteurs différents, acceptation partielle et soutien", "Droits d’utilisation commune indisponibles", "Le litige dépasse la trésorerie disponible",
                  "Un acheteur refuse au prix proposé"],
    },
}


STYLE = """
:root{color-scheme:dark;font-family:system-ui,sans-serif;background:#111325;color:#f5f1e8;line-height:1.55}
*{box-sizing:border-box}body{max-width:66rem;margin:auto;padding:clamp(1rem,3vw,2.5rem)}
a{color:#ffda90}header,nav{display:flex;gap:1rem 1.5rem;flex-wrap:wrap;align-items:center;justify-content:space-between}
header{border-bottom:1px solid #555574;padding-bottom:.75rem}section{margin:1.7rem 0;padding:clamp(1rem,3vw,1.75rem);border:1px solid #555574;border-radius:1rem;background:#1c1e34}
h1{font:500 clamp(2rem,5vw,3rem)/1.1 Georgia,serif;margin:1.5rem 0 .8rem}h2{margin:0 0 .65rem;font-size:1.25rem}
p{margin:.45rem 0 .85rem}.scope{color:#dbd7ef}.fields,dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,12rem),1fr));gap:.7rem 1rem}
label{display:block}input:not([type=checkbox]){display:block;width:100%;font:inherit;background:#111325;color:#fff;border:1px solid #8181aa;border-radius:.4rem;padding:.5rem .7rem}
input[type=checkbox]{accent-color:#ffda90;margin:.3rem .55rem 0 0;width:1.15rem;height:1.15rem;flex:none}.check{display:flex;align-items:start;margin:1rem 0}
button{font:inherit;font-weight:650;padding:.6rem 1rem;background:#ffda90;color:#151322;border:0;border-radius:.45rem;cursor:pointer}
:focus-visible{outline:3px solid #bfc6ff;outline-offset:3px}dt{color:#dbd7ef}dd{margin:0;color:#ffda90;font-weight:650;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;text-align:start}th,td{padding:.6rem .4rem;border-bottom:1px solid #555574;overflow-wrap:anywhere}th{text-align:start}td:last-child{white-space:nowrap}
@media(max-width:31rem){td:last-child{white-space:normal}header{gap:.35rem 1.5rem}}
"""


def render(report, language):
    copy = COPY[language]
    other = "en" if language == "fr" else "fr"

    def money(value):
        if value is None:
            return copy["unchosen"]
        if type(value) is int:
            digits = f"{value:,}".replace(",", "\u202f") if language == "fr" else f"{value:,}"
            return f"{digits} USD"
        return f"{value} USD"

    def field(name, label, initial, maximum, minimum=0):
        return (f'<label for="{name}">{copy[label]}<input type="number" id="{name}" name="{name}" value="{initial}" '
                f'min="{minimum}" max="{maximum}" step="1" required></label>')

    fields = "".join((field("buyers", "buyers", 4, 8, 1), field("core", "setup", 600_000, 10**9),
                      field("capital", "capital", 900_000, 10**9), field("route", "charge", 0, 10**9),
                      field("success", "chance", 80, 100, 1)))
    rows = []
    for label, result in zip(copy["names"], report["confirmation"].values(), strict=True):
        chosen = result["construction"]["selected"]
        status = copy["modeled"] if chosen else copy["declined"]
        value = money(chosen["required_prefunding"] if chosen else None)
        rows.append(f"<tr><th scope='row'>{label}</th><td>{status}</td><td>{value}</td></tr>")
    script = files(__package__).joinpath("productive_foundry.js").read_text(encoding="utf-8")
    script_pin = b64encode(sha256(script.encode("utf-8")).digest()).decode("ascii")
    export = b64encode(canonical(report)).decode("ascii")
    return f"""<!doctype html>
<html lang="{language}">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{script_pin}'; base-uri 'none'; form-action 'none'">
<title>TOKENOGENESIS Ω · {copy['heading']}</title><style>{STYLE}</style>
</head>
<body>
<header><strong>TOKENOGENESIS Ω</strong><a href="foundry-{other}.html" lang="{other}">{copy['language']}</a></header>
<main><h1>{copy['heading']}</h1><p>{copy['intro']}</p><p class="scope">{copy['scope']}</p>
<section aria-labelledby="calculator"><h2 id="calculator">{copy['calculator']}</h2><p>{copy['terms']}</p>
<form id="construction" data-fits="{escape(copy['fits'])}" data-decline="{escape(copy['decline'])}">
<div class="fields">{fields}</div><label class="check"><input type="checkbox" name="staged">{copy['staged']}</label>
<button type="submit">{copy['calculate']}</button></form>
<div aria-live="polite"><dl><div><dt>{copy['expected']}</dt><dd id="expected">{money(120_000)}</dd></div>
<div><dt>{copy['funding']}</dt><dd id="funding">{money(900_000)}</dd></div>
<div><dt>{copy['gap']}</dt><dd id="gap">{money(0)}</dd></div></dl>
<p id="check">{copy['fits']}</p></div></section>
<section aria-labelledby="cases"><h2 id="cases">{copy['cases']}</h2><p>{copy['comparator']}</p>
<table><thead><tr><th scope="col">{copy['case']}</th><th scope="col">{copy['assessment']}</th>
<th scope="col">{copy['funding']}</th></tr></thead><tbody>{''.join(rows)}</tbody></table></section>
</main><nav aria-label="{copy['links']}">
<a download="tokenogenesis-productive-r2.json" href="data:application/json;base64,{export}">{copy['download']}</a>
<a href="native/jobs.json">{copy['jobs']}</a><a href="receipts/keyless-recovery.json">{copy['restore']}</a>
<a href="https://github.com/MontrealAI/CRYPTOGENESIS/issues/87">{copy['source']}</a></nav>
<script>{script}</script></body></html>"""


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("freeze")
    sub.add_parser("report").add_argument("--freeze", type=Path, required=True)
    foundry = sub.add_parser("foundry")
    foundry.add_argument("--freeze", type=Path, required=True)
    foundry.add_argument("--lang", choices=tuple(COPY), default="en")
    sub.add_parser("evaluate").add_argument("project", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "freeze":
            result = freeze()
        elif args.action == "evaluate":
            project = Project.read(loads(read_bounded(args.project, 128 * 1024)))
            result = compare(project)
        else:
            result = confirm(loads(read_bounded(args.freeze, 128 * 1024)))
            if args.action == "foundry":
                print(render(result, args.lang))
                return
        print(canonical(result).decode("ascii"))
    except ValueError as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
