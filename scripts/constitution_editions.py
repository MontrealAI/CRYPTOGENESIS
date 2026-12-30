"""Publish exact owner-supplied R3.18 and archived R3.11 editions from Git parts.

No network, external source, secret, custody, adoption, or financial authority.
"""
import argparse
from hashlib import sha256
from html import escape
import json
import re
from pathlib import Path

SOURCE = "docs/constitution/r3.11/"
MANIFEST = "manifest.json"
PINS = {
    "Constitution-Omega-v8.8.8-2.html": ("illustrated-html", 70287899, "61d364f204e31b202a604e547dabf3bcc41aa579ad33f3db2b284b86cf93e9d3"),
    "Constitution-Omega-v8.8.8-2.pdf": ("illustrated-pdf", 53099575, "af18995e5a204a76ba150fae47d44581441ba41bc0e5c52031e77d9c782c926d"),
    "Constitution-Omega-Stellar.html": ("stellar-html", 15943579, "b3665674d1309c084c4ce4ffb81e8c193d9efd07b76265ff84886b4019453507"),
    "Constitution-Omega-v8.8.8-Stellar.pdf": ("stellar-pdf", 37504000, "6e2dfb13f4f30b5194f6f426256e4d94256f76d3ffddfde1f7ea07a4fa72ce80"),
}
CURRENT_REVISION = "R3.18"
CURRENT_SOURCE = "docs/constitution/r3.18/"
CURRENT_MANIFEST = "r318-manifest.json"
CURRENT_PINS = {
    "Constitution-Omega-R3.18-Reader.html": ("reader-html", 26886943, "ed882792f45e728f96b01c9829a1f6bba0d8b80f7751e41899fe1dfa356e02c4"),
    "Constitution-Omega-v8.8.8-R3.18-Illustrated.pdf": ("illustrated-pdf", 45574576, "923d95383381d3eb755a6340e391494b16f38e62f87abfa83f4f5f7b9f931c3b"),
    "AURARCHY-Omega-R3.18.pdf": ("aurarchy-pdf", 25652998, "7b0748d04ca95ddb3c74ab03271de2d1ad195b78ca32855346dbb86cc7b11978"),
}
CURRENT_COVERS = ("r318-illustrated-cover.png", "r318-aurarchy-cover.png")
COLLECTION_MANIFEST = "r318-collection-manifest.json"
COLLECTION_SUMS = "r318-collection-SHA256SUMS"
COLLECTION_COVERS = ("collection-en-cover.jpg", "collection-fr-cover.jpg")
COLLECTION_TAG = "constitution-omega-v8.8.8-r3.18-bilingual-collection"
COLLECTION_RELEASE = "https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/" + COLLECTION_TAG
COLLECTION_DOWNLOAD = "https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/" + COLLECTION_TAG + "/"
COLLECTION_ROSTER = (
    "Constitution-Omega-R3.18-EN.pdf",
    "Constitution-Omega-R3.18-FR-Final.pdf",
    "Constitution-Omega-R3.18.html",
    "Parallel.html",
    "Concordance-R3.18-Final.pdf",
    "Preservation-R3.18-Final.pdf",
    "Constitution-Omega-R3.18-Bilingual.zip",
    "Constitution-Desktop-EN.jpg",
    "Constitution-Mobile-FR.jpg",
    "SHA256-R3.18.txt",
)
COLLECTION_PINS = {
    'Constitution-Omega-R3.18-EN.pdf': (28683676, '5838bc202a7cd76499cc67dd050a46c6665fee6e1a7da613b023eacf938ae097'),
    'Constitution-Omega-R3.18-FR-Final.pdf': (28801406, '95f812b3860192299a6c379c8a4ffc865d2a303d18211a9e3bcd7fbb1b3c51d3'),
    'Constitution-Omega-R3.18.html': (47296411, 'd645772c8945d555593def494fcb54649c4badaa2d5288fad2801da3cdc6e681'),
    'Parallel.html': (1331679, '5846a8592e0cbac1293ef39ad8a3f2e425ecb80a96d69d8cc10e366c7ceb2a76'),
    'Concordance-R3.18-Final.pdf': (318493, 'ce33f911a79ea58267f955e26775c929c048e44d22856520eb35535c8d6d631f'),
    'Preservation-R3.18-Final.pdf': (139786, 'a58b9bec9ddd5df80d94f9325ed22b83743cd1fb69db978a0afac2f5b53f096f'),
    'Constitution-Omega-R3.18-Bilingual.zip': (221714153, '3815d0f2100d5c02202d14ebc3f4b1f866894eadc9f75b945898f4f086bb45a2'),
    'Constitution-Desktop-EN.jpg': (175838, '27624fb524a0a6a3fea8b781ea0e8dcf139d0d2970f6441af62945f96f469ccd'),
    'Constitution-Mobile-FR.jpg': (65408, 'b63743b937226a6168a31cf654792ece186010fa7bc87a25e2511940a3bc36cb'),
    'SHA256-R3.18.txt': (859, 'dedae7b41c2ea255c5d41c23e0a8335e17ebe0e35230cfa83e0f7426f894c4e9'),
}
COLLECTION_READER = COLLECTION_ROSTER[2]
COLLECTION_LOCAL = (COLLECTION_READER, COLLECTION_ROSTER[3], COLLECTION_ROSTER[7], COLLECTION_ROSTER[8])
COLLECTION_PARTS = (
    ('collection-reader-part-00', 3600000, 'd8abe08f9facbc8055c1d1d0f52cb95345d6bba1c64eb9d452866ed5946360b4'),
    ('collection-reader-part-01', 3600000, '76b4d4b6f1aa83a4da7daa15417ea74a3274cb0be4fcd3484f22db12d97274aa'),
    ('collection-reader-part-02', 3600000, '51e879c980bfc0720417d3a30f23341590d3ffb04644fdab9fcd4664d96bbd43'),
    ('collection-reader-part-03', 3600000, 'd55e15ec3a3f390da657169d64035a0069aab9a059212aff08d9a23920037e52'),
    ('collection-reader-part-04', 3600000, '2d73977e08461b6650b122ab357458bec4c2e6305474c412d4b005ca25840571'),
    ('collection-reader-part-05', 3600000, '3479abe93265845c3e0f3d0002b4c08cb2d7dd2e62a94d48f66ae1ec9b998c89'),
    ('collection-reader-part-06', 3600000, '025c64d0398f3886b7d192ff277c90c29188d1ddc5da1724cdeec78cd87a4fdb'),
    ('collection-reader-part-07', 3600000, '106d76131ba29ea4d462fea8a32cebd4580bee2a4ac4fd76b9d167f2c37b0ba2'),
    ('collection-reader-part-08', 3600000, '3302c75f9356fd1cb3ebc595fbabf61a0273dab5eeaccd49a5e7b6fa885a5f6d'),
    ('collection-reader-part-09', 3600000, '7fef08244fa9668b7146edf3a13788f50fe09211e5c81a4cdd218372f18d024c'),
    ('collection-reader-part-10', 3600000, '8a425c00eee3c2b92b19c950cfdbb86c29cd3fcf5af1af64da881e90283c20fb'),
    ('collection-reader-part-11', 3600000, 'c0b3bd6676c4cda2a3e16b86ab62f20ed4626865143d83384ce24e47950001d7'),
    ('collection-reader-part-12', 3600000, '1f17ad8a17209273af42218a6d102b63d4cf57080dd12c42bc578442ff2ade4b'),
    ('collection-reader-part-13', 496411, '84398376eba275b5219ed32a122883b4d9d7cd6262ea5571cfce8533d56d957b'),
)
COLLECTION_PIN = "d645772c8945d555593def494fcb54649c4badaa2d5288fad2801da3cdc6e681"

