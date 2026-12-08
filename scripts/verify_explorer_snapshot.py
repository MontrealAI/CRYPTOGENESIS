"""Check the public explorer artifact; no network or operational files are used."""
from base64 import b64encode
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urldefrag

from build_worldwide_docs import GUIDE_BASE
from worldwide_source_links import mutable_repository_path

from verify_worldwide_docs import verify as verify_worldwide

FILES = {"index.html", "fr.html", "style.css", "snapshot.json", "ledger.jsonl",
         "docs.html", "docs-fr.html", "docs.css", "docs-search.js", "interface-en.webp", "interface-fr.webp",
         "worldwide.html", "worldwide-fr.html", "worldwide.css", "worldwide-operator-kit.zip",
         "worldwide-operator-field-guide.pdf", "sovereign-civilization.webp", "verify-release.html",
         "validators.html", "validators-fr.html"}
REPOSITORY = "https://github.com/MontrealAI/CRYPTOGENESIS"
DOWNLOADS = REPOSITORY + "/releases"
FOUNDATION = "sovereign-foundation-v0.1.0-alpha.1"
FEATURED_RELEASE = "sovereign-testnet-v0.1.0-rc.13"
FEATURED_SOURCE = "8aa36391db8cadd0fc80e74527261f6de66e31f9"
FEATURED_CONSUMERS = REPOSITORY + "/actions/runs/47760299686"
TOPICS = {"start", "quick-start", "install", "wallet", "operate", "deploy", "developers", "agents", "assets",
          "money", "evolution", "security", "verify", "troubleshooting", "release"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.language = None
        self.links = set()
        self.source_links = []
        self.primary_links = []
        self.wordmarks = []
        self.ids = set()
        self.resources = set()
        self.topics = []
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
        if tag == "a" and "data-repo-source" in attrs:
            self.source_links.append((attrs["data-repo-source"], attrs.get("href", "")))
        if tag == "a" and "primary" in attrs.get("class", "").split():
            self.primary_links.append(attrs.get("href", ""))
        if tag == "a" and "wordmark" in attrs.get("class", "").split():
            self.wordmarks.append(attrs.get("aria-label", ""))
        if tag in {"script", "img"}:
            self.resources.add(attrs.get("src", ""))
        if "data-topic" in attrs:
            self.topics.append(attrs["data-topic"])

    def handle_data(self, data):
        if self.current_proof is not None:
            self.proofs[self.current_proof[1]] += data

    def handle_endtag(self, tag):
        if self.current_proof is not None and self.current_proof[0] == tag:
            self.current_proof = None


def require(condition, detail):
    if not condition:
        raise SystemExit(detail)


def verify_offline_release_page(base):
    html = (base / "verify-release.html").read_text(encoding="utf-8")
    hashes = {}
    for element in ("script", "style"):
        contents = re.findall(rf"<{element}>(.*?)</{element}>", html, flags=re.S)
        require(len(contents) == 1, f"Expected one embedded {element} in the offline verifier")
        hashes[element] = b64encode(hashlib.sha256(contents[0].encode()).digest()).decode()
    policy = ('<meta http-equiv="Content-Security-Policy" content="'
              f"default-src 'none'; script-src 'sha256-{hashes['script']}'; style-src 'sha256-{hashes['style']}'; "
              "base-uri 'none'; form-action 'none'; object-src 'none'\">")
    require(html.count(policy) == 1, "The offline verifier must pin its code and styles and deny network requests")


def verify_portal_sources(page, revisions):
    require(page.source_links and not any(mutable_repository_path(url) for url in page.links),
            "Public portal source links must identify immutable Git objects.")
    for path, href in page.source_links:
        require(urldefrag(href).url in {f"{REPOSITORY}/blob/{rev}/{quote(path)}" for rev in revisions},
                f"Portal source URL differs from its marked immutable target: {path}")


def verify_guides(base, lang, portal, alternate, explorer, revisions):
    page = Page()
    page.feed((base / portal).read_text(encoding="utf-8"))
    verify_portal_sources(page, revisions)
    require(page.language == lang and {alternate, explorer, "style.css", "docs.css"} <= page.links,
            f"Missing documentation navigation in {portal}")
    require(("worldwide.html" if lang == "en" else "worldwide-fr.html") in page.links, f"Missing deployment center in {portal}")
    require(page.primary_links == [f"{DOWNLOADS}/tag/{FEATURED_RELEASE}"],
            f"Primary download must open the current immutable release in {portal}")
    require({FEATURED_CONSUMERS,
             f"{REPOSITORY}/blob/{FEATURED_SOURCE}/docs/WALLET-{lang.upper()}.md"} <= page.links,
            f"Missing current release installation evidence or wallet guide in {portal}")
    require(page.wordmarks == ["Ω SOVEREIGN"], f"Accessible name must match the visible wordmark in {portal}")
    foundation_pages = {f"{DOWNLOADS}/tag/{FOUNDATION}", f"{REPOSITORY}/blob/{FOUNDATION}/docs/WALLET-{lang.upper()}.md"}
    require(foundation_pages <= page.links, f"Missing published Foundation installation path in {portal}")
    require(page.resources == {"docs-search.js", f"interface-{lang}.webp"}, f"Unexpected embedded resource in {portal}")
    require(set(page.topics) == TOPICS and len(page.topics) == len(TOPICS), f"Missing or duplicated topic in {portal}")
    for topic in TOPICS:
        family = "BUILD-AND-AGENTS" if topic in {"developers", "agents"} else "START-HERE"
        guide = f"{family}-{lang.upper()}.md"
        require(any(f"{REPOSITORY}/blob/{rev}/docs/{guide}#{topic}" in page.links for rev in revisions), f"Missing release guide {guide}#{topic}")
        body = (base.parent / "docs" / guide).read_text(encoding="utf-8")
        require(f'id="{topic}"' in body, f"Missing destination {guide}#{topic}")
    require(all(link[1:] in page.ids for link in page.links if link.startswith("#")), f"Broken anchor in {portal}")
    photo = (base / f"interface-{lang}.webp").read_bytes()
    require(photo[:4] == b"RIFF" and photo[8:12] == b"WEBP", f"Invalid screenshot in {portal}")


def verify(base):
    source_pin = json.loads((base.parent / "docs/worldwide/source-checkpoint.json").read_bytes())["source_commit"]
    revisions = (source_pin, GUIDE_BASE, FEATURED_SOURCE)
    files = list(base.iterdir())
    require({p.name for p in files} == FILES and all(
        p.is_file() and not p.is_symlink() for p in files
    ), "Explorer and documentation must contain only the explicitly listed public regular files.")
    artwork = (base / "sovereign-civilization.webp").read_bytes()
    require(artwork[:4] == b"RIFF" and artwork[8:12] == b"WEBP" and
            hashlib.sha256(artwork).hexdigest() == "f64ce951f796c4219f57e7f2e0c180480d6fec9d7605d556788af148306b4be8",
            "SOVEREIGN public hero must match the owner-provided artwork.")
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
        verify_portal_sources(page, revisions)
        portal = "docs.html" if lang == "en" else "docs-fr.html"
        other_portal = "docs-fr.html" if lang == "en" else "docs.html"
        require(page.language == lang and {"snapshot.json", "ledger.jsonl", "style.css", alternate, portal} <= page.links,
                f"Missing language or public file links in {filename}")
        require(page.resources == {"sovereign-civilization.webp"} and
                {"vision-title", "frontier-title", "breakthrough-title", "engines-title", "protocol-title", "archive"} <= page.ids and
                f"{DOWNLOADS}/tag/{FEATURED_RELEASE}" in page.links,
                f"Missing SOVEREIGN public presentation in {filename}")
        downloads = f"{DOWNLOADS}/download/{FEATURED_RELEASE}"
        verifier = "verify-release.html" if lang == "en" else "verify-release.html#fr"
        require(verifier in page.links, f"Missing localized offline release verifier link in {filename}")
        wallet = f"{downloads}/SOVEREIGN-WALLET-{FEATURED_SOURCE[:12]}"
        ubuntu = "UBUNTU-TESTNET-SERVICES.md" if lang == "en" else "UBUNTU-TESTNET-SERVICES-FR.md"
        notes = "english" if lang == "en" else "fran%C3%A7ais"
        recovery = ("recover-a-native-test-account-from-24-words" if lang == "en"
                    else "retrouver-un-compte-test-natif-avec-24-mots")
        docs = f"{REPOSITORY}/blob/{FEATURED_SOURCE}/docs"
        release_evidence = {f"{docs}/GENESIS-OMEGA-RC13.md#{notes}",
                            f"{docs}/WALLET-KEY-RC13.md#{recovery}", f"{downloads}/installed-wallet-keys.json"}
        require(release_evidence <= page.links, f"Missing localized RC.13 wallet evidence in {filename}")
        operator_links = {f"{downloads}/operator-deployment.zip",
                          f"{REPOSITORY}/blob/{FEATURED_SOURCE}/docs/{ubuntu}"}
        require({f"{wallet}.tar.gz", f"{wallet}-macos.zip", f"{wallet}-windows-x64.zip",
                 f"{downloads}/SHA256SUMS", f"{downloads}/SHA256SUMS.sigstore.json", FEATURED_CONSUMERS,
                 f"{REPOSITORY}/blob/{FEATURED_SOURCE}/docs/WALLET-{lang.upper()}.md"} <= page.links,
                f"Missing exact public wallet, signed manifest, or verification evidence in {filename}")
        worldwide = "worldwide.html" if lang == "en" else "worldwide-fr.html"
        operator = Page()
        operator.feed((base / worldwide).read_text(encoding="utf-8"))
        validators = "validators.html" if lang == "en" else "validators-fr.html"
        other_validators = "validators-fr.html" if lang == "en" else "validators.html"
        validator_page = Page()
        validator_page.feed((base / validators).read_text(encoding="utf-8"))
        operator_guide = f"{docs}/{ubuntu}"
        require(validators in page.links and validator_page.language == lang and
                {other_validators, worldwide, verifier, operator_guide, FEATURED_CONSUMERS,
                 f"{DOWNLOADS}/tag/{FEATURED_RELEASE}"} <= validator_page.links,
                f"Missing localized validator participation or evidence links for {lang}")
        require(operator_links <= page.links and operator_links | {FEATURED_CONSUMERS} <= operator.links,
                f"Missing current operator kit, Ubuntu guide, or installation evidence for {lang}")
        require(page.proofs == expected_proofs, f"Displayed evidence differs from snapshot in {filename}")
        require(page.wordmarks == ["Ω SOVEREIGN"], f"Accessible name must match the visible wordmark in {filename}")
        require(all(url[1:] in page.ids for url in page.links if url.startswith("#")),
                f"Broken page anchor in {filename}")
        require("https://github.com/MontrealAI/CRYPTOGENESIS/releases" in page.links,
                f"Missing public release downloads in {filename}")
        require("Network 001" in raw, f"Wrong explorer identity in {filename}")
        verify_guides(base, lang, portal, other_portal, filename, revisions)
    verify_offline_release_page(base)
    verify_worldwide(base)
    print(f"Verified the bilingual explorer, all documentation topics and archive {actual} at height {snapshot['height']}.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
