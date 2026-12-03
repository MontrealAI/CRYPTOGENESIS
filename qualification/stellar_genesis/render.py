"""Build the two offline scenario workbenches using Pandoc for the accompanying guide."""

import json
import subprocess
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs/stellar-genesis"
PARAMETERS = [
    ("participant_count", "Participants", "Participants"),
    ("active_percent", "Active participants (%)", "Participants actifs (%)"),
    (
        "events_per_active_participant_day",
        "Events per active participant per day",
        "Opérations par participant actif et par jour",
    ),
    (
        "cross_domain_percent",
        "Cross-domain operations (%)",
        "Opérations interdomaines (%)",
    ),
    (
        "wire_bytes_per_cross_round",
        "Bytes per request and acknowledgment",
        "Octets par demande et accusé",
    ),
    ("link_megabit_per_second", "Link capacity (Mbit/s)", "Débit de liaison (Mbit/s)"),
    ("contact_percent", "Contact time (%)", "Temps de contact (%)"),
    ("path_distance", "Link distance", "Longueur du trajet"),
    ("outage_hours", "Outage (hours)", "Interruption (heures)"),
]


def page(lang, data):
    fr = lang == "fr"
    t = lambda en, ff: ff if fr else en
    other = "en" if fr else "fr"
    title = t(
        "Civilization-scale capacity model",
        "Modèle de capacité aux échelles de civilisation",
    )

    def field(name, en, french):
        return (
            "<label>"
            + t(en, french)
            + '<input inputmode="decimal" autocomplete="off" name="'
            + name
            + '"></label>'
        )

    def options(values):
        return "".join(
            '<option value="' + escape(key) + '">' + escape(label) + "</option>"
            for key, label in values
        )

    def metric(id, a, b):
        return "<div><dt>" + t(a, b) + '</dt><dd id="' + id + '">—</dd></div>'

    guide = DOCS / ("ARCHITECTURE-" + lang.upper() + ".md")
    body = subprocess.check_output(
        ["pandoc", "--from=gfm", "--to=html5", "--wrap=none", str(guide)], text=True
    )
    body = (
        body.replace(
            "ARCHITECTURE-" + other.upper() + ".md",
            "model-" + other + ".html#architecture",
        )
        .replace("<table", '<div class="tablewrap"><table')
        .replace("</table>", "</table></div>")
    )
    cases = json.dumps(
        data["workloads"], ensure_ascii=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    intro = t(
        "Adjust the economic workload and communication link, then explore the energy assumptions separately. The presets are constructed stress scenarios. The downloadable results retain exact arithmetic.",
        "Modifier la charge économique et la liaison, puis explorer séparément les hypothèses énergétiques. Les préréglages sont des scénarios de contrainte. Les résultats téléchargeables conservent le calcul exact.",
    )
    presets = (
        "<label>"
        + t("Developmental horizon", "Horizon")
        + '<select name="horizon">'
        + options([(x["horizon"], x["horizon"]) for x in data["workloads"][::2]])
        + "</select></label><label>"
        + t("Workload case", "Charge")
        + '<select name="preset">'
        + options(
            [
                ("lower_workload", t("Lower workload", "Charge basse")),
                ("higher_workload", t("Higher workload", "Charge haute")),
            ]
        )
        + '</select></label><button type="button" id="restore">'
        + t("Restore preset inputs", "Rétablir les valeurs")
        + "</button>"
    )
    fields = (
        "".join(field(*x) for x in PARAMETERS)
        + "<label>"
        + t("Distance unit", "Unité de distance")
        + '<select name="distance_unit">'
        + options(
            [("km", "km"), ("au", "au"), ("ly", t("light-years", "années-lumière"))]
        )
        + "</select></label>"
    )
    m = "".join(
        metric(*x)
        for x in [
            ("demand", "System demand", "Demande du système"),
            ("flight", "Round-trip floor", "Aller-retour minimal"),
            ("load", "Arrival / mean link service", "Arrivées / capacité moyenne"),
            ("queue", "Whole-round outage buffer", "Tampon en échanges entiers"),
            ("drain", "Nominal catch-up time", "Rattrapage nominal"),
        ]
    )
    thermal = (
        "<label>"
        + t(
            "Captured fraction of one nominal star",
            "Fraction captée d’une étoile nominale",
        )
        + ' <output id="fraction-value"></output><input id="fraction" type="range" min="-12" max="0" step="1" value="-6"></label><label>'
        + t("Radiator temperature", "Température du radiateur")
        + '<select id="temperature">'
        + options([("300", "300 K"), ("600", "600 K")])
        + "</select></label>"
    )
    return f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'"><link rel="stylesheet" href="model-theme.css"><title>{title} · SOVEREIGN Ω</title></head><body><a class="skip" href="#scenario-section">{t("Skip to scenarios", "Aller aux scénarios")}</a><header><div class="wrap"><div class="brand">SOVEREIGN Ω · STELLAR GENESIS</div><h1>{title}</h1><nav><a href="model-{other}.html" lang="{other}">{t("Français", "English")}</a><a href="#scenario-section">{t("Workload", "Charge")}</a><a href="#energy">{t("Energy", "Énergie")}</a><a href="#architecture">{t("Architecture and evidence", "Architecture et preuves")}</a><a href="scenario-results.csv">CSV</a><a href="scenario-results.json">JSON</a></nav></div></header><main><p class="lead">{intro}</p><section id="scenario-section"><h2>{t("Inter-domain operation", "Exploitation interdomaines")}</h2><form id="scenario"><div class="presets">{presets}</div><div class="grid">{fields}</div></form><p class="warn" id="message" role="status"></p><dl class="cards" aria-live="polite">{m}</dl><p class="small">{t("The round-trip floor includes propagation and serialization. Nominal recovery uses continuing steady ingress. A real contact plan, verification, queue policy and node availability determine actual settlement time.", "La borne aller-retour comprend la propagation et la transmission des octets. Le rattrapage suppose des arrivées continues et régulières. Le calendrier réel des contacts, la vérification, la file et la disponibilité des nœuds déterminent le délai de règlement.")}</p></section><section id="energy"><h2>{t("Energy and thermal load", "Énergie et charge thermique")}</h2><div class="grid">{thermal}</div><dl class="cards" aria-live="polite">{metric("watts", "Delivered power at 30% efficiency", "Puissance livrée à un rendement de 30 %")}{metric("area", "Effective radiating area", "Surface rayonnante effective")}</dl><p class="small">{t("This sensitivity holds the 0.9 emissivity and 3 K background fixed. The workload inputs are independent.", "Cette sensibilité conserve une émissivité de 0,9 et un fond à 3 K. Les hypothèses de charge restent indépendantes.")}</p></section><article id="architecture">{body}</article></main><script id="cases" type="application/json">{cases}</script><script src="model-ui.js" defer></script></body></html>'''


if __name__ == "__main__":
    result = json.loads((DOCS / "scenario-results.json").read_bytes())
    for lang in ("en", "fr"):
        (DOCS / f"model-{lang}.html").write_text(page(lang, result), encoding="utf-8")
