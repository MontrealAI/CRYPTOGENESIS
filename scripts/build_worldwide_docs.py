"""Build the bilingual Pages and offline deployment manuals from the Markdown sources."""

import argparse
import hashlib
import json
import posixpath
import re
import subprocess
import zlib
from html import escape, unescape
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urlsplit
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from worldwide_source_links import SourceLinks, mutable_repository_path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "explorer"
MANUALS = ROOT / "docs/worldwide"
CHAPTERS = (
    "START-HERE",
    "WORLDWIDE-DEPLOYMENT",
    "VALIDATOR-OPERATOR-GUIDE",
    "WITNESS-AND-ARCHIVE-GUIDE",
    "DISASTER-RECOVERY",
    "TROUBLESHOOTING",
    "PRODUCTION-COMMISSIONING",
    "CRYPTOGRAPHIC-EVOLUTION",
    "SECURITY-AND-THREAT-MODEL",
    "RELEASE-AND-SUPPORT-MATRIX",
)
PACKAGE = "worldwide-operator-kit.zip"
OPEN_ME = (
    "Installation: open sources/deploy/OPERATOR-START-HERE.md and use the exact release authorized for your site.\n"
    "Installation : ouvrez sources/deploy/OPERATOR-START-HERE.md et utilisez la version autorisée pour votre site.\n"
    "Field guides and historical examples: worldwide.html · Guides et exemples historiques : worldwide-fr.html.\n"
).encode("utf-8")
FIELD_GUIDE = "worldwide-operator-field-guide.pdf"
REPO = "https://github.com/MontrealAI/CRYPTOGENESIS"
GUIDE_BASE = "41115a5a4383d9f4aab3ba38b0ec492114fb5c22"
CSS = ("style.css", "worldwide.css", "docs-search.js")
PORTAL_PAGES = ("index.html", "fr.html", "docs.html", "docs-fr.html")
RESOURCES = (
    "docs/worldwide/BUILD.md",
    "docs/worldwide/SOURCE-LINKS.md",
    "docs/worldwide/source-checkpoint.json",
    "docs/worldwide/field-guide-release.json",
    "docs/worldwide/site-evidence-template.json",
    "scripts/build_worldwide_docs.py",
    "scripts/worldwide_source_links.py",
    "scripts/build_operator_field_guide.py",
    "scripts/verify_worldwide_docs.py",
    "scripts/qualify_worldwide_kit.py",
    "scripts/verify_operator_release.py",
    "README.md",
    "README.fr.md",
    "SECURITY.md",
    "examples/research-proposal.json",
    "docs/screenshots/wallet-desktop.png",
    "docs/screenshots/wallet-mobile-fr.png",
    "docs/agent-interfaces.v1.json",
    "cryptogenesis/__init__.py",
    "cryptogenesis/codec.py",
    "cryptogenesis/blockchain_integration.py",
    "tests/__init__.py",
    "tests/test_blockchain_integration.py",
    "qualification/blockchain_integration_baseline.py",
    "evidence/blockchain-integration/reference-replay.json",
    "evidence/blockchain-integration/installed-consumption.json",
    "examples/blockchain-integration/PROVENANCE.md",
    "examples/blockchain-integration/bitcoin-mainnet.json",
    "examples/blockchain-integration/ethereum-mainnet.json",
    "examples/blockchain-integration/solana-mainnet.json",
    "evidence/populated-performance-41115a5.json",
    "docs/evidence/populated-frontier-local-run.json",
    "docs/evidence/sponsor-bound-capacity-local.json",
    "docs/evidence/ubuntu-systemd-backup/rc6-original-failure.json",
    "docs/evidence/ubuntu-systemd-backup/guest-materials.json",
    "docs/evidence/ubuntu-systemd-backup/rc6-manual-restore.json",
    "docs/evidence/ubuntu-systemd-backup/RC6_Backup_Override.py",
    "docs/evidence/ubuntu-systemd-backup/rc6-cold-drop-in-render.json",
    "docs/evidence/ubuntu-systemd-backup/original-hourly-failure.json",
    "docs/evidence/ubuntu-systemd-backup/override-hourly-first-snapshot.json",
    "docs/evidence/ubuntu-systemd-backup/first-scheduled-backups.json",
    "docs/evidence/ubuntu-systemd-backup/full-system-guest.json",
    "docs/evidence/ubuntu-systemd-backup/correction-verification.json",
    "docs/evidence/ubuntu-systemd-backup/source-correction.patch",
    "docs/evidence/ubuntu-systemd-backup/candidate-public-source.json",
    "evidence/worldwide-operator-selector-rc5.json",
    "qualification/frontier_capture_certificate.schema.json",
    "sovereign_compute/omega-asset.schema.json",
    "deploy/cryptogenesis-native-peer@.service",
    "deploy/sovereign-testnet-watch@.service.in",
    "deploy/sovereign-testnet-backup@.service.in",
    "deploy/sovereign-testnet-backup@.timer",
    "deploy/OPERATOR-START-HERE.md",
)
ASSESSMENT_FILES = (
    "cryptogenesis_assess.py",
    "qualify.py",
    "QUALIFICATION-PLAN.md",
    "qualification.json",
    "pyproject.toml",
    "input-schemas.json",
    "examples/inventory.json",
    "examples/policy.json",
    "examples/public-signature-transcripts.json",
    "examples/records-altered.json",
    "examples/records-before.json",
    "examples/records-recovered.json",
)
LANGUAGES = {
    "EN": (
        "Worldwide deployment center",
        "Français",
        "Filter deployment paths",
        "Paths shown",
        "No paths match. Clear the search to see all paths.",
        "Skip to the guide",
        "Download the offline kit",
        "Documentation",
        "Guide and language",
        "Scrollable table",
    ),
    "FR": (
        "Centre de déploiement international",
        "English",
        "Filtrer les parcours",
        "Parcours affichés",
        "Aucun parcours. Effacez la recherche pour les revoir.",
        "Aller au guide",
        "Télécharger le kit hors ligne",
        "Documentation",
        "Guide et langue",
        "Tableau défilable",
    ),
}
HREF = re.compile(r'(?P<attribute>href|src)="(?P<value>[^"]+)"')
URL_MD = re.compile(r"\[[^\]\n]+\]\(([^)\s]+)\)")


