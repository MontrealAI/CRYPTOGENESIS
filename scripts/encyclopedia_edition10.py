"""Stage the illustrated tenth edition and retain both earlier publication paths."""
from hashlib import sha256
from html import escape
import json

import encyclopedia_editions as audited
import encyclopedia_reconstruction as previous

SOURCE = "docs/encyclopedia/edition10-20261231/"
TAG = "encyclopedia-omega-v8.8.8-edition10-20261231"
RELEASES = "https://github.com/MontrealAI/CRYPTOGENESIS/releases/"
RELEASE = RELEASES + "tag/" + TAG
DOWNLOAD = RELEASES + "download/" + TAG + "/"
READER = "Omega-Encyclopedia-v8.8.8-EN-FR-10.html"
COLLECTION = "Omega-Encyclopedia-v8.8.8-10-Collection.zip"
SUMS = "Omega-SHA256-10.txt"
MANIFEST = "edition10-manifest.json"
MANIFEST_PIN = "685a62463803d27dfcd194ca79828802748e9cd1b14c2c58a27db4f2a7a139d7"
READER_PIN = "fbb8ed5cb4430b5a8eb092fee13d6338b4fda7d2c5b9efc71d7b5cf4d31ec08d"
COVER_PIN = "fba8a75217917adfb6354564edf7fc65b58d04ebe15485e3b57cdebe71fda77d"
COVER = "edition10-cover.png"
SCENE = "edition10-receipt.jpg"
CSS = "edition10.css"
FONTS = ("Display.ttf", "Body.ttf", "Sans.ttf", "Label.ttf")
LICENCES = ("OFL-cormorant-garamond.txt", "OFL-ibm-plex-sans.txt", "OFL-lora.txt")
MEDIA = (COVER, SCENE, CSS, *FONTS, *LICENCES)
STATIC = ("index.html", "fr.html", READER, MANIFEST, SUMS, *MEDIA)
ROUTES = frozenset(f"{lang}/{key}" for lang in ("en", "fr")
                   for key in ("start", "H13", "N04", "plates"))
PDF = {lang: f"Omega-Encyclopedia-v8.8.8-{lang.upper()}-10.pdf" for lang in ("en", "fr")}
FILES = {
    READER: ("Offline bilingual reader", "Lecteur bilingue hors ligne"),
    PDF["en"]: ("English volume · 422 pages", "Volume anglais · 422 pages"),
    PDF["fr"]: ("French volume · 447 pages", "Volume français · 447 pages"),
    COLLECTION: ("Complete collection", "Recueil intégral"),
    "Omega-Verification-EN-FR-10.pdf": ("Verification report", "Rapport de vérification"),
    "Omega-Concordance-EN-FR-10.csv": ("Bilingual page concordance", "Concordance bilingue des pages"),
    "Omega-Lineage-10.csv": ("Lineage of the 471 controls", "Filiation des 471 contrôles"),
    "Omega-Changes-10.csv": ("Revision history", "Registre des modifications"),
    "Omega-Reconstruction-Kit-10.zip": ("Reconstruction kit", "Trousse de reconstitution"),
    "Omega-Editorial-Sources-10.zip": ("Editorial sources and artwork", "Sources éditoriales et illustrations"),
    SUMS: ("SHA-256 checksums", "Empreintes SHA-256"),
}
TITLE = ("The Civilizational Reconstruction Encyclopedia", "L’Encyclopédie de la reconstruction civilisationnelle")
EDITION = ("Illustrated edition 10", "Édition illustrée 10")
INTRO = ("Follow a TEST-Y transfer from the signed instruction to the receipt. Explore the rules, people and machines behind SOVEREIGN Ω.",
         "Suivez un virement dans les archives de TEST-Y. Découvrez ensuite les règles, les personnes et les machines qui font vivre SOVEREIGN Ω.")


def require(ok, message):
    if not ok:
        raise ValueError("Edition 10 " + message)