STANDALONE_HTML = {name for name in (*PINS, *CURRENT_PINS, *COLLECTION_LOCAL) if name.endswith(".html")}
STATIC = ("index.html", "fr.html", "constitution.css", "illustrated-cover.png", "stellar-cover.png", MANIFEST, CURRENT_MANIFEST, "SHA256SUMS", *PINS, *CURRENT_PINS, *CURRENT_COVERS, COLLECTION_MANIFEST, COLLECTION_SUMS, *COLLECTION_COVERS, *COLLECTION_LOCAL)
SITE = "https://montrealai.github.io/CRYPTOGENESIS/constitution/"
EVIDENCE = "https://github.com/MontrealAI/CRYPTOGENESIS/issues/188"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def originals(root, read_file, *, source=SOURCE, pins=PINS, revision="R3.11", language="en"):
    raw = read_file(root, source + MANIFEST)
    manifest = json.loads(raw)
    require(manifest["schema"] == "constitution-editions/1" and manifest["revision"] == revision
            and manifest["status"] == "unsigned-review-no-operative-effect" and manifest["language"] == language,
            "incorrect Constitution review manifest")
    records = manifest["files"]
    require(len(records) == len(pins) and {record["name"] for record in records} == set(pins),
            "incorrect edition roster")
    files = {}
    for record in records:
        name = record["name"]
        folder, size, digest = pins[name]
        require(record["bytes"] == size and record["sha256"] == digest, "incorrect original pin: " + name)
        parts = []
        for index, part in enumerate(record["parts"]):
            path = f"{folder}/part-{index:02d}"
            require(part["path"] == path, "invalid part path: " + name)
            data = read_file(root, source + path)
            require(len(data) == part["bytes"] and sha256(data).hexdigest() == part["sha256"], "part differs: " + path)
            parts.append(data)
        data = b"".join(parts)
        require(len(data) == size and sha256(data).hexdigest() == digest, "original differs: " + name)
        require(data.startswith(b"%PDF-") if name.endswith(".pdf") else data.lower().startswith(b"<!doctype html>"),
                "incorrect format: " + name)
        files[name] = data
    return raw, files


