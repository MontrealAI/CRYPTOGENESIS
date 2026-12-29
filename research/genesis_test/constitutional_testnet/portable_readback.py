"""Restore a disposable full-round TEST proof on a fresh, installed Linux runner.

The approved source, wheel and history commitment arrive separately. No
signer store, network client or ledger from a producer is mounted here.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import shutil
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from replay_fixture import check, check_report, verified_reviews
from verify_delivery import PIN, WHEEL


def payload(root):
    names = set()
    for path in root.rglob("*"):
        check(not path.is_symlink(), "links in TEST transport")
        if path.is_dir():
            continue
        name = path.relative_to(root).as_posix()
        check(path.is_file() and (name in {"seals.jsonl", "pins.json", "retained/trust.json"}
              or re.fullmatch(r"retained/evidence/[0-9a-f]{96}-[0-9a-f]{96}\.json", name)),
              "unexpected TEST transport member")
        names.add(name)
    check({"seals.jsonl", "pins.json", "retained/trust.json"} <= names and len(names) == 11,
          "need 8 witness records, manifest, trust and seals")
    return sorted(names)


def run(source, machine, wheel, transport, digest):
    check(sys.flags.isolated and sys.prefix != sys.base_prefix, "use installed Python -IB")
    check(platform.system() == "Linux" and platform.machine() == machine, "wrong runner")
    check(re.fullmatch("[a-f0-9]{40}", source) and
          check_output(["git", "--no-replace-objects", "rev-parse", "HEAD"], cwd=HERE,
                       text=True).strip() == source, "wrong source")
    check(wheel.name == WHEEL and sha256(wheel.read_bytes()).hexdigest() == PIN, "wrong TEST wheel")
    check(sha256((transport/"pins.json").read_bytes()).hexdigest() == digest, "wrong history")
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        wallet = json.loads(check_output([sys.executable, "-IB", HERE.parent/"rc5_outbox_review/check_desktop.py",
                                          wheel.resolve()], cwd=root))
        check(wallet["wheel_sha256"] == PIN and wallet["cold_restart"] is True
              and wallet["held"] == 5 and wallet["local_submissions"] == 1, "wallet readback")
        local = root/"transport"
        for member in payload(transport):
            dest = local/member
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with (transport/member).open("rb") as src, dest.open("xb") as target:
                shutil.copyfileobj(src, target)
        manifest = root/"pins.json"
        (local/"pins.json").rename(manifest)
        check(sha256(manifest.read_bytes()).hexdigest() == digest, "copied manifest changed")
        pins = json.loads(manifest.read_bytes())
        check(pins["height"] == 20, "expected H20")
        args = [sys.executable, "-IB", "-m", "cryptogenesis", "recover-test", "seals"]
        trust = ["--manifest", manifest, "--sha256", digest]
        output = root/"restored"
        first = json.loads(check_output([*args, local, *trust, "--restore", output], cwd=root))
        check_report(pins, first)
        shutil.rmtree(local)
        restored = output/"verified"
        cold = json.loads(check_output([*args, restored, *trust, "--cold"], cwd=root))
        check_report(pins, cold)
        check(first["manifest_sha256"] == digest and first["metrics"]["cold"]
              and dict(cold, metrics=first["metrics"]) == first, "cold result differs")
        reviews = verified_reviews(restored, digest)
        check(reviews["matches"] and reviews["heights"] == [3, 4, 5, 6], "wrong enrollment")
        return dict(source=source, machine=machine, wallet=wallet, recovery=cold,
                    reviews=reviews, authority="NONE", scope="isolated TEST reader",
                    independent_administration=False, live=False)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("machine", choices=("aarch64", "x86_64"))
    parser.add_argument("wheel", type=Path)
    parser.add_argument("transport", type=Path)
    parser.add_argument("digest")
    os.umask(0o077)
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