def files_for(language):
    return [MANUALS / f"{name}-{language}.md" for name in CHAPTERS]


def source_digest(paths):
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(p.relative_to(ROOT).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def tidy_target(parent, target):
    parsed = urlsplit(unescape(target))
    if parsed.scheme or parsed.netloc or not parsed.path:
        return None, parsed.fragment
    path = (parent / parsed.path).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"path leaves repository in {parent}: {target}")
    return path, parsed.fragment


def guide_sources():
    selected = {ROOT / "SECURITY.md"}
    for code in LANGUAGES:
        for chapter in files_for(code):
            for value in URL_MD.findall(chapter.read_text()):
                path, _ = tidy_target(chapter.parent, value)
                if path is not None and path.parent != MANUALS and path.suffix == ".md":
                    if not path.is_file():
                        raise FileNotFoundError(f"Required deployment guide: {path.relative_to(ROOT)}")
                    selected.add(path)
    return sorted(selected)


def fragment(path):
    return subprocess.run(
        ["pandoc", "--from=gfm+raw_html", "--to=html5", "--wrap=none", "--no-highlight", str(path)],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    ).stdout


def observed_operator_releases():
    """Read the completed installation receipts that can appear in the public matrix."""
    records = {}
    for path in sorted((ROOT / "evidence").glob("worldwide-operator-selector-rc[567].json")):
        installed = json.loads(path.read_bytes())["observed_installation"]
        release = installed["release"]
        number = path.stem[-1]
        tag = f"sovereign-testnet-v0.1.0-rc.{number}"
        if (
            release["tag"] != tag
            or release["status"] != "downloads-verified-before-installation"
            or type(release["immutable_release_id"]) is not int
            or release["immutable_release_id"] <= 0
            or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", release["published_at"])
            or not re.fullmatch("[0-9a-f]{40}", release["source_sha"])
            or not re.fullmatch("[0-9a-f]{64}", release["manifest_sha256"])
            or installed["outcome"] != "wheel installed and provider diagnostic passed"
            or set(installed["required_suites"]) != {"ml-dsa-65", "slh-dsa-sha2-128f"}
        ):
            raise ValueError(f"incomplete operator publication receipt: {path.name}")
        bundle = path.with_suffix(".zip")
        if bundle.exists():
            with ZipFile(bundle) as evidence:
                install = json.loads(evidence.read("operator-installation.json"))
                carried = install["release"]
                if (
                    install["outcome"] != installed["outcome"]
                    or any(
                        carried[field] != release[field]
                        for field in ("tag", "source_sha", "manifest_sha256", "immutable_release_id")
                    )
                    or hashlib.sha256(evidence.read("SHA256SUMS")).hexdigest()
                    != release["manifest_sha256"]
                ):
                    raise ValueError(
                        f"public operator evidence belongs to another release: {bundle.name}"
                    )
        records[path] = release
    return records


