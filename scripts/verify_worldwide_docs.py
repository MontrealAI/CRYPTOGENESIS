"""Check the public deployment center, exact command parity and offline routes without network access."""

import hashlib
import json
import posixpath
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

from build_worldwide_docs import (
    CHAPTERS,
    FIELD_GUIDE,
    GUIDE_BASE,
    LANGUAGES,
    PACKAGE,
    TABLE_END,
    TABLE_START,
    files_for,
    guide_sources,
    observed_operator_releases,
    release_table,
    source_digest,
)
from worldwide_source_links import mutable_repository_path


class Page(HTMLParser):
    def __init__(self, data):
        super().__init__()
        self.language = self.digest = None
        self.ids, self.links, self.routes = set(), [], []
        self.feed(data.decode("utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "html":
            self.language = values.get("lang")
        if tag == "meta" and values.get("name") == "source-sha256":
            self.digest = values.get("content")
        if "id" in values:
            if values["id"] in self.ids:
                raise ValueError(f"duplicate HTML ID: {values['id']}")
            self.ids.add(values["id"])
        if tag in {"a", "link", "img", "script"}:
            self.links.append(values.get("href", values.get("src", "")))
        if "data-topic" in values:
            self.routes.append(1)


# These published guides and entry points retain their exact checkpoint bytes in the offline kit.
ARCHIVED_DOCUMENTATION = {
    "deploy/OPERATOR-START-HERE.md",
    "README.md", "README.fr.md", "SECURITY.md", "docs/SOVEREIGN-GATES.md",
    "scripts/verify_worldwide_docs.py", "scripts/verify_operator_release.py",
    "docs/START-HERE-EN.md", "docs/START-HERE-FR.md",
    "docs/WALLET-EN.md", "docs/WALLET-FR.md",
    "docs/BUILD-AND-AGENTS-EN.md", "docs/BUILD-AND-AGENTS-FR.md",
    "docs/UBUNTU-TESTNET-SERVICES.md", "docs/UBUNTU-TESTNET-SERVICES-FR.md",
    "docs/UNIVERSAL-PROGRAMMABILITY.md", "docs/UNIVERSAL-PROGRAMMABILITY-FR.md",
}


# The public landing pages and guide directory can evolve independently of the issued kit.
# These archived inputs are bound to the exact immutable RC.9 source.
ARCHIVED_PORTAL_INPUTS = {
    "explorer/index.html", "explorer/fr.html", "explorer/style.css",
    "explorer/docs.html", "explorer/docs-fr.html",
}
ARCHIVED_PORTAL_SOURCE = "055de3aea48d240a2f9cda152abfc3b7a31acbed"
ARCHIVED_CODEC_SOURCE = "491a388868f0f48c90899f6fe6c48d954e8394de"


def checked_input(root, relative, digest, checkpoint):
    path = root / relative
    if Path(relative).is_absolute() or ".." in Path(relative).parts or path.resolve() != root.resolve() / relative:
        raise ValueError(f"unsafe documentation source: {relative}")
    raw = path.read_bytes()
    archived_source = ARCHIVED_PORTAL_SOURCE if relative in ARCHIVED_PORTAL_INPUTS else None
    if relative == "cryptogenesis/codec.py":
        archived_source = ARCHIVED_CODEC_SOURCE
    if archived_source and hashlib.sha256(raw).hexdigest() != digest:
        result = subprocess.run(
            ["git", "-C", str(root), "cat-file", "blob", f"{archived_source}:{relative}"],
            capture_output=True, check=False,
        )
        if result.returncode:
            raise ValueError(f"missing immutable guide input; fetch {archived_source} before verification")
        raw = result.stdout
    if hashlib.sha256(raw).hexdigest() != digest and relative in ARCHIVED_DOCUMENTATION:
        if not re.fullmatch(r"[0-9a-f]{40}", checkpoint):
            raise ValueError("invalid documentation checkpoint")
        result = subprocess.run(["git", "-C", str(root), "cat-file", "blob", f"{checkpoint}:{relative}"],
                                capture_output=True, check=False)
        if result.returncode:
            raise ValueError(f"missing immutable documentation input; fetch {checkpoint} before verification")
        raw = result.stdout
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"documentation generation input changed: {relative}")
    return raw


def verify(base):
    core_pages = {}
    en, fr = files_for("EN"), files_for("FR")
    anchors = lambda path: re.findall(r'<a id="([^"]+)"></a>', path.read_text())
    commands = lambda path: re.findall(r"```bash\n(.*?)\n```", path.read_text(), re.DOTALL)
    for left, right in zip(en, fr):
        if anchors(left) != anchors(right) or commands(left) != commands(right):
            raise ValueError(f"translation anchors or runnable commands differ: {left.name}")
    with ZipFile(base / PACKAGE) as package:
        names = set(package.namelist())
        if len(names) != len(package.namelist()) or package.testzip():
            raise ValueError("offline ZIP has duplicate or corrupt entries")
        pdf = (base / FIELD_GUIDE).read_bytes()
        if not pdf.startswith(b"%PDF-") or package.read(FIELD_GUIDE) != pdf:
            raise ValueError("the printed field guide must match the public PDF")
        sums = {
            name: d
            for d, name in (
                line.split("  ", 1) for line in package.read("SHA256SUMS").decode().splitlines()
            )
        }
        if set(sums) != names - {"SHA256SUMS"} or any(
            hashlib.sha256(package.read(name)).hexdigest() != d for name, d in sums.items()
        ):
            raise ValueError("offline package manifest differs")
        manifest = json.loads(package.read("BUILD-INPUTS.json"))
        checkpoint = json.loads((base.parent / "docs/worldwide/source-checkpoint.json").read_bytes())["source_commit"]
        if manifest["public_source_checkpoint"] != checkpoint or manifest["guide_base"] != GUIDE_BASE:
            raise ValueError("public source snapshots differ from the reviewed authoring inputs")
        inputs = manifest["sha256"]
        verified_inputs = {path: checked_input(base.parent, path, digest, checkpoint) for path, digest in inputs.items()}
        for name in names:
            if name.startswith("/") or ".." in Path(name).parts:
                raise ValueError(f"unsafe offline member {name}")
            if name.startswith("sources/") and not name.endswith("/index.html"):
                rel = Path(name).relative_to("sources")
                if verified_inputs.get(rel.as_posix()) != package.read(name):
                    raise ValueError(f"stale offline source {rel}")
        for p in guide_sources():
            if "guides/" + p.stem + ".html" not in names:
                raise ValueError(f"missing offline supporting guide: {p.name}")
        records = observed_operator_releases()
        for lang in LANGUAGES:
            fn = "worldwide.html" if lang == "EN" else "worldwide-fr.html"
            digest = source_digest(files_for(lang))
            source_matrix = (
                base.parent / "docs/worldwide" / f"RELEASE-AND-SUPPORT-MATRIX-{lang}.md"
            ).read_text(encoding="utf-8")
            if TABLE_START + release_table(lang, records) + TABLE_END not in source_matrix:
                raise ValueError(
                    f"operator rows differ from the installation receipts in the editable {lang} matrix"
                )
            for offline, data in ((True, package.read(fn)), (False, (base / fn).read_bytes())):
                parsed = Page(data)
                if any(mutable_repository_path(url) for url in parsed.links):
                    raise ValueError(f"mutable repository link in {fn}")
                rows = data.decode("utf-8").split(TABLE_START)[1].split(TABLE_END)[0]
                for path, release in records.items():
                    reference = (
                        "sources/" + path.relative_to(base.parent.resolve()).as_posix()
                        if offline
                        else path.name
                    )
                    if any(
                        value not in rows
                        for value in (
                            release["tag"],
                            release["source_sha"],
                            release["manifest_sha256"],
                            reference,
                        )
                    ):
                        raise ValueError(f"missing operator publication receipt in {fn}: {path.name}")
                if (
                    parsed.language != lang.lower()
                    or parsed.digest != digest
                    or len(parsed.routes) != 13
                    or FIELD_GUIDE not in parsed.links
                ):
                    raise ValueError(f"language, version or task navigation differs: {fn}")
                wanted = {"main", "topic-search", "search-status"} | {
                    i for p in files_for(lang) for i in anchors(p)
                }
                if not wanted <= parsed.ids:
                    raise ValueError(f"missing deployment anchors: {wanted - parsed.ids}")
            core_pages[fn] = Page(package.read(fn))
        pages = {
            name: (core_pages[name] if name in core_pages else Page(package.read(name)))
            for name in names
            if name.endswith(".html")
        }
        for name, page in pages.items():
            for url in page.links:
                if mutable_repository_path(url):
                    raise ValueError(f"mutable repository link in {name}: {url}")
                u = urlsplit(url)
                if u.scheme or u.netloc:
                    continue
                target = (
                    posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(u.path)))
                    if u.path
                    else name
                )
                if target not in names:
                    raise ValueError(f"missing offline file: {name} -> {url}")
                if u.fragment and target in pages and unquote(u.fragment) not in pages[target].ids:
                    raise ValueError(f"missing offline route: {name} -> {url}")
    print(
        f"Verified {len(CHAPTERS)} bilingual deployment chapters, 26 task routes, paired commands and {len(names)} offline members."
    )


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path,
                        default=Path(__file__).resolve().parents[1] / "explorer",
                        help="directory containing the generated pages and offline kit")
    verify(parser.parse_args().directory.resolve())