def checked(data, row):
    require(len(data) == row["bytes"] and sha256(data).hexdigest() == row["sha256"],
            "bytes differ for " + row["name"])
    return data


def notice(lang, prefix=""):
    i = int(lang == "fr")
    return (f'<section class="vision-card encyclopedia-entry"><p class="eyebrow">{EDITION[i]}</p>'
            f'<h2>{TITLE[i]} Ω</h2><p>{INTRO[i]}</p>'
            f'<a class="button secondary" href="{prefix}encyclopedia/{previous.route(lang)}">'
            f'{previous.label(lang)} →</a></section>')


def historical(files):
    """Rename only the two previous entrances. Keep their alternate links paired."""
    saved = dict(files)
    for lang, other in (("en", "fr"), ("fr", "en")):
        page = saved.pop(previous.route(lang))
        old = f'href="{previous.route(other)}"'.encode()
        require(page.count(old) == 2, "prior language links changed")
        saved[f"reconstruction-{lang}.html"] = page.replace(old, f'href="reconstruction-{other}.html"'.encode())
    return saved


def roster():
    old = tuple(f for ed in (audited, previous) for f in ed.STATIC if f not in ("index.html", "fr.html"))
    aliases = ("audited-en.html", "audited-fr.html", "reconstruction-en.html", "reconstruction-fr.html")
    names = old + aliases + STATIC
    require(len(names) == len(set(names)), "duplicate public filename")
    return names


def size(n, fr):
    divisor, unit = (10**6, "Mo" if fr else "MB") if n >= 10**6 else (1000, "ko" if fr else "KB")
    number = f"{n / divisor:.2f}".rstrip("0").rstrip(".")
    return (number.replace(".", ",") if fr else number) + " " + unit