TABLE_START = "<!-- installed-release-receipts -->"
TABLE_END = "<!-- /installed-release-receipts -->"


def release_table(language, records):
    headings = ("Published tag (UTC)", "Source commit", "Manifest SHA-256", "Operator receipt")
    label = "Wheel and provider"
    if language == "FR":
        headings = (
            "Étiquette publiée (UTC)",
            "Révision source",
            "SHA-256 du manifeste",
            "Reçu d’exploitation",
        )
        label = "Paquet et fournisseur"
    rows = ["| " + " | ".join(headings) + " |", "|---|---|---|---|"]
    for path, release in records.items():
        tag = release["tag"]
        link = "../../" + path.relative_to(ROOT).as_posix()
        receipt_link = f"[{label}]({link})"
        bundle = path.with_suffix(".zip")
        if bundle.is_file():
            archive_link = "../../" + bundle.relative_to(ROOT).as_posix()
            archive_label = "Replay evidence (ZIP)" if language == "EN" else "Preuves de rejeu (ZIP)"
            receipt_link += f" · [{archive_label}]({archive_link})"
        rows.append(
            f"| [{tag}]({REPO}/releases/tag/{tag}) · {release['published_at']} | "
            f"`{release['source_sha']}` | `{release['manifest_sha256']}` | {receipt_link} |"
        )
    return "\n\n" + "\n".join(rows) + "\n\n"


def synchronize_release_tables(records):
    for language in LANGUAGES:
        path = MANUALS / f"RELEASE-AND-SUPPORT-MATRIX-{language}.md"
        source = path.read_text(encoding="utf-8")
        prefix, content = source.split(TABLE_START)
        _, suffix = content.split(TABLE_END)
        revised = prefix + TABLE_START + release_table(language, records) + TABLE_END + suffix
        if revised != source:
            path.write_text(revised, encoding="utf-8")


def pin_portal_sources(source_links):
    for name in PORTAL_PAGES:
        page_path = PAGES / name
        original = page_path.read_text(encoding="utf-8")

        def replace(anchor, source=page_path):
            tag = anchor[0]
            href = re.search(r'\bhref="([^"]+)"', tag)
            if not href:
                return tag
            url = unescape(href[1])
            marked = re.search(r'\bdata-repo-source="([^"]+)"', tag)
            mutable = mutable_repository_path(url)
            if not (marked or mutable):
                return tag
            relative = unescape(marked[1]) if marked else mutable[0]
            target = (ROOT / relative).resolve()
            if not target.is_relative_to(ROOT):
                raise ValueError(f"portal link leaves the repository: {relative}")
            pinned = source_links.url(target, source)
            anchor_id = urlsplit(url).fragment
            if anchor_id:
                pinned += "#" + anchor_id
            tag = tag[: href.start(1)] + escape(pinned, quote=True) + tag[href.end(1) :]
            return tag if marked else tag[:-1] + f' data-repo-source="{escape(relative, quote=True)}">'

        updated = re.sub(r"<a\b[^>]*>", replace, original)
        if updated != original:
            page_path.write_text(updated, encoding="utf-8")


