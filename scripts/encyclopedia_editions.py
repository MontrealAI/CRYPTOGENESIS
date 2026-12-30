"""Byte-exact public documentary edition; never a commissioning or production authority."""
from hashlib import sha256
from html import escape
import json

SOURCE = "docs/encyclopedia/audited-20261230/"
READER = "Omega-Audited-EN-FR.html"
MANIFEST = "manifest.json"
SUMS = "Omega-Audited-SHA256.txt"
RELEASE_TAG = "encyclopedia-omega-v8.8.8-audited-20261230"
RELEASE = "https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/" + RELEASE_TAG
DOWNLOAD = "https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/" + RELEASE_TAG + "/"
SNAPSHOT = "f36645fb058d0e0ef8cee5a93a5dda06b09229d6"
COVERS = ("cover-en.jpg", "cover-fr.jpg")
STATIC = ("index.html", "fr.html", "encyclopedia.css", READER, MANIFEST, SUMS, *COVERS)
PINS = {
    "Omega-Audited-EN.pdf": (10318814, "9c1eba8b11b9f7a965faac9b57a626d70c523f69c2b8764ba0665b388d1451dc"),
    "Omega-Audited-FR.pdf": (10363664, "859c394ae7beea19e024b614fd7532a1698130f5298a74fdf3b20761bcd63a4e"),
    READER: (13308426, "69b86f443a7537decb216f9cd5253098b675017430b9919e6b5407dda3ac3ed3"),
    "Omega-Review-Critical-Audit-EN-FR.pdf": (107314, "39d7aec356dc600169f631729e8ebe8d2ee19890992e893bbe19cfaa6272ee94"),
    "Omega-Review-Equivalence-EN-FR.pdf": (95868, "f03da00d521ed8496ee1fe6b4f6117785cc34023644808515641822247567212"),
    "Omega-Review-Qualification-EN-FR.pdf": (131032, "d1b9f04cab3360f9e85fa7f4f482462b6178fffa24c2f345c9a0b7f76339465f"),
    "Omega-Audited-Collection.zip": (34575223, "129821bac78dfc76bb5b27944dd977673c543152423f6ad56ae406630890d5d3"),
    "Omega-Audited-Sources.zip": (36612612, "ce7bfa2a769fc9e7d716e98a13084dece8f745f839313cb3359e4d3dac44c764"),
    "Omega-Audited-Changes.csv": (575737, "2087d46db95d204775665c99e24d336b0548df1d6866d9cae586af7ac9e63c2b"),
    "Omega-Audited-Lineage.csv": (636554, "7d7563f46836b604ff294c3af5b1420a52f4fd3674bcce41a5abf497a0bf12ef"),
    SUMS: (944, "3c96a5fff108587a22da79a3dd8196647e76fef0e819fe5c748ebddf07e91faa"),
}
READER_PIN = PINS[READER][1]
PARTS = (
    ("reader-part-00", 3600000, "37d1a2d81fe40b032e73a4af06b37f17dab15a85b49d9e1c41eab7da408ee12b"),
    ("reader-part-01", 3600000, "6095e6b19697ed4b2920e4823907719ddb56ccc57e3c70a3caf17f2e2d6ba88b"),
    ("reader-part-02", 3600000, "a6e24c22e9ae5cbb00bcc93237bc3566533d15df513851f200232c8899d303ef"),
    ("reader-part-03", 2508426, "20a30dca0a80884a6cb3a0e0e4e9259cab078272a7957b320a7988a7ab5fad31"),
)
COVER_PINS = {
    "cover-en.jpg": (302563, "b8ef3f004c6e1b9e58fc3f71f9f7ad7be9d126adf5964392e2543bb5699e83fe"),
    "cover-fr.jpg": (303333, "058a314dda8a203dc51d9b5b8862b964b38053f0697e5d7efe2a6cc6fc1c19e6"),
}
COPY = {
    "en": {
        "title": "The Civilizational Reconstruction Encyclopedia Ω",
        "eyebrow": "SOVEREIGN Ω · v8.8.8 ∞",
        "edition": "Audited engineering edition · 30 December 2026",
        "intro": "An illustrated atlas of the architecture, knowledge, evidence and operating principles of SOVEREIGN Ω. Explore the system, trace its engineering lineage and examine how each claim can be verified.",
        "read": "Read online", "pdf": "Download English PDF", "switch": "Français",
        "home": "SOVEREIGN Ω home", "constitution": "Constitution Ω",
        "scope": "Documentary release. The supplied audit and reproduced records do not establish independent real-world reconstruction, complete operational qualification, constitutional adoption or production authorization. Financial Genesis and public transaction admission remain separate.",
        "collection": "The complete library", "collection_intro": "Every original file is independently downloadable from the immutable GitHub release. Download the bilingual reader once for offline use.",
        "proofs": "Verify the originals", "proofs_text": "Download the supplied SHA-256 manifest beside the originals and run:",
        "downloads": "All 11 original files", "release": "Open the immutable GitHub release", "snapshot": "Audited repository snapshot",
        "pages": "pages per edition", "controls": "control entries", "volumes": "volumes",
        "footer": "One Genesis. One Constitution. Infinite Evolution.",
        "cards": (
            ("Omega-Audited-EN.pdf", "English illustrated edition", "The complete English volume · 357 pages"),
            ("Omega-Audited-FR.pdf", "French illustrated edition", "The complete French volume · 357 pages"),
            (READER, "Offline bilingual reader", "Language switching, navigation, full-text search and exercises"),
            ("Omega-Audited-Collection.zip", "Complete collection", "The archived documentary collection"),
            ("Omega-Audited-Sources.zip", "Editable sources", "Artwork, typesetting, data and reproducible build tools"),
            ("Omega-Review-Critical-Audit-EN-FR.pdf", "Critical audit", "What changed, what was preserved and what remains unverified"),
            ("Omega-Review-Equivalence-EN-FR.pdf", "Bilingual equivalence", "Comparative English/French editorial review"),
            ("Omega-Review-Qualification-EN-FR.pdf", "Qualification review", "Evidence boundaries and operational requirements"),
            ("Omega-Audited-Lineage.csv", "Lineage register", "Machine-readable ancestry and evidence mapping"),
            ("Omega-Audited-Changes.csv", "Changes register", "Machine-readable revision record"),
            (SUMS, "SHA-256 manifest", "Verify the ten original payloads"),
        ),
    },
    "fr": {
        "title": "L’Encyclopédie de la reconstruction civilisationnelle Ω",
        "eyebrow": "SOVEREIGN Ω · v8.8.8 ∞",
        "edition": "Édition technique auditée · 30 décembre 2026",
        "intro": "Un atlas illustré de l’architecture, des connaissances, des preuves et des principes de fonctionnement de SOVEREIGN Ω. Explorez le système, retracez sa filiation technique et découvrez comment vérifier ses affirmations.",
        "read": "Lire en ligne", "pdf": "Télécharger le PDF français", "switch": "English",
        "home": "Accueil SOVEREIGN Ω", "constitution": "Constitution Ω",
        "scope": "Édition documentaire. L’audit fourni et les preuves reproduites ne constituent ni une reconstruction indépendante en conditions réelles, ni une qualification opérationnelle complète, ni une adoption constitutionnelle, ni une autorisation de production. La Genèse financière et l’admission des transactions publiques demeurent des décisions distinctes.",
        "collection": "La bibliothèque complète", "collection_intro": "Chaque fichier original peut être téléchargé séparément depuis la publication GitHub immuable. Téléchargez le lecteur bilingue pour une consultation hors ligne.",
        "proofs": "Vérifier les fichiers originaux", "proofs_text": "Téléchargez le manifeste SHA-256 fourni avec les documents, puis exécutez :",
        "downloads": "Les 11 fichiers originaux", "release": "Consulter la publication GitHub immuable", "snapshot": "Version auditée du dépôt",
        "pages": "pages par édition", "controls": "entrées de contrôle", "volumes": "volumes",
        "footer": "Une seule Genèse. Une seule Constitution. Une évolution infinie.",
        "cards": (
            ("Omega-Audited-FR.pdf", "Édition française illustrée", "Le volume français intégral · 357 pages"),
            ("Omega-Audited-EN.pdf", "Édition anglaise illustrée", "Le volume anglais intégral · 357 pages"),
            (READER, "Lecteur bilingue hors ligne", "Changement de langue, navigation, recherche intégrale et exercices"),
            ("Omega-Audited-Collection.zip", "Collection intégrale", "L’archive documentaire complète"),
            ("Omega-Audited-Sources.zip", "Sources modifiables", "Illustrations, composition, données et outils de génération reproductible"),
            ("Omega-Review-Critical-Audit-EN-FR.pdf", "Audit critique", "Modifications, éléments préservés et limites de la vérification"),
            ("Omega-Review-Equivalence-EN-FR.pdf", "Équivalence bilingue", "Examen éditorial comparatif anglais-français"),
            ("Omega-Review-Qualification-EN-FR.pdf", "Examen de qualification", "Périmètre des preuves et exigences opérationnelles"),
            ("Omega-Audited-Lineage.csv", "Registre de filiation", "Traçabilité des sources et des preuves, exploitable par machine"),
            ("Omega-Audited-Changes.csv", "Registre des modifications", "Historique des révisions, exploitable par machine"),
            (SUMS, "Manifeste SHA-256", "Vérifiez les dix fichiers originaux"),
        ),
    },
}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def label(lang):
    return "Encyclopedia Ω" if lang == "en" else "Encyclopédie Ω"

