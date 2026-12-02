"""Check the public explorer artifact; no network or operational files are used."""
import hashlib
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

FILES = {"index.html", "fr.html", "style.css", "snapshot.json", "ledger.jsonl"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.language = None
        self.links = set()
        self.ids = set()
        self.proofs = {}
        self.current_proof = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            require(attrs["id"] not in self.ids, f"Duplicate page anchor {attrs['id']}")
            self.ids.add(attrs["id"])
        if "data-proof" in attrs:
            name = attrs["data-proof"]
            require(name not in self.proofs and self.current_proof is None,
                    f"Duplicate or nested proof field {name}")
            self.current_proof = (tag, name)
            self.proofs[name] = ""
        if tag == "html":
            self.language = attrs.get("lang")
        if tag in {"a", "link"}:
            self.links.add(attrs.get("href", ""))

    def handle_data(self, data):
        if self.current_proof is not None:
            self.proofs[self.current_proof[1]] += data

    def handle_endtag(self, tag):
        if self.current_proof is not None and self.current_proof[0] == tag:
            self.current_proof = None


def require(condition, detail):
    if not condition:
        raise SystemExit(detail)


def verify(base):
    files = list(base.iterdir())
    require({p.name for p in files} == FILES and all(
        p.is_file() and not p.is_symlink() for p in files
    ), "Explorer must contain exactly the five expected public regular files.")
    snapshot = json.loads((base / "snapshot.json").read_bytes())
    require(snapshot.get("schema") == "sovereign-network-001/snapshot/1", "Unexpected snapshot schema")
    require(snapshot.get("valueless") is True and snapshot.get("single_host") is True,
            "Do not publish other network profiles with this workflow")
    require(snapshot.get("network") == "SOVEREIGN Ω · Network 001"
            and snapshot.get("profile") == "pq-only-valueless-v1", "Unexpected network identity")
    require(type(snapshot.get("height")) is int and snapshot["height"] >= 0, "Invalid height")
    actual = hashlib.sha256((base / "ledger.jsonl").read_bytes()).hexdigest()
    require(actual == snapshot.get("archive_sha256"), "Archive SHA-256 does not match snapshot.")
    expected_proofs = {
        "height": str(snapshot["height"]),
        "quorum": f"{snapshot['quorum']} / {snapshot['validator_count']}",
        **{key: snapshot[key] for key in ("archive_sha256", "chain_id", "tip")},
        **{f"block-{block['height']}": block["id"] for block in snapshot["blocks"]},
    }
    for filename, lang, alternate in (("index.html", "en", "fr.html"), ("fr.html", "fr", "index.html")):
        raw = (base / filename).read_text(encoding="utf-8")
        page = Page()
        page.feed(raw)
        require(page.language == lang and {"snapshot.json", "ledger.jsonl", "style.css", alternate} <= page.links,
                f"Missing language or public file links in {filename}")
        require(page.proofs == expected_proofs, f"Displayed evidence differs from snapshot in {filename}")
        require(all(url[1:] in page.ids for url in page.links if url.startswith("#")),
                f"Broken page anchor in {filename}")
        require("https://github.com/MontrealAI/CRYPTOGENESIS/releases" in page.links,
                f"Missing public release downloads in {filename}")
        require("Network 001" in raw, f"Wrong explorer identity in {filename}")
    print(f"Verified both language pages and archive {actual} at height {snapshot['height']}.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
