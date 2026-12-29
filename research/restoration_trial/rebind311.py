"""Rebuild both TEST kits and the private R3.11 companion, then replay without signers."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
KIT = ROOT / "research/genesis_test/constitutional_testnet"
REVIEW = "7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9"
COMPANION = "10fead5fb067548ef495c5041e7c2b41ce64d572beaade9f56c63d383cdcedb4"
MODULES = "aurarchy aur_cases rise rise_design rise_work rise_causal".split()


def require(value, reason):
    if not value:
        raise ValueError(reason)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def inputs(folder, origin, tip):
    trust = read(folder / "history/trust")
    report = read(folder / "replay.json")["observation"]
    require(trust["origin"] == origin, "wrong retained origin")
    require(report["tip"] == tip and report["height"] == 67, "wrong retained terminal record")
    require(read(folder / "run.json")["observation"]["result"] == report, "disputed terminal record")
    return report


def bind(args, work):
    require(sys.flags.isolated and sys.dont_write_bytecode, "use python -IB")
    require(sha(args.review) == REVIEW, "wrong R3.11 archive")
    expected = inputs(args.record, args.origin, args.tip)
    # Only a trusted clean checkout supplies executable code. Read no saved site or scripts.
    pair = json.loads(subprocess.check_output([
        sys.executable, "-IB", KIT / "paired_delivery.py", "compare",
        args.source, args.wheel, args.pair], cwd=ROOT))
    require(pair["authority"] == "NONE" and pair["wheel"] == sha(args.wheel), "wrong TEST pair")
    for name, digest in pair["kits"].items():
        path = args.pair / name
        require(sha(path) == digest, "kit changed")
        with ZipFile(path) as z:
            require(z.read(path.stem + "/" + args.wheel.name) == args.wheel.read_bytes(),
                    "kits and base differ")

    def run(script, *argv, at=work, installed=False):
        env = dict(os.environ)
        flags = ["-E", "-s", "-B"]
        if installed:
            env["PYTHONPATH"] = os.pathsep.join([str(work / "site"), str(HERE)])
            flags = ["-sBP"]
        return subprocess.check_output([sys.executable, *flags, HERE / script, *argv], cwd=at, env=env)

    pins = json.loads(run("bind311.py", args.review, REVIEW, work / "matrix.json"))
    require(pins == read(args.record / "pins") and read(work / "matrix.json") == read(args.record / "matrix.json"),
            "edition register differs")
    run("build.py", "--review311", args.wheel, ROOT / "research/r2_restoration/opening.patch",
        args.review, work / "build", REVIEW, at=ROOT)
    wheel, = (work / "build").glob("*.whl")
    require(sha(wheel) == COMPANION, "companion differs")
    site = work / "site"
    with ZipFile(wheel) as z:
        z.extractall(site)
    for mod in MODULES:
        shutil.copyfile(HERE / (mod + ".py"), site / (mod + ".py"))
    # The replay regenerates the viewer, so copy only its necessary inputs to scratch.
    for name in ("run.json", "companion.json", "timing.json", "causal-timing.json", "replay.json"):
        shutil.copyfile(args.record / name, work / name)
    run("rise_design.py", args.review, work)
    history = work / "history"
    history.mkdir()
    for name in ["trust", "origin"] + [str(i) for i in range(1, 68)]:
        shutil.copyfile(args.record / "history" / name, history / name)
    require(inputs(work, args.origin, args.tip) == expected, "snapshot changed")
    replay = json.loads(run("q20.py", "replay", wheel, history, installed=True))["observation"]
    audit = json.loads(run("aur_audit.py", args.origin, "--rise311"))
    require(replay == expected and audit["tip"] == args.tip and audit["balances"] == replay["balances"]
            and audit["certificates"] == 67 and sum(audit["balances"].values()) == 300, "reader disagreement")
    require(read(history / "origin")["instrument"]["pins"] == dict(pins, distribution=pair["wheel"]),
            "signed instrument differs")
    return dict(source=args.source, kits=pair["kits"], distribution=pair["wheel"], review=REVIEW,
                companion=COMPANION, origin=args.origin, tip=args.tip, blocks=audit["certificates"],
                signatures=audit["verified"], balances=audit["balances"], receipts=replay["receipts"],
                scope="Two unsigned TEST kits and a separate disposable governance rehearsal",
                authority="NONE", formal="HOLD", live="HOLD")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "origin", "tip"):
        parser.add_argument(name)
    for name in ("wheel", "review", "pair", "record"):
        parser.add_argument(name, type=lambda s: Path(s).resolve())
    args = parser.parse_args()
    os.umask(0o077)
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(args, Path(tmp)), indent=2, sort_keys=True))
