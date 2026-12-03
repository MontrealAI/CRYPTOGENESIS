"""Produce and replay the release archive for prospective Capture on a populated valueless chain."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

from cryptogenesis.wallet import read_json
from qualification.published_rc_replay import anchored, check, checksum, extract
from qualification.sponsor_capture_release import RC5_ARCHIVE, RC5_HEAD, RC5_PIN, RC5_SOURCE, write


ASSET = "populated-frontier-capture.zip"
CHECKPOINTS = ("head.json", "recovery-pin.json")
RC5_MEMBER = "retained-rc5/frontier-capture.zip"


def logical_report(report):
    """Only the reader's two elapsed measurements vary between machines."""
    result = dict(report)
    prospective = dict(result["prospective_frontier"])
    elapsed = result.pop("elapsed_ms")
    proof_elapsed = prospective.pop("verification_proof_cpu_ns")
    check(type(elapsed) is int and elapsed >= 0 and type(proof_elapsed) is int and proof_elapsed >= 0,
          "invalid populated verification measurements")
    result["prospective_frontier"] = prospective
    return result


def arguments(archive, work, library, small):
    check(checksum(archive) == RC5_ARCHIVE and checksum(RC5_PIN) == RC5_HEAD, "historical Capture inputs differ")
    capture = extract(archive, work / "prior-capture", RC5_SOURCE)
    anchored(RC5_PIN, capture / "head.json")
    args = ["--prospective-frontier", "--capture-history", capture, "--capture-head", RC5_PIN,
            "--capture-source", RC5_SOURCE, "--libcrypto", library]
    if small:
        args.extend(["--initial", "21", "--next-capacity", "24"])
    return args


def observe(directory, pins, work, source, library, args, small):
    for name in CHECKPOINTS:
        anchored(pins / name, directory / name)
    command = [sys.executable, "-m", "qualification.populated_continuity", "verify", directory, *args,
               "--head", pins / "head.json", "--recovery-pin", pins / "recovery-pin.json", "--candidate-source", source]
    report = json.loads(subprocess.check_output(command))
    check(report["certified_accounts"] == (31 if small else 32776) and report["head"] == read_json(pins / "head.json"),
          "prospective capture differs from the required populated head or account count")
    logical_report(report)
    observations = {"verification.json": report}
    for name, flag in (("interruption.json", []), ("frontier-interruption.json", ["--after-frontier-payment"])):
        command = [sys.executable, "-m", "qualification.populated_process_interruption", directory, work / name[:-5],
                   "--head", pins / "head.json", "--recovery-pin", pins / "recovery-pin.json", "--libcrypto", library, *flag]
        outcome = json.loads(subprocess.check_output(command))
        check(outcome["signal"] == "SIGKILL" and outcome["reopened_terminal"] == report["head"],
              "populated follower did not recover the qualified head after interruption")
        observations[name] = outcome
    return observations


def certify(directory, pins, work, source, library, rc5_archive, *, small=False):
    work.mkdir()
    args = arguments(rc5_archive, work, library, small)
    subprocess.run([sys.executable, "-m", "qualification.populated_continuity", "certify", directory, *args], check=True)
    pins.mkdir(parents=True)
    for name in CHECKPOINTS:
        shutil.copyfile(directory / name, pins / name)
    (directory / "source.txt").write_text(source + "\n", encoding="ascii")
    original = directory / RC5_MEMBER
    original.parent.mkdir()
    shutil.copyfile(rc5_archive, original)
    for name, receipt in observe(directory, pins, work, source, library, args, small).items():
        write(directory / name, receipt)


def verify(directory, pins, work, source, library, *, small=False):
    check((directory / "source.txt").read_text("ascii").strip() == source, "wrong populated frontier release source")
    work.mkdir()
    args = arguments(directory / RC5_MEMBER, work, library, small)
    results = observe(directory, pins, work, source, library, args, small)
    for name, current in results.items():
        producer = read_json(directory / name)
        if name == "verification.json":
            producer, current = logical_report(producer), logical_report(current)
        check(producer == current, "populated frontier replay differs from the producer: " + name)
    return {"schema": "sovereign.rc.populated-frontier-capture-replay.v1", "source": source, "financial_authority": False,
            "checkpoint_sha256": {name: checksum(pins / name) for name in CHECKPOINTS}, "observations": results}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="action", required=True)
    for action in ("certify", "verify"):
        parser = subs.add_parser(action)
        parser.add_argument("directory", type=Path)
        for name in ("pins", "work", "libcrypto", "rc5-archive" if action == "certify" else "receipt"):
            parser.add_argument("--" + name, type=Path, required=True)
        parser.add_argument("--source", required=True)
        parser.add_argument("--small", action="store_true", help="31-account PR smoke input in place of the full release input")
    args = cli.parse_args()
    options = (args.directory.resolve(), args.pins.resolve(), args.work.resolve(), args.source, args.libcrypto.resolve())
    if args.action == "certify":
        certify(*options, args.rc5_archive.resolve(), small=args.small)
    else:
        write(args.receipt, verify(*options, small=args.small))


if __name__ == "__main__":
    main()