def route(lang):
    return "index.html" if lang == "en" else "fr.html"

def notice(lang, prefix=""):
    d = COPY[lang]
    return (f'<section class="vision-card encyclopedia-entry"><p class="eyebrow">{d["edition"]}</p>'
            f'<h2>{d["title"]}</h2><p>{d["intro"]}</p>'
            f'<a class="button secondary" href="{prefix}encyclopedia/{route(lang)}">{label(lang)} →</a></section>')

def checked(raw, pin, name):
    require((len(raw), sha256(raw).hexdigest()) == pin, "Encyclopedia bytes differ: " + name)
    return raw

def page(lang):
    d = COPY[lang]
    other = "fr" if lang == "en" else "en"
    pdf = f'Omega-Audited-{lang.upper()}.pdf'
    cards = []
    for name, title, text in d["cards"]:
        size = PINS[name][0]
        size_label = f"{size/1000000:.2f} MB" if size >= 1000000 else f"{size/1000:.1f} KB"
        if lang == "fr":
            size_label = size_label.replace(".", ",").replace("MB", "Mo").replace("KB", "ko")
        card = (
            f'<a class="file-card" href="{DOWNLOAD}{name}"><span class="file-type">{name.rsplit(".",1)[1].upper()} · {size_label}</span>'
            f'<strong>{escape(title)}</strong><span>{escape(text)}</span><span class="file-name">{name}</span>'
            '<span class="arrow" aria-hidden="true">↓</span></a>'
        )
        cards.append(card)
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{d["title"]} · v8.8.8 ∞</title><meta name="description" content="{escape(d["intro"],quote=True)}">
<link rel="stylesheet" href="encyclopedia.css"><link rel="alternate" hreflang="{other}" href="{route(other)}">
</head><body><a class="skip" href="#content">{"Skip to content" if lang=="en" else "Aller au contenu"}</a>
<header class="top"><a class="brand" href="../{route(lang)}">🌌♾️ SOVEREIGN Ω</a><nav aria-label="{"Navigation" if lang=="en" else "Navigation"}">
<a href="../constitution/{route(lang)}">{d["constitution"]}</a><a lang="{other}" href="{route(other)}">{d["switch"]} ↗</a></nav></header>
<main id="content"><section class="hero"><div class="hero-copy"><p class="eyebrow">{d["eyebrow"]}</p><h1>{d["title"]}</h1>
<p class="edition">{d["edition"]}</p><p class="intro">{d["intro"]}</p>
<div class="actions"><a class="button primary" href="{READER}#{lang}/home">{d["read"]} →</a><a class="button secondary" href="{DOWNLOAD}{pdf}">{d["pdf"]} ↓</a></div>
<dl class="metrics"><div><dt>357</dt><dd>{d["pages"]}</dd></div><div><dt>8</dt><dd>{d["volumes"]}</dd></div><div><dt>471</dt><dd>{d["controls"]}</dd></div></dl>
</div><div class="cover"><img src="cover-{lang}.jpg" alt="{escape('Cover of the illustrated edition' if lang=='en' else 'Couverture de l’édition illustrée',quote=True)}"></div></section>
<aside class="scope"><p>{d["scope"]}</p></aside>
<section class="library" id="downloads"><p class="eyebrow">{d["downloads"]}</p><h2>{d["collection"]}</h2><p>{d["collection_intro"]}</p><div class="grid">{''.join(cards)}</div></section>
<section class="proof" id="verify"><h2>{d["proofs"]}</h2><p>{d["proofs_text"]}</p><code>sha256sum -c {SUMS}</code> <code>shasum -a 256 -c {SUMS}</code>
<div class="actions"><a class="button secondary" href="{SUMS}" download>SHA-256 ↓</a><a class="button secondary" href="{MANIFEST}" download>JSON ↓</a>
<a class="button secondary" href="{RELEASE}">{d["release"]} ↗</a><a class="button secondary" href="https://github.com/MontrealAI/CRYPTOGENESIS/tree/{SNAPSHOT}">{d["snapshot"]} ↗</a></div></section>
</main><footer><a href="../{route(lang)}">{d["home"]}</a><p>{d["footer"]}</p></footer></body></html>
"""

def publish(root, read_file):
    raw = read_file(root, SOURCE + MANIFEST)
    manifest = json.loads(raw)
    require(manifest["schema"] == "encyclopedia-edition/1" and manifest["date"] == "2026-12-30"
            and manifest["status"] == "audited-documentary-edition-not-operationally-qualified"
            and manifest["snapshot"] == SNAPSHOT and manifest["release"] == RELEASE, "Incorrect Encyclopedia identity")
    assets = manifest["assets"]
    require(len(assets) == len(PINS) and {r["name"]:(r["bytes"],r["sha256"]) for r in assets} == PINS,
            "Incorrect Encyclopedia original roster or checksum")
    require([(r["path"],r["bytes"],r["sha256"]) for r in manifest["reader_parts"]] == list(PARTS), "Incorrect reader part manifest")
    require(len(manifest["covers"]) == len(COVER_PINS) and {r["name"]:(r["bytes"],r["sha256"]) for r in manifest["covers"]} == COVER_PINS,
            "Incorrect cover roster")
    reader = b"".join(checked(read_file(root, SOURCE + name), (size,digest), name) for name,size,digest in PARTS)
    checked(reader, PINS[READER], READER)
    require(reader.startswith(b"<!doctype html>"), "Incorrect original reader format")
    sums = checked(read_file(root, SOURCE + SUMS), PINS[SUMS], SUMS)
    require({name: digest for digest, name in (line.split(maxsplit=1) for line in sums.decode().splitlines())}
            == {name:pin[1] for name,pin in PINS.items() if name != SUMS}, "Incorrect original checksum roster")
    result = {MANIFEST:raw, SUMS:sums, READER:reader, "index.html":page("en").encode(), "fr.html":page("fr").encode()}
    result["encyclopedia.css"] = read_file(root, SOURCE + "encyclopedia.css")
    for name,pin in COVER_PINS.items():
        result[name] = checked(read_file(root, SOURCE + name), pin, name)
    require(set(result) == set(STATIC), "Incorrect staged Encyclopedia roster")
    return result