def link_targets(body, source, language, *, offline, supplements, location, resources, source_links):
    def change(m):
        url = unescape(m["value"])
        mutable = mutable_repository_path(url)
        if mutable:
            path = (ROOT / mutable[0]).resolve()
            if not path.is_relative_to(ROOT):
                raise ValueError(f"repository link leaves the checkout: {url}")
            anchor = mutable[1]
        else:
            path, anchor = tidy_target(source.parent, url)
        if path is None:
            return m.group()
        if not path.exists():
            href = source_links.url(path, source)
        elif path.parent == MANUALS and path.stem.rsplit("-", 1)[0] in CHAPTERS:
            lang = path.stem.rsplit("-", 1)[1]
            anchor = anchor or path.stem.rsplit("-", 1)[0].lower()
            targetfile = "worldwide.html" if lang == "EN" else "worldwide-fr.html"
            href = (
                ""
                if location == targetfile
                else posixpath.relpath(targetfile, posixpath.dirname(location) or ".")
            )
        elif offline and path in supplements:
            targetfile = "guides/" + path.stem + ".html"
            href = posixpath.relpath(targetfile, posixpath.dirname(location) or ".")
        elif offline and path.is_dir() and any(p.is_relative_to(path) for p in resources):
            targetfile = (Path("sources") / path.relative_to(ROOT) / "index.html").as_posix()
            href = posixpath.relpath(targetfile, posixpath.dirname(location) or ".")
        elif offline and path in resources:
            targetfile = "sources/" + path.relative_to(ROOT).as_posix()
            href = posixpath.relpath(targetfile, posixpath.dirname(location) or ".")
        else:
            href = source_links.url(path, source)
        if anchor:
            href += "#" + quote(anchor, safe=":-_")
        return f'{m["attribute"]}="{escape(href, quote=True)}"'

    return HREF.sub(change, body)


def wrap(language, title, body, styles, scripts="", *, meta=""):
    return (
        f'<!doctype html>\n<html lang="{language.lower()}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'self'; script-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'\">"
        f"{meta}<title>{escape(title)} · SOVEREIGN Ω</title>{styles}{scripts}</head><body>{body}</body></html>\n"
    )


def page(language, converted, offline, supplements, resources, source_links):
    title, alt, search, count, empty, skip, download, docs, nav_name, table = LANGUAGES[language]
    filename = "worldwide.html" if language == "EN" else "worldwide-fr.html"
    alternate = "worldwide-fr.html" if language == "EN" else "worldwide.html"
    if offline:
        docs = "Editable guide" if language == "EN" else "Guide modifiable"
    portal = (
        ("docs.html" if language == "EN" else "docs-fr.html")
        if not offline
        else "sources/docs/worldwide/START-HERE-" + language + ".md"
    )
    chapters = []
    for stem, path in zip(CHAPTERS, files_for(language)):
        content = link_targets(
            converted[path],
            path,
            language,
            offline=offline,
            supplements=supplements,
            location=filename,
            resources=resources,
            source_links=source_links,
        )
        content = re.sub(r'<h([1-6]) id="[^"]*">', r"<h\1>", content)
        content = content.replace(f'<a id="{stem.lower()}"></a>', "")
        if chapters:
            content = re.sub(r"<(/?)h([1-5])>", lambda m: f"<{m[1]}h{int(m[2]) + 1}>", content)
        content = content.replace(
            "<table>", f'<div class="table-wrap" tabindex="0" role="region" aria-label="{table}"><table>'
        ).replace("</table>", "</table></div>")
        if "<!-- routes -->" in content:
            before, rest = content.split("<!-- routes -->")
            routes, after = rest.split("<!-- /routes -->")
            routes = routes.replace("<li>", "<li data-topic>")
            controls = f'<div id="search-controls" hidden><label for="topic-search">{search}</label><input type="search" id="topic-search" autocomplete="off"></div><p id="search-status" aria-live="polite" data-count="{count}" data-empty="{empty}"></p>'
            content = (
                before
                + controls
                + '<nav class="topic-group" aria-label="'
                + search
                + '">'
                + routes
                + "</nav>"
                + after
            )
        chapters.append(f'<section id="{stem.lower()}" class="chapter">{content}</section>')
    kitlink = "" if offline else f'<a href="{PACKAGE}" download>{download}</a>'
    field_label = "Field guide (PDF)" if language == "EN" else "Guide de terrain (PDF)"
    body = (
        f'<a class="skip" href="#main">{skip}</a><header><div class="wrap topbar"><span class="wordmark">'
        f'<span aria-hidden="true">Ω</span> SOVEREIGN</span><nav aria-label="{nav_name}"><a href="{portal}">{docs}</a>'
        f'<a href="{FIELD_GUIDE}">{field_label}</a>{kitlink}<a href="{alternate}" lang="{"fr" if language == "EN" else "en"}">{alt}</a></nav></div></header>'
        f'<main id="main" class="wrap">{"".join(chapters)}</main>'
    )
    meta = f'<meta name="source-sha256" content="{source_digest(files_for(language))}">'
    styles = '<link rel="stylesheet" href="style.css"><link rel="stylesheet" href="worldwide.css">'
    return wrap(
        language, title, body, styles, '<script defer src="docs-search.js"></script>', meta=meta
    ).encode()