def page(lang, assets):
    fr = lang == "fr"
    other = "en" if fr else "fr"
    route = previous.route
    def tr(en, french):
        return french if fr else en
    def row(name, title, base=DOWNLOAD, n=None):
        n = assets[name]["bytes"] if n is None else n
        return (f'<li><a href="{base}{name}"><span>{escape(title)}</span>'
                f'<small>{name.split(".")[-1].upper()} · {size(n, fr)} <b aria-hidden="true">↓</b></small></a></li>')
    def group(start, stop, label):
        entries = "".join(row(f, FILES[f][fr]) for f in list(FILES)[start:stop])
        return f'<div><h3>{label}</h3><ul>{entries}</ul></div>'
    catalog = (group(0, 4, tr("Read", "Lire")) + group(4, 8, tr("Compare", "Comparer"))
               + group(8, 11, tr("Reproduce", "Reproduire")))
    history = "".join(row(f, t[fr], previous.DOWNLOAD, previous.PINS[f][0])
                      for f, *t in previous.ORDER)
    receipt, rule = (433, 339) if fr else (408, 315)
    title = tr("The Civilizational<br>Reconstruction<br>Encyclopedia Ω",
               "L’Encyclopédie<br>de la reconstruction<br>civilisationnelle Ω")
    art = tr("An amethyst ginkgo leaf unfurls above a golden city rising from a book.",
             "Une feuille de ginkgo en améthyste se déploie au-dessus d’une cité d’or qui émerge d’un livre.")
    read = tr("Open the reader", "Ouvrir le lecteur")
    verify = tr("Verify your copy", "Vérifier les fichiers")
    prior = tr("Earlier editions", "Éditions antérieures")
    library = tr("Downloads", "Téléchargements")
    scope = tr("R3.18 remains frozen. All 163 operational cases remain on hold. This documentary edition grants no authority to adopt the Constitution, activate Financial Genesis or operate a live network.",
               "Le texte R3.18 demeure figé. Les 163 cas de qualification opérationnelle restent en attente. Cette édition documentaire n’autorise ni l’adoption de la Constitution, ni l’activation de la Genèse financière, ni l’exploitation d’un réseau public.")
    return f"""<!doctype html>
<html lang="{lang}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{TITLE[fr]} Ω · {EDITION[fr]} · SOVEREIGN Ω</title>
<meta name="description" content="{INTRO[fr]}">
<meta name="referrer" content="no-referrer">
<link rel="stylesheet" href="{CSS}">
<link rel="alternate" hreflang="{other}" href="{route(other)}">
</head><body>
<a class="skip" href="#content">{tr("Skip to content","Aller au contenu")}</a>
<header><nav class="width" aria-label="Navigation">
<a class="brand" href="../{route(lang)}">SOVEREIGN Ω</a>
<a href="#downloads">{library}</a><a href="#archive">{prior}</a>
<a class="lang" lang="{other}" hreflang="{other}" href="{route(other)}">{tr("Français","English")}</a></nav></header>
<main id="content">
<section class="hero"><div class="width spread">
<div><p class="kicker">v8.8.8 ∞　·　{EDITION[fr]}</p>
<h1>{title}</h1>
<p class="intro">{INTRO[fr]}</p>
<div class="actions">
<a class="button primary" href="{READER}#{lang}/start">{read} <span aria-hidden="true">→</span></a>
<a class="button" href="{DOWNLOAD}{PDF[lang]}">{tr("English PDF","PDF français")} <span aria-hidden="true">↓</span></a>
</div>
<p class="note">HTML · {size(assets[READER]["bytes"],fr)}　/　{tr("PDF · 422 pages","PDF · 447 pages")}</p></div>
<figure class="cover"><img alt="{art}" src="{COVER}" width="1024" height="1536" fetchpriority="high"></figure>
</div></section>
<section class="width example">
<figure><img src="{SCENE}" loading="lazy" width="1672" height="941" alt="{tr("An archivist retrieves the original receipt.","L’archiviste retrouve le reçu d’origine.")}">
<figcaption><span>{tr("Plate 10","Planche 10")}　·　p. {77 if fr else 72}</span>
<a href="{READER}#{lang}/plates">{tr("All 42 illustrations","Les 42 illustrations")} →</a></figcaption></figure>
<div><p class="kicker">TEST-Y　/　H13</p>
<h2>{tr("Did the transfer go through?","Le virement a-t-il abouti ?")}</h2>
<p>{tr("You send 250 atoms. The connection drops before the reply arrives. Find the signed identifier, then check how the fee of nine atoms was divided.",
       "Vous envoyez 250 atomes. La connexion se coupe avant l’arrivée de la réponse. Retrouvez l’identifiant signé, puis vérifiez la répartition des neuf atomes de frais.")}</p>
<div class="references"><a href="{READER}#{lang}/H13">{tr("Read the receipt","Lire le reçu")} · p. {receipt}</a>
<a href="{READER}#{lang}/N04">{tr("Check the rule","Vérifier la règle")} · p. {rule}</a></div></div>
</section>
<aside class="scope"><div class="width"><strong>W28 · 5 PASS / 6 HOLD</strong><p>{scope}</p></div></aside>
<section id="downloads" class="width section">
<p class="kicker">{tr("31 December 2026","31 décembre 2026")}　·　{tr("11 files","11 fichiers")}</p>
<h2>{tr("The collection","Le recueil")}</h2>
<p>{tr("For offline reading, save the HTML file and open it in your browser. Press L to switch languages and / to search.",
       "Pour lire hors ligne, enregistrez le fichier HTML et ouvrez-le dans votre navigateur. Appuyez sur L pour changer de langue ou sur / pour lancer une recherche.")}</p>
<div class="catalog">{catalog}</div>
<p><a href="{RELEASE}">{tr("Edition 10 on GitHub","Édition 10 sur GitHub")} ↗</a></p>
</section>
<section class="verify" id="verify"><div class="width section">
<h2>{verify}</h2>
<p>{tr("Place the nine originals and their checksum file in one folder. Run the command below from that folder. Compare the complete ZIP separately with its SHA-256 digest.",
       "Rassemblez les neuf originaux et le fichier d’empreintes dans un même dossier. Exécutez la commande ci-dessous depuis ce dossier. Comparez séparément l’empreinte SHA-256 du recueil complet.")}</p>
<pre><code>sha256sum -c {SUMS}
sha256sum {COLLECTION}</code></pre>
<p><strong>{tr("Complete ZIP","Recueil intégral")} · SHA-256</strong><br><code>{assets[COLLECTION]["sha256"]}</code></p>
<div class="references"><a href="{SUMS}" download>{tr("Nine checksums","Neuf empreintes")} ↓</a>
<a href="{MANIFEST}" download>{tr("All 11 files · JSON","Les 11 fichiers · JSON")} ↓</a></div>
</div></section>
<section id="archive" class="width section">
<h2>{prior}</h2>
<p class="references"><a href="reconstruction-{lang}.html">{tr("Illustrated reconstruction · 425 pages","Reconstitution illustrée · 425 pages")}</a>
<a href="{previous.READER}#{lang}/home">{tr("Earlier reader","Lecteur antérieur")}</a><a href="{previous.RELEASE}">GitHub ↗</a></p>
<details><summary>{tr("11 files from the 425-page edition","Les 11 fichiers de l’édition de 425 pages")}</summary>
<ul>{history}</ul></details>
<p class="references"><a href="audited-{lang}.html">{tr("Audited engineering edition · 357 pages","Édition technique auditée · 357 pages")}</a>
<a href="{audited.READER}#{lang}/home">{tr("Audited reader","Lecteur de l’édition auditée")}</a><a href="{audited.RELEASE}">GitHub ↗</a></p>
</section></main>
<footer><div class="width">
<a class="brand" href="../{route(lang)}">SOVEREIGN Ω</a>
<a href="../constitution/{route(lang)}">Constitution Ω</a>
<p>MONTREAL.AI · {tr("AI assisted with writing, translation and verification, and generated the illustrations.",
       "L’intelligence artificielle a contribué à la rédaction, à la traduction et aux vérifications. Elle a généré les illustrations.")}</p>
</div></footer></body></html>
"""


