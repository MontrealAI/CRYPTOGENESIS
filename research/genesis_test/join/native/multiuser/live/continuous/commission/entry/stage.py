"""Stage a copy of the public archive with a separate Community TEST entrance.

No network, publishing, account, signing or validator access. No live default.
"""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import tempfile

HERE = Path(__file__).resolve().parent
SNAPSHOT = {
    "index.html": "d880cc64a6a32ad99e0cb1effce8794177d95a7f9c51b2174e832a85db2b1516",
    "fr.html": "b3d16f36cb91f99c92ee6f34b9d46d549c977c04524197fe5c310d98daf5cb0d",
    "style.css": "fc6ac6b69cc36b5dd476621b17168629acdeeaf2e5d72da76b7a13730c8893a5",
    "ecosystem/gateway.css": "c2ac367c68b3c731b6cfadd0a13d2f1b9ee5be4535f2e92ebb7ec30dfa2b1aef",
    "genesis/home.css": "d3caacc49fa4ae5c1f8b11ac7d67845765d12fb058adef53d8873028a958ab25",
}
STATIC = "f2ca287c6a5ba40dd9d0b8a4bf71044d10c0341b3af9068443fe15b123676470"
COPY = {
    "en": ("Community TEST", "Watch blocks → Get TEST → Pay → Verify",
           "Public payments are closed. TEST has no monetary value.",
           "Check the network", "Use only valueless TEST. Wait for your browser to verify the network.",
           "Commissioning record", "Separate archive below"),
    "fr": ("Réseau TEST communautaire", "Suivre les blocs → Obtenir des TEST → Payer → Vérifier",
           "Les paiements publics sont fermés. Les TEST n’ont aucune valeur monétaire.",
           "Vérifier le réseau", "Utilisez uniquement des TEST sans valeur. Attendez la vérification du réseau par votre navigateur.",
           "Suivi de la mise en service", "Archive distincte ci-dessous"),
}


def require(test, msg):
    if not test:
        raise ValueError(msg)


def digest(data):
    return sha256(data).hexdigest()


def checked(directory, files):
    for name, expected in files.items():
        file = directory / name
        require(file.is_file() and file.resolve() == file and digest(file.read_bytes()) == expected,
                "Review changed input " + name)


def descriptor(data, pin, room):
    require(len(data) <= 16384 and digest(data) == pin, "Wrong independent descriptor pin")
    trust = json.loads(data)
    raw = lambda x: json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                               allow_nan=False).encode()
    require(raw(trust) == data and set(trust) == {"schema", "session", "key", "minimum", "bootstrap", "ice"}
            and trust["schema"] == "join-trust-1" and trust["ice"] == []
            and type(trust["minimum"]) is int and 1 <= trust["minimum"] < 2**53
            and len(base64.b64decode(trust["key"], validate=True)) == 32, "Unrecognized trust")
    session = trust["session"]
    require(digest(raw(session)) == room and session["purpose"] == "continuous-test"
            and session["launch"] == "pq-only-valueless-v1", "Wrong installed TEST room")
    origins = trust["bootstrap"]
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    require(isinstance(origins, list) and 1 <= len(origins) <= 6 and len(set(origins)) == len(origins)
            and all(re.fullmatch(r"https://(?:" + label + r"\.)+[a-z]{2,63}", origin)
                    and origin != "https://montrealai.github.io"
                    and not origin.endswith((".local", ".localhost", ".internal")) for origin in origins),
            "Require distinct external HTTPS origins")
    return origins


def install(target, build, trust_file, pin, room):
    data = trust_file.read_bytes()
    origins = descriptor(data, pin, room)
    inventory = (build / "STATIC.json").read_bytes()
    require(digest(inventory) == STATIC, "Wrong #208 inventory")
    files = json.loads(inventory)["files"]
    source = build / "site"
    checked(source, files)
    # Copy only the inventory, never private inputs or adjacent browser profiles.
    for name in files:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target / name)
    discovery = target / "discovery.js"
    text = discovery.read_text()
    # Select only enrolled origins. Pin the site independently of URL parameters.
    for before, after in (
        ("bases(trust.bootstrap,2)", "bases(trust.bootstrap,1)"),
        ("ok(await shaHex(buf)===networkPin", "ok(networkPin==='" + pin + "'&&await shaHex(buf)===networkPin"),
        ("bases(d.gateways);bases(d.proofs);bases(d.signals,0)",
         "bases(d.gateways);bases(d.proofs);bases(d.signals,0)\n"
         "  ok(!d.signals.length&&[...d.gateways,...d.proofs].every(x=>trust.bootstrap.includes(x)))"),
    ):
        require(text.count(before) == 1, "Unexpected discovery source")
        text = text.replace(before, after)
    discovery.write_text(text)
    (target / "trust.json").write_bytes(data)
    checked(target, {k: v for k, v in files.items() if k != "discovery.js"})
    return len(origins)


def card(lang, pin):
    title, steps, closed, button, opening, record, archive = COPY[lang]
    action = (f'<a class="button primary start" href="community/?{lang}&amp;net={pin}">{button}</a>'
              if pin else "")
    return (f'<section class="vision-card entrance"><h2>{title}</h2><p class="readout">{steps}</p>'
            f'<p>{opening if pin else closed}</p>{action}'
            f'<a class="button secondary" href="https://github.com/MontrealAI/CRYPTOGENESIS/issues/188">{record}</a>'
            f'</section><p class="eyebrow">{archive}</p>')


def stage(pages, dest, build=None, trust=None, pin=None, room=None):
    require(not dest.exists() and not dest.resolve().is_relative_to(pages), "Separate fresh output")
    checked(pages, SNAPSHOT)
    require(not (pages / "community").exists() and not any(p.is_symlink() or p.name == ".git"
            for p in pages.rglob("*")), "Use a clean export without Git metadata or links")
    require(all((build, trust, pin, room)) or all(v is None for v in (build, trust, pin, room)),
            "Partial candidate configuration")
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        site = Path(temp) / "site"
        shutil.copytree(pages, site)
        if pin:
            install(site / "community", build, trust, pin, room)
        for name, lang in (("index.html", "en"), ("fr.html", "fr")):
            path = site / name
            html = path.read_text()
            anchor = '<section id="test-room"'
            require(html.count(anchor) == 1, "Unexpected TEST entry")
            path.write_text(html.replace(anchor, card(lang, pin) + anchor))
        site.rename(dest)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pages", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--build", type=Path)
    p.add_argument("--trust", type=Path)
    p.add_argument("--pin")
    p.add_argument("--room")
    args = p.parse_args()
    stage(args.pages.resolve(), args.dest.resolve(), args.build.resolve() if args.build else None,
          args.trust, args.pin, args.room)