def label(lang):
    return "Read Constitution Ω" if lang == "en" else "Lire la Constitution Ω"


def route(lang):
    return "index.html" if lang == "en" else "fr.html"


def notice(lang, prefix=""):
    """One clear reading route; never a live TEST or adoption action."""
    en = lang == "en"
    heading = "CONSTITUTION Ω v8.8.8 ∞"
    copy = ("R3.18 · A Constitution for the Age of Superintelligence. Explore the interactive reader, illustrated volume and AURARCHY Ω."
            if en else "R3.18 · Une Constitution pour l’ère de la superintelligence. Découvrez le lecteur interactif, le volume illustré et AURARCHY Ω.")
    scope = ("Unsigned · No operative effect" if en else "Non signée · Sans effet juridique")
    return (f'<section class="vision-card constitution-entry" aria-label="{heading}"><p class="eyebrow">{scope}</p>'
            f'<h2>{heading}</h2><p>{copy}</p>'
            f'<a class="button secondary" href="{prefix}constitution/{route(lang)}">{label(lang)} →</a></section>')


def collection_records(raw):
    data = json.loads(raw)
    require(data["schema"] == "constitution-collection/1" and data["revision"] == CURRENT_REVISION
            and data["status"] == "unsigned-review-no-operative-effect"
            and data["release"] == COLLECTION_RELEASE,
            "incorrect bilingual collection manifest")
    records = data["files"]
    require(len(records) == len(COLLECTION_ROSTER)
            and {r["name"] for r in records} == set(COLLECTION_ROSTER), "incorrect collection roster")
    result = {}
    for r in records:
        require(set(r) == {"name","bytes","sha256","url"}, "incorrect collection file metadata")
        require(type(r["bytes"]) is int and r["bytes"] > 0
                and re.fullmatch("[a-f0-9]{64}", r["sha256"])
                and r["url"] == COLLECTION_DOWNLOAD + r["name"], "incorrect collection pin")
        require((r["bytes"], r["sha256"]) == COLLECTION_PINS[r["name"]], "incorrect supplied original pin: " + r["name"])
        result[r["name"]] = r
    require(result[COLLECTION_READER]["sha256"] == COLLECTION_PIN, "incorrect frozen reader pin")
    return result