def publish(root, read_file):
    raw = read_file(root, SOURCE + MANIFEST)
    require(sha256(raw).hexdigest() == MANIFEST_PIN, "manifest differs")
    manifest = json.loads(raw)
    require(manifest["schema"] == "encyclopedia-illustrated/10" and manifest["release"] == RELEASE
            and manifest["pages"] == {"en": 422, "fr": 447} and manifest["controls"] == 471
            and manifest["illustrations"] == 42 and manifest["w28"] == {"pass": 5, "hold": 6}
            and manifest["operational_cases_hold"] == 163, "identity differs")
    def records(field, names):
        rows = manifest[field]
        require([row["name"] for row in rows] == sorted(names), field + " roster differs")
        return {row["name"]: row for row in rows}
    def load(row):
        return checked(read_file(root, SOURCE + row["name"]), row)
    assets = records("assets", FILES)
    media = records("media", MEDIA)
    require(media[COVER]["sha256"] == COVER_PIN and assets[READER]["sha256"] == READER_PIN,
            "reader or cover identity differs")
    parts = records("reader_parts", [f"reader-part-{i:02d}" for i in range(20)])
    reader = checked(b"".join(load(row) for row in parts.values()), assets[READER])
    sums = load(assets[SUMS])
    expected = "".join(r["sha256"] + "  " + n + "\n" for n, r in assets.items() if n not in (SUMS, COLLECTION))
    require(sums == expected.encode(), "checksum roster differs")
    files = {MANIFEST: raw, READER: reader, SUMS: sums}
    files.update({name: load(row) for name, row in media.items()})
    files.update({previous.route(lang): page(lang, assets).encode() for lang in ("en", "fr")})
    require(set(files) == set(STATIC), "output roster differs")
    return files
