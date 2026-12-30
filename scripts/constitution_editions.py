"""Publish exact owner-supplied R3.18 and archived R3.11 editions from Git parts.

No network, external source, secret, custody, adoption, or financial authority.
"""
import argparse
from hashlib import sha256
from html import escape
import json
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
STANDALONE_HTML = {name for name in (*PINS, *CURRENT_PINS) if name.endswith(".html")}
STATIC = ("index.html", "fr.html", "constitution.css", "illustrated-cover.png", "stellar-cover.png", MANIFEST, CURRENT_MANIFEST, "SHA256SUMS", *PINS, *CURRENT_PINS, *CURRENT_COVERS)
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


def render(lang):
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
    verification = ("Every document is reconstructed byte-for-byte from repository-owned parts and checked against its original SHA-256 digest. No Google Drive account or network request to Drive is required."
                    if en else "Chaque document est reconstruit à l’octet près à partir des fragments du dépôt et comparé à son empreinte SHA-256 originale. Aucun compte Google Drive ni accès à Drive n’est nécessaire.")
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
<h2>{current_heading}</h2><section class="edition-grid current-editions" aria-label="R3.18">{''.join(current)}</section>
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
    for lang in ("en", "fr"):
        files[route(lang)] = render(lang)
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
    print("Verified and reconstructed seven original review documents.")


if __name__ == "__main__":
    main()
