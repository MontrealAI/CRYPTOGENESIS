"""Reproduce the certified effects and check the exact evidence on a second host."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import reader, policy as P
from .run import check, effects, read, replay


def check_record(root, report):
    pin = report["audit"]
    final = replay(root, pin["origin"], pin["height"], pin["tip"])
    check(reader.audit(root, pin["origin"], pin["tip"]) == pin, "standalone result")
    check(final.height == len(report["events"]), "missing event")
    for index, event in enumerate(report["events"], 1):
        row = read(root/str(index))
        tx = row["block"]["body"]["transactions"][0]
        pd = row["state"]["pd"]
        expected = dict(height=index, action=tx["body"]["action"], roles=sorted(tx["signatures"]),
                        capacity=tx["body"]["capacity"],
                        mode=pd["mode"], seats=len(pd["seats"]), active=pd["recovery"]["active"],
                        frozen=pd["recovery"]["frozen"], effects=effects(row["state"]))
        check(expected == event, "reported effects")
    # Only public certificates are needed. Local refusal counts are issuer observations.
    with TemporaryDirectory() as td:
        trial = Path(td)
        (trial/"origin").write_bytes((root/"origin").read_bytes())
        for field in ("receipt", "balance", "certificate", "truncated"):
            row = read(root/"1")
            if field == "receipt":
                row["receipt"]["transactions"] = True
            if field == "balance":
                row["state"]["accounts"]["personal"]["balance"] -= 1
            if field == "certificate":
                del row["block"]["certificate"]["v3"]
            (trial/"1").write_bytes(reader.raw(row))
            try:
                reader.audit(trial, pin["origin"], pin["tip"])
            except ValueError as exc:
                check(("terminal pin" in str(exc)) == (field == "truncated"), "wrong rejection")
            else:
                raise ValueError("accepted modified "+field)
    return pin["profile"], final.height, final.tip


def verify(root, digest):
    data = (root/"results.json").read_bytes()
    check(sha256(data).hexdigest() == digest, "untrusted results")
    results = json.loads(data)
    check(len(results) == 4, "incomplete comparison")
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = []
        for directory, pair in ((root, results[:2]), (root/"early-retirement", results[2:])):
            check(pair[0]["events"] == pair[1]["events"] and pair[0]["refusals"] == pair[1]["refusals"],
                  "decision divergence")
            for profile, report in zip(P.PROFILES, pair, strict=True):
                check(report["audit"]["profile"] == profile, "profile order")
                jobs.append(pool.submit(check_record, directory/profile, report))
        for job in jobs:
            print("Replayed", *job.result(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("digest")
    args = parser.parse_args()
    verify(args.root, args.digest)
