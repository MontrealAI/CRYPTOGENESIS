"""Inspect the finished release directory against a trusted digest of SHA256SUMS.

Compares both packages, offline resources, hosted pages, CSP, dependency notices
and actual worker messages. Node exercises the verifier without a DOM. Rendering,
assistive technology and physical devices require separate tests.
"""
from argparse import ArgumentParser
from base64 import b64decode, b64encode
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ARCHIVE = "TEST-Y-H15.zip"
PIN = "c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d"


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return sha256(data).hexdigest()


def inventory(items):
    rows = items["SHA256SUMS"].decode().splitlines()
    expected = {name: sha(raw) for name, raw in items.items() if name != "SHA256SUMS"}
    check(sorted(rows) == sorted(f"{digest}  {name}" for name, digest in expected.items()), "file inventory")


def unpack(raw):
    with ZipFile(BytesIO(raw)) as pkg:
        files = {name: pkg.read(name) for name in pkg.namelist()}
        check(len(files) == len(pkg.namelist()), "duplicate members")
        inventory(files)
        del files["SHA256SUMS"]
        return files


def inspect(page, offline, target, files):
    html = page.decode("utf-8")
    script, = re.findall(r"<script>(.*?)</script>", html, re.S)
    css, = re.findall(r"<style>(.*?)</style>", html, re.S)
    for name, source in [("script", script), ("style", css)]:
        digest = b64encode(sha256(source.encode()).digest()).decode()
        check(source and f"{name}-src 'sha256-{digest}'" in html, f"{name} policy")
    check(("connect-src 'none'" if offline else "connect-src 'self'") in html, "network policy")
    data, body, task = script.splitlines()[:3]
    options, embedded, verifier = [json.loads(line.split("=", 1)[1][:-1]) for line in (data, body, task)]
    check(options["lang"] == target and options["offline"] is offline and options["sha256"] == PIN,
          "language or archive")
    book = options["book"]
    check(len(book["en"]) == len(book["fr"]) > 1, "book")
    images = [files[key] for key in ("dawn.webp", "bridges.webp", "keepsake.webp")]
    if offline:
        check(not options["downloads"] and sha(b64decode(embedded, validate=True)) == PIN, "embedded history")
        check([b64decode(uri.split(",", 1)[1], validate=True) for uri in options["art"]] == images,
              "embedded illustrations")
    else:
        check(not embedded and options["downloads"], "hosted controls")
        for name, pair in options["downloads"].items():
            check(pair == [len(files[name]), sha(files[name])], "download " + name)
        # Run only the trusted page's actual card formatter. DOM and layout are tested elsewhere.
        header, marker, _ = script.partition("function render()")
        check(marker and "function downloadCards()" in header, "card formatter")
        cards = subprocess.check_output(["node", "-"], input=header + "\nconsole.log(downloadCards())",
                                        text=True, timeout=30, env=dict(PATH=os.environ["PATH"]))
        pairs = re.findall(r'<article><h3>([^<]+)</h3><a [^>]*href="([^"]+)"', cards)
        expected = {
            "Sovereign-Node-H15.zip": ("Portable package", "Trousse portative"),
            "Node-Headless-H15.zip": ("Headless package", "Ligne de commande"),
            "Node-Offline.html": ("Standalone reader", "Lecteur autonome"),
            "Node-EN.pdf": ("English guide", "Guide anglais"),
            "Node-FR.pdf": ("French guide", "Guide français"),
            "Node-Founder.pdf": ("Founder report", "Rapport au Fondateur"),
            "acceptance.json": ("Acceptance register", "Registre de qualification")}
        check(sorted(pairs) == sorted((labels[target == "fr-CA"], name)
                                      for name, labels in expected.items()), "card labels and files")
    return book, verifier


def run(directory, digest):
    raw = (directory/"SHA256SUMS").read_bytes()
    check(sha(raw) == digest, "manifest")
    files = {path.name: path.read_bytes() for path in directory.iterdir()
             if path.is_file() and not path.is_symlink()}
    inventory(files)
    proof = json.loads(files["provenance.json"])
    check(proof["signed"] is False and proof["archive"] == PIN and proof["outputs"] ==
          {n: sha(v) for n, v in files.items() if n not in ("provenance.json", "SHA256SUMS")}, "provenance")
    return verify(files,digest)


def verify(files, digest, *, hosted=True):
    browser = unpack(files["Sovereign-Node-H15.zip"])
    cli = unpack(files["Node-Headless-H15.zip"])
    check(browser.pop("NODE.html") == files["Node-Offline.html"] and browser == cli, "package parity")
    check(sha(cli[ARCHIVE]) == PIN and cli["sbom.json"] == files["sbom.json"], "payload")
    licenses = re.findall(r"^(@\S+) (\S+)$", cli["proof-notices.txt"].decode(), re.M)
    components = json.loads(files["sbom.json"])["components"]
    check(sorted(licenses) == sorted((x["name"], x["version"]) for x in components), "SBOM")
    book, task = inspect(files["Node-Offline.html"], True, "en", files)
    if hosted:
        for name, lang in (("index.html", "en"), ("fr.html", "fr-CA")):
            check(inspect(files[name], False, lang, files) == (book, task), "edition parity")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name in (ARCHIVE, "observer.cjs"):
            (root/name).write_bytes(cli[name])
        # Pass the exact embedded worker to the standard Node module loader.
        (root/"worker.cjs").write_text(task, encoding="utf-8")
        (root/"check.cjs").write_text("""
const bytes = require('node:fs').readFileSync('TEST-Y-H15.zip')
const events = []
globalThis.onmessage = null
globalThis.postMessage = v => events.push(v)
require('./worker.cjs')
async function run() {
  await onmessage({data:bytes})
  bytes[123] ^= 1
  await onmessage({data:bytes})
  console.log(JSON.stringify(events))
}
run().catch(() => { process.exitCode = 1 })
""", encoding="utf-8")
        def invoke(name):
            return json.loads(subprocess.check_output(["node", name], cwd=root, timeout=90,
                                                       env=dict(PATH=os.environ["PATH"], HOME=tmp)))
        report, events = invoke("observer.cjs"), invoke("check.cjs")
        check(events == [dict(count=n) for n in range(1, 32)] + [dict(result=report), dict(error=True)],
              "worker, CLI, progress or corruption refusal")
    independent = json.loads(Path(__file__).with_name("installed.json").read_bytes())["test_y_historical"]
    check((report["tip"], report["stateRoot"], report["genesis_sha256"], report["signatures"]) ==
          (independent["tip"], independent["state_root"], independent["genesis_sha256"], 180), "native pins")
    for height, receipt in independent["original_transfers"].items():
        row, = (r for r in report["receipts"] if r["height"] == int(height))
        check((row["id"], row["amount"], row["fee"]) ==
              (receipt["id"], receipt["amount_atoms"], receipt["fee_atoms"]), "native transfer")
    return dict(test_sha256=sha(Path(__file__).read_bytes()), sha256_manifest=digest,
                files_checked=len(files), signed=False, portable_worker_matches_cli=True,
                archive_sha256=PIN, progress_records=31, changed_payload_refused=True,
                native_receipts_reconciled=len(independent["original_transfers"]),
                paired_chapters=len(book["en"]), dependencies_checked=len(components),
                bilingual_download_cards_checked=14 if hosted else 0, rendering_tested=False, live=False)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.directory, args.sha256), sort_keys=True, indent=2))