def assessment_sources():
    assessment = ROOT / "portable/cryptogenesis_assess"
    public = {assessment / name for name in ASSESSMENT_FILES}
    inventory = json.loads((assessment / "examples/inventory.json").read_bytes())
    receipts = {digest for asset in inventory["assets"] for digest in asset["evidence"].values()}

    def fixture(digest):
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("invalid public assessment fixture name")
        path = assessment / "examples/evidence" / digest
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"public assessment fixture digest mismatch: {digest}")
        return path

    for digest in receipts:
        record = fixture(digest)
        public.add(record)
        public.add(fixture(json.loads(record.read_bytes())["artifact_sha256"]))
    return public


def supplemental_guide(p, converted, supplements, resources, source_links):
    name = "guides/" + p.stem + ".html"
    language = "FR" if p.stem.endswith("-FR") else "EN"
    content = link_targets(
        converted,
        p,
        language,
        offline=True,
        supplements=supplements,
        location=name,
        resources=resources,
        source_links=source_links,
    )
    title = p.read_text().splitlines()[0].lstrip("# ").strip()
    back = "worldwide-fr.html" if language == "FR" else "worldwide.html"
    body = f'<main class="wrap supplemental"><a href="../{back}">{LANGUAGES[language][0]}</a>{content}</main>'
    return wrap(
        language,
        title,
        body,
        '<link rel="stylesheet" href="../style.css"><link rel="stylesheet" href="../worldwide.css">',
    ).encode()