def collection_local_files(root, read_file, collection):
    parts = []
    for path, size, digest in COLLECTION_PARTS:
        raw = read_file(root, CURRENT_SOURCE + path)
        require(len(raw) == size and sha256(raw).hexdigest() == digest, "reader part differs: " + path)
        parts.append(raw)
    files = {COLLECTION_READER: b"".join(parts)}
    for name in COLLECTION_LOCAL[1:]:
        files[name] = read_file(root, CURRENT_SOURCE + name)
    for name, raw in files.items():
        record = collection[name]
        require(len(raw) == record["bytes"] and sha256(raw).hexdigest() == record["sha256"], "collection original differs: " + name)
    return files


def collection_section(lang, records):
    en = lang == "en"
    def mb(name):
        return f"{records[name]['bytes']/1_000_000:.1f}" + (" MB" if en else " Mo")
    names = list(COLLECTION_ROSTER)
    units = [
        (names[0], COLLECTION_COVERS[0], "English illustrated edition" if en else "Édition illustrée anglaise",
         "The complete English R3.18, with its frozen constitutional text." if en else "Le texte constitutionnel anglais R3.18 dans son intégralité.",
         "EN · 288 pages"),
        (names[1], COLLECTION_COVERS[1], "Édition illustrée française" if not en else "French illustrated edition",
         "Complete proposed French translation; formal recognition remains separate." if en else "La traduction française intégrale proposée, sous réserve de reconnaissance formelle.",
         "FR · 288 pages")
    ]
    if not en:
        units.reverse()
    cards = []
    for name, cover, title, copy, meta in units:
        cards.append(f'''<article class="edition-card"><img src="{cover}" alt="{escape(title)}" width="550" height="750" loading="lazy">
<div class="edition-copy"><span class="edition-choice">{"New · R3.18" if en else "Nouveau · R3.18"}</span><h3>{escape(title)}</h3><p>{escape(copy)}</p><p class="edition-meta">{meta} · PDF · {mb(name)}</p>
<div class="edition-buttons"><a class="button primary" href="{records[name]["url"]}">{"Download PDF" if en else "Télécharger le PDF"} · {mb(name)}</a></div></div></article>''')
    rows = []
    for name, title, copy in [
        (names[3], "Parallel bilingual concordance" if en else "Concordance bilingue en regard", "Compare 1,766 aligned passages" if en else "Comparer 1 766 passages en regard"),
        (names[4], "Bilingual equivalence report" if en else "Rapport de concordance bilingue", "Editorial review · not certification of legal equivalence" if en else "Révision linguistique · ne certifie pas l’équivalence juridique"),
        (names[5], "Preservation report" if en else "Rapport de préservation", "Textual integrity and traceability" if en else "Intégrité du texte et traçabilité"),
        (names[6], "Complete collection" if en else "Collection intégrale", "Both editions, full reader, editable sources, artwork and evidence" if en else "Les deux éditions, lecteur intégral, sources modifiables, illustrations et preuves"),
        (names[9], "Original SHA-256 manifest" if en else "Manifeste SHA-256 original", "Verify nine original payloads" if en else "Vérifier les neuf fichiers d’origine"),
    ]:
        online = (f'<a class="button secondary" href="{name}">{"Read online" if en else "Lire en ligne"}</a>' if name == names[3] else "")
        rows.append(f'''<li><div><strong>{title}</strong><p>{copy}</p></div><div class="collection-links">{online}<a class="button secondary" href="{records[name]["url"]}">{"Download" if en else "Télécharger"} · {mb(name)}</a></div></li>''')
    language = "en" if en else "fr"
    return f'''<section class="collection-section" aria-labelledby="collection-heading">
<p class="eyebrow">CONSTITUTION Ω · R3.18</p><h2 id="collection-heading">{"The final bilingual illustrated collection" if en else "La collection illustrée bilingue définitive"}</h2>
<p>{"Two magnificent editions. One frozen constitutional text. Discover all 210 clauses, 34 assurance schedules and 163 qualification cases in your language." if en else "Deux éditions somptueuses. Un texte constitutionnel invariant. Découvrez les 210 dispositions, 34 annexes d’assurance et 163 cas de qualification dans votre langue."}</p>
<div class="collection-feature"><a class="reader-preview" href="{COLLECTION_READER}#{language}/home"><img src="{names[7] if en else names[8]}" alt="{"Illustrated reader preview on desktop" if en else "Aperçu du lecteur illustré sur mobile"}" loading="eager"></a>
<div><p class="eyebrow">EN · FR · HTML</p><h3>{"The complete interactive Constitution" if en else "La Constitution interactive intégrale"}</h3><p>{"49 illustrated plates, instant language switching, full-text search, bookmarks, and adjustable typography. Read online or keep the standalone edition for offline reading." if en else "49 planches illustrées, changement de langue instantané, recherche intégrale, signets et typographie réglable. Lisez en ligne ou conservez l’édition autonome pour une lecture hors connexion."}</p>
<div class="edition-buttons"><a class="button primary" href="{COLLECTION_READER}#{language}/home">{"Enter the illustrated reader" if en else "Ouvrir le lecteur illustré"} · {mb(COLLECTION_READER)} →</a><a class="button secondary" href="{records[COLLECTION_READER]["url"]}">{"Download HTML" if en else "Télécharger le HTML"} · {mb(COLLECTION_READER)}</a></div></div></div>
<div class="edition-grid collection-editions">{''.join(cards)}</div>
<h3>{"Verification and complete collection" if en else "Vérification et collection intégrale"}</h3><ul class="collection-downloads">{''.join(rows)}</ul>
<div class="collection-previews"><a href="{records[names[7]]["url"]}"><img src="{names[7]}" alt="{"English desktop preview" if en else "Aperçu anglais sur ordinateur"}" loading="lazy"><span>{"Download desktop preview (EN)" if en else "Télécharger l’aperçu sur ordinateur (EN)"}</span></a><a href="{records[names[8]]["url"]}"><img src="{names[8]}" alt="{"French mobile preview" if en else "Aperçu français sur mobile"}" loading="lazy"><span>{"Download mobile preview (FR)" if en else "Télécharger l’aperçu sur mobile (FR)"}</span></a></div>
<p class="edition-meta">{"The ten supplied files are preserved separately in an immutable GitHub review release; all older editions remain available. French formal recognition is separate; all 163 qualification cases remain HOLD. No account is required." if en else "Les dix fichiers fournis sont conservés séparément dans une publication GitHub immuable; les éditions antérieures demeurent disponibles. La reconnaissance formelle du français demeure distincte; les 163 cas de qualification restent en attente (HOLD). Aucun compte n’est requis."}</p>
<div class="actions"><a class="button secondary" href="{COLLECTION_RELEASE}">{"GitHub collection" if en else "Collection GitHub"} ↗</a><a href="{COLLECTION_SUMS}" download>SHA-256</a><a href="{COLLECTION_MANIFEST}">{"Manifest" if en else "Manifeste"}</a></div>
</section>'''


