"""Rebuild or compare unsigned RC9 TEST kits from an authenticated clean checkout."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from verify_delivery import check, PIN, WHEEL
from build_installed import RC9_SOURCE, RC9_TREE

# The release-independent wallet payloads match the earlier reviewed browser kit.
BROWSER = {
    "browser.html": "4edcc0f121d40acd8b9cbc2f8041bcc7922c8409e98788aa695c1dd7965ee69a",
    "browser-relay.html": "67bcf9ea5996e86163b0bc45146606e5ffe0522a60e48562c17bd17519ca00a8",
}


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT)


def pack(folder, files):
    data = BytesIO()
    lines = [sha256(files[name]).hexdigest() + "  " + name + "\n" for name in sorted(files)]
    with ZipFile(data, "w") as archive:
        for name, raw in sorted({**files, "SHA256SUMS": "".join(lines).encode()}.items()):
            entry = ZipInfo(folder + "/" + name)
            entry.create_system = 3
            entry.external_attr = 0o100600 << 16
            archive.writestr(entry, raw)
    return data.getvalue()


def kits(source, wheel):
    check(re.fullmatch("[0-9a-f]{40}", source) and source == RC9_SOURCE
          and git("rev-parse", "HEAD") == (source+"\n").encode(), "use the exact historical RC9 checkout")
    check(not git("status", "--porcelain"), "clean checkout required")
    body = wheel.read_bytes()
    check(wheel.name == WHEEL and sha256(body).hexdigest() == PIN, "wrong installed TEST payload")
    head = git("rev-parse", "HEAD^{tree}")
    check(head == (RC9_TREE+"\n").encode(), "wrong historical RC9 tree")
    def blob(name):
        return git("show", source+":"+name)
    def helper(name):
        return blob("research/genesis_test/constitutional_testnet/"+name)
    common = {WHEEL: body, "SOURCE": (source+"\n").encode(), "TREE": head,
              "START.md": helper("PAIRED.md"),
              "WALLET-LICENCE.md": blob("docs/WALLET-LICENCE.md"),
              "check_desktop.py": blob("research/genesis_test/rc5_outbox_review/check_desktop.py")}
    node = {**common, **{n: helper(n) for n in ("Dockerfile.observer", "replay_fixture.py",
                                               "verify_prefix.py", "INSTALLED.md")}}
    for name in ("install_compute.py", "verify_profiles.py", "README.md",
                 "prague-linux-x64.txt", "fork-linux-x64.txt"):
        node["compute/" + name] = helper("compute/" + name)
    for name in ("Dockerfile.validator", "review.sh", "rehearse.py"):
        node[name] = helper("validator/" + name)
    for name in ("rc7_validator/node.py", "rc7_validator/rehearsal.py",
                 "constitutional_testnet/authority_drill.py",
                 "constitutional_testnet/constitution-parity-register.json"):
        path = "research/genesis_test/" + name
        node[path] = blob(path)
    wallet = dict(common)
    with TemporaryDirectory() as tmp:
        subprocess.run(["node", "build.mjs", tmp], check=True, cwd=ROOT/"wallet-adapters/browser",
                       stdout=sys.stderr)
        for name, pin in BROWSER.items():
            # Signature verification authenticates the target filename as well as the bytes.
            filename = "SOVEREIGN-WALLET-"+source[:12]+"-"+name
            raw = (Path(tmp)/filename).read_bytes()
            check(sha256(raw).hexdigest() == pin, "browser bytes "+name)
            wallet[filename] = raw
    check(git("rev-parse", "HEAD") == common["SOURCE"] and not git("status", "--porcelain"),
          "source changed")
    result = {}
    for role, files in (("NODE", node), ("WALLET", wallet)):
        name = "SOVEREIGN-"+role+"-RC9-"+source[:12]+"-TEST"
        result[name+".zip"] = pack(name, files)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("build", "compare"))
    parser.add_argument("source")
    parser.add_argument("wheel", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    dest = args.directory.resolve()
    check(sys.flags.isolated and sys.dont_write_bytecode and not dest.is_relative_to(ROOT),
          "use python -IB and a private output outside Git")
    outputs = kits(args.source, args.wheel)
    if args.mode == "build":
        dest.mkdir(mode=0o700)
        for name, payload in outputs.items():
            with (dest/name).open("xb") as stream:
                stream.write(payload)
    check({p.name for p in dest.iterdir()} == set(outputs), "unexpected delivery inventory")
    for name, payload in outputs.items():
        path = dest/name
        check(not path.is_symlink() and path.is_file() and path.read_bytes() == payload,
              "delivery differs from reviewed source: "+name)
    print(json.dumps(dict(source=args.source, authority="NONE", mode=args.mode,
                          wheel=PIN, kits={n: sha256(v).hexdigest() for n,v in outputs.items()}),
                     sort_keys=True))


if __name__ == "__main__":
    main()