def build():
    releases = observed_operator_releases()
    synchronize_release_tables(releases)
    checkpoint = json.loads((MANUALS / "source-checkpoint.json").read_bytes())["source_commit"]
    source_links = SourceLinks(ROOT, checkpoint, GUIDE_BASE)
    pin_portal_sources(source_links)
    supplements = guide_sources()
    all_core = [p for lang in LANGUAGES for p in files_for(lang)]
    converted = {p: fragment(p) for p in all_core + supplements}
    resources = {ROOT / p for p in RESOURCES} | set(all_core) | set(supplements)
    resources.update(assessment_sources())
    resources.update(releases)
    resources.update(path.with_suffix(".zip") for path in releases if path.with_suffix(".zip").is_file())
    files = {}
    for p in resources:
        files["sources/" + p.relative_to(ROOT).as_posix()] = p.read_bytes()
    for name in (*CSS, FIELD_GUIDE):
        files[name] = (PAGES / name).read_bytes()
    for lang in LANGUAGES:
        fn = "worldwide.html" if lang == "EN" else "worldwide-fr.html"
        (PAGES / fn).write_bytes(page(lang, converted, False, supplements, resources, source_links))
        files[fn] = page(lang, converted, True, supplements, resources, source_links)
    for p in supplements:
        name = "guides/" + p.stem + ".html"
        files[name] = supplemental_guide(p, converted[p], supplements, resources, source_links)
    inputs = resources | {PAGES / name for name in (*CSS, FIELD_GUIDE, *PORTAL_PAGES)}
    manifest = {
        "generation": "SOVEREIGN worldwide deployment center v1",
        "worked_release": "2804e9019a705b4ba2ef26cc6242256f7c985040",
        "guide_base": GUIDE_BASE,
        "public_source_checkpoint": checkpoint,
        "zip_deflate": {"level": 9, "zlib": zlib.ZLIB_RUNTIME_VERSION},
        "pandoc": subprocess.run(
            ["pandoc", "--version"], check=True, capture_output=True, text=True
        ).stdout.splitlines()[0],
        "sha256": {
            p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(inputs)
        },
    }
    directories = {ancestor for p in resources for ancestor in p.parents if ancestor.is_relative_to(ROOT)}
    for directory in directories:
        relative = directory.relative_to(ROOT)
        entries = [(p.name, p.name) for p in resources if p.parent == directory]
        entries.extend((p.name, p.name + "/index.html") for p in directories if p.parent == directory)
        links = "".join(
            f'<li><a href="{quote(href)}">{escape(name)}</a></li>' for name, href in sorted(entries)
        )
        title = relative.as_posix() if directory != ROOT else "Sources"
        body = f"<main><h1>{escape(title)}</h1><ul>{links}</ul></main>"
        files[(Path("sources") / relative / "index.html").as_posix()] = wrap(
            "EN", title, body, ""
        ).encode()
    files["BUILD-INPUTS.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    files["OPEN-ME.txt"] = OPEN_ME
    write_package(files)


def write_package(files):
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())
    ).encode()
    stream = BytesIO()
    with ZipFile(stream, "w", compression=ZIP_DEFLATED, compresslevel=9) as output:
        for name, data in sorted(files.items()):
            member = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            output.writestr(member, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    (PAGES / PACKAGE).write_bytes(stream.getvalue())


def refresh_installation_guides():
    """Update current installation routes without rebuilding historical guides and the portal."""
    base = "5a471ad67521d222e5bade691b3a8c0a8c8e132e"
    original = subprocess.check_output(["git", "-C", str(ROOT), "show", f"{base}:explorer/{PACKAGE}"])
    with ZipFile(BytesIO(original)) as package:
        files = {name: package.read(name) for name in package.namelist() if name != "SHA256SUMS"}
    inputs = json.loads(files["BUILD-INPUTS.json"])
    pandoc = subprocess.check_output(["pandoc", "--version"], text=True).splitlines()[0]
    inputs["pandoc"] = pandoc
    inputs["zip_deflate"]["zlib"] = zlib.ZLIB_RUNTIME_VERSION
    source_links = SourceLinks(ROOT, inputs["public_source_checkpoint"], GUIDE_BASE)
    supplements = guide_sources()
    resources = {ROOT / rel for rel in inputs["sha256"] if "sources/" + rel in files}
    runbooks = ("docs/UBUNTU-TESTNET-SERVICES.md", "docs/UBUNTU-TESTNET-SERVICES-FR.md")
    for rel in runbooks:
        path = ROOT / rel
        files[f"guides/{path.stem}.html"] = supplemental_guide(
            path, fragment(path), supplements, resources, source_links
        )
    for rel in (
        "deploy/OPERATOR-START-HERE.md", "scripts/verify_operator_release.py",
        *runbooks, "docs/worldwide/BUILD.md", "scripts/build_worldwide_docs.py",
    ):
        data = (ROOT / rel).read_bytes()
        files["sources/" + rel] = data
        inputs["sha256"][rel] = hashlib.sha256(data).hexdigest()
    files["BUILD-INPUTS.json"] = (json.dumps(inputs, indent=2, sort_keys=True) + "\n").encode()
    write_package(files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--prepare-release-tables",
        action="store_true",
        help="refresh editable release tables before committing a public source checkpoint",
    )
    modes.add_argument("--refresh-installation-guides", action="store_true",
                       help="rebuild the RC.13 offline kit from its frozen guide and portal baseline")
    args = parser.parse_args()
    if args.refresh_installation_guides:
        refresh_installation_guides()
    elif args.prepare_release_tables:
        synchronize_release_tables(observed_operator_releases())
    else:
        build()
