"""Check the public deployment center, exact command parity and offline routes without network access."""

import hashlib
import json
import posixpath
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

from build_worldwide_docs import (
    CHAPTERS,
    FIELD_GUIDE,
    LANGUAGES,
    PACKAGE,
    files_for,
    guide_sources,
    source_digest,
)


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
        inputs = json.loads(package.read("BUILD-INPUTS.json"))["sha256"]
        for path, digest in inputs.items():
            if hashlib.sha256((base.parent / path).read_bytes()).hexdigest() != digest:
                raise ValueError(f"documentation generation input changed: {path}")
        for name in names:
            if name.startswith("/") or ".." in Path(name).parts:
                raise ValueError(f"unsafe offline member {name}")
            if name.startswith("sources/") and not name.endswith("/index.html"):
                rel = Path(name).relative_to("sources")
                if (base.parent / rel).read_bytes() != package.read(name):
                    raise ValueError(f"stale offline source {rel}")
        for p in guide_sources():
            if "guides/" + p.stem + ".html" not in names:
                raise ValueError(f"missing offline supporting guide: {p.name}")
        for lang in LANGUAGES:
            fn = "worldwide.html" if lang == "EN" else "worldwide-fr.html"
            digest = source_digest(files_for(lang))
            for data in (package.read(fn), (base / fn).read_bytes()):
                parsed = Page(data)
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