def render(lang, collection):
    en = lang == "en"
    home = "index.html" if en else "fr.html"
    other = "fr.html" if en else "index.html"
    other_lang = "fr" if en else "en"
    switch = "Français" if en else "English"
    back = "SOVEREIGN Ω home" if en else "Accueil SOVEREIGN Ω"
    docs = "Documentation" if en else "Documentation"
    docs_route = "docs.html" if en else "docs-fr.html"
    library = "Founding library" if en else "Bibliothèque fondatrice"
    library_route = "library.html" if en else "bibliotheque.html"
    desc = ("Discover the principles of an ever-evolving civilization and AURARCHY Ω’s Eight Great Offices of Evolution."
            if en else "Découvrez les principes d’une civilisation en évolution perpétuelle et les huit grands offices de l’évolution d’AURARCHY Ω.")
    status = ("UNSIGNED · NO OPERATIVE EFFECT" if en else "NON SIGNÉE · SANS EFFET JURIDIQUE")
    scope = ("R3.18 is the definitive proposed qualification target. The illustrated volume and AURARCHY companion present the same candidate; the bilingual reader is for exploration. These are unsigned review materials, not adopted constitutional instruments. Neither reading nor downloading authorizes a network launch, spending, custody, or Financial Genesis. Public Constitutional TESTNET commissioning remains separately evidence-gated."
             if en else "R3.18 est la proposition de référence pour la qualification. Le volume illustré et le compagnon AURARCHY présentent cette même proposition; le lecteur bilingue facilite sa découverte. Ces documents non signés ne constituent pas des instruments constitutionnels adoptés. Leur lecture ou téléchargement n’autorise ni mise en service, ni dépense, ni garde, ni Genèse financière. La mise en service publique du TESTNET constitutionnel demeure soumise à des preuves distinctes.")
    read = "Read online" if en else "Lire en ligne (anglais)"
    pdf = "Open PDF" if en else "Ouvrir le PDF (anglais)"
    download = "Download original" if en else "Télécharger l’original"
    cards = []
    for key, title, blurb, html, pdfname, pages in [
        ("stellar", "Stellar Edition" if en else "Édition Stellar",
         "A lighter interactive reading experience with the complete review and visual plates." if en else "Un parcours interactif plus léger avec le texte complet et ses planches illustrées.",
         "Constitution-Omega-Stellar.html", "Constitution-Omega-v8.8.8-Stellar.pdf", 184),
        ("illustrated", "Illustrated Edition" if en else "Édition illustrée",
         "The richly illustrated edition with book-style navigation and all original pages." if en else "L’édition richement illustrée, avec navigation de type livre et toutes les pages originales.",
         "Constitution-Omega-v8.8.8-2.html", "Constitution-Omega-v8.8.8-2.pdf", 192),
    ]:
        mb = lambda name: f"{PINS[name][1]/1_000_000:.1f}" + (" MB" if en else " Mo")
        badge = '<span class="edition-choice">' + ("Recommended online" if en else "Lecture en ligne recommandée") + '</span>' if key == "stellar" else ""
        cards.append(f"""<article class="edition-card"><img src="{key}-cover.png" alt="{escape(title)} · Constitution Ω" width="420" height="560" loading="lazy">
<div class="edition-copy">{badge}<h2>{title}</h2><p>{blurb}</p><p class="edition-meta">{pages} pages · R3.11 · EN</p>
<div class="edition-buttons"><a class="button primary" href="{html}">{read} · {mb(html)}</a>
<a class="button secondary" href="{pdfname}">{pdf} · {mb(pdfname)}</a></div>
<p class="download-links">{download}: <a href="{html}" download>HTML</a> · <a href="{pdfname}" download>PDF</a></p></div></article>""")
    current = []
    def mb(name):
        return f"{CURRENT_PINS[name][1]/1_000_000:.1f}" + (" MB" if en else " Mo")
    reader = "Constitution-Omega-R3.18-Reader.html"
    illustrated = "Constitution-Omega-v8.8.8-R3.18-Illustrated.pdf"
    aurarchy = "AURARCHY-Omega-R3.18.pdf"
    for image, title, blurb, filename, meta, action, badge in [
        (CURRENT_COVERS[0], "Interactive reader" if en else "Lecteur interactif",
         "Explore and search the Constitution, with bilingual GENESIS CONTROL Ω guidance and role-specific views." if en else "Explorez et recherchez la Constitution, avec les parcours bilingues de GENESIS CONTROL Ω adaptés aux différents rôles.",
         reader, "R3.18 · HTML · EN / FR", "Read online" if en else "Lire en ligne", "Recommended • EN / FR" if en else "Recommandé • EN / FR"),
        (CURRENT_COVERS[0], "Illustrated Constitution" if en else "Constitution illustrée",
         "The complete illustrated presentation of the candidate, preserving its constitutional content." if en else "La présentation illustrée intégrale de la proposition, préservant son contenu constitutionnel.",
         illustrated, "288 pages · R3.18 · PDF · EN", "Open PDF" if en else "Ouvrir le PDF (anglais)", ""),
        (CURRENT_COVERS[1], "AURARCHY Ω" ,
         "The Eight Great Offices of Evolution, presented in a dedicated illustrated companion." if en else "Les huit grands offices de l’évolution, présentés dans un compagnon illustré.",
         aurarchy, "15 pages · R3.18 · PDF · EN", "Open PDF" if en else "Ouvrir le PDF (anglais)", ""),
    ]:
        current.append(f'''<article class="edition-card"><img src="{image}" alt="{escape(title)}" width="600" height="800" loading="lazy">
<div class="edition-copy"><span class="edition-choice">{badge}</span><h2>{title}</h2><p>{blurb}</p><p class="edition-meta">{meta}</p>
<div class="edition-buttons"><a class="button primary" href="{filename}">{action} · {mb(filename)}</a></div>
<p class="download-links"><a href="{filename}" download>{download}</a></p></div></article>''')
    current_heading = "SOVEREIGN SIMPLICITY Ω · R3.18" if en else "SOVEREIGN SIMPLICITY Ω · R3.18"
    archive_title = "Previous review editions · R3.11" if en else "Éditions de consultation antérieures · R3.11"
    archive_copy = "Earlier presentations remain available at their original links." if en else "Les présentations antérieures restent accessibles à leurs liens d’origine."
    verify = "Verify the original files" if en else "Vérifier les fichiers originaux"
    verification = ("Earlier editions are reconstructed byte-for-byte from repository-owned parts. The bilingual collection is preserved as separate GitHub release assets, with pinned SHA-256 digests. No Google Drive account is required."
                    if en else "Les éditions antérieures sont reconstruites à l’octet près à partir des fragments du dépôt. La collection bilingue est conservée sous forme de fichiers distincts dans une publication GitHub, avec leurs empreintes SHA-256. Aucun compte Google Drive n’est nécessaire.")
    evidence = "Current qualification evidence" if en else "Preuves de qualification actuelles"
    skip = "Skip to content" if en else "Aller au contenu"
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'">
<meta name="description" content="{escape(desc)}"><title>Constitution Ω v8.8.8 ∞ · R3.18 · {escape('Review editions' if en else 'Éditions de consultation')}</title>
<link rel="canonical" href="{SITE}{home}"><link rel="alternate" hreflang="{other_lang}" href="{SITE}{other}">
<link rel="stylesheet" href="../style.css"><link rel="stylesheet" href="constitution.css"></head>
<body class="constitution-library"><a class="skip" href="#main">{skip}</a><header><div class="wrap topbar">
<a class="wordmark" href="../{home}"><span aria-hidden="true">Ω</span> SOVEREIGN</a><nav aria-label="{escape('Navigation' if en else 'Navigation')}"><a href="../{home}">{back}</a><a href="../{docs_route}">{docs}</a><a href="../ecosystem/{library_route}">{library}</a><a href="{other}" lang="{other_lang}" hreflang="{other_lang}">{switch}</a></nav></div></header>
<main id="main" class="wrap"><section class="constitution-hero"><p class="eyebrow">R3.18 · AURARCHY Ω · SOVEREIGN SIMPLICITY Ω</p>
<h1>CONSTITUTION <span>Ω</span><small>v8.8.8 ∞</small></h1>
<h2>{"A Constitution for the Age of Superintelligence." if en else "Une Constitution pour l’ère de la superintelligence."}</h2>
<p class="lead">{desc}</p><p class="constitution-motto">{'One Genesis. One Constitution. Infinite Evolution.' if en else 'Une Genèse. Une Constitution. Une évolution infinie.'}</p>
<p class="review-status">{status}</p><p>{scope}</p></section>
{collection_section(lang, collection)}
<h2>{current_heading} · {"Previous presentations" if en else "Présentations antérieures"}</h2><section class="edition-grid current-editions" aria-label="R3.18">{''.join(current)}</section>
<section class="constitution-archive"><h2>{archive_title}</h2><p>{archive_copy}</p><div class="edition-grid">{''.join(cards)}</div></section>
<section class="constitution-verify"><h2>{verify}</h2><p>{verification}</p>
<div class="actions"><a class="button secondary" href="SHA256SUMS" download>SHA-256</a><a class="button secondary" href="{CURRENT_MANIFEST}">{'R3.18 manifest' if en else 'Manifeste R3.18'}</a><a href="manifest.json">{'R3.11 manifest' if en else 'Manifeste R3.11'}</a><a href="{EVIDENCE}">{evidence}</a></div></section>
</main><footer><div class="wrap"><a href="https://github.com/MontrealAI/CRYPTOGENESIS">GitHub · CRYPTOGENESIS</a> · SOVEREIGN Ω</div></footer></body></html>""".encode()


def publish(root, read_file):
    manifest, files = originals(root, read_file)
    files[MANIFEST] = manifest
    current_manifest, current_files = originals(root, read_file, source=CURRENT_SOURCE, pins=CURRENT_PINS,
                                               revision=CURRENT_REVISION, language="en-fr")
    files.update(current_files)
    files[CURRENT_MANIFEST] = current_manifest
    for name in CURRENT_COVERS:
        files[name] = read_file(root, CURRENT_SOURCE + name)
    files["SHA256SUMS"] = "".join(f"{digest}  {name}\n" for name, (_, _, digest) in {**CURRENT_PINS, **PINS}.items()).encode()
    collection_raw = read_file(root, CURRENT_SOURCE + "collection-manifest.json")
    collection = collection_records(collection_raw)
    files.update(collection_local_files(root, read_file, collection))
    files[COLLECTION_MANIFEST] = collection_raw
    files[COLLECTION_SUMS] = "".join(f"{r['sha256']}  {name}\n" for name, r in sorted(collection.items())).encode()
    for name in COLLECTION_COVERS:
        files[name] = read_file(root, CURRENT_SOURCE + name)
    for lang in ("en", "fr"):
        files[route(lang)] = render(lang, collection)
    for name in ("constitution.css", "illustrated-cover.png", "stellar-cover.png"):
        files[name] = read_file(root, SOURCE + name)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    def read(base, name):
        path = base / name
        require(path.is_file() and path.resolve() == base.resolve() / name, "invalid source file: " + name)
        return path.read_bytes()
    manifest, files = originals(root, read)
    args.output.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        (args.output / name).write_bytes(data)
    (args.output / MANIFEST).write_bytes(manifest)
    new_manifest, current = originals(root, read, source=CURRENT_SOURCE, pins=CURRENT_PINS, revision=CURRENT_REVISION, language="en-fr")
    for name, data in current.items():
        (args.output / name).write_bytes(data)
    (args.output / CURRENT_MANIFEST).write_bytes(new_manifest)
    collection_raw = read(root, CURRENT_SOURCE + "collection-manifest.json")
    collection = collection_records(collection_raw)
    for name, raw in collection_local_files(root, read, collection).items():
        (args.output / name).write_bytes(raw)
    (args.output / COLLECTION_MANIFEST).write_bytes(collection_raw)
    print("Verified and reconstructed seven previous review documents and the final online collection files.")


if __name__ == "__main__":
    main()
