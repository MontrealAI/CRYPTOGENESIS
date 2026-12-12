"""Read consented TEST first-use records on the observer's own machine.

Compare against the closure commitments supplied separately by the observer.
Emit only task-level outcomes and timing. No identity or signer input. A
consistent observation is insufficient to certify a participant or a payout.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys

from cryptogenesis import codec, wallet
from cryptogenesis.wallet_storage import private_directory
from qualification.validation_transcendence import require

if __package__:
    from .linked_firstuse_observe import TASKS, KEYS, pin
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from linked_firstuse_observe import TASKS, KEYS, pin


def digest(row):
    return sha256(codec.canonical(row)+b"\n").hexdigest()


def review(directory, closure_pin):
    root = private_directory(directory, "select a private observation directory", create=False)
    closed, start = [wallet.read_json(root/f"{name}.json") for name in ("closed", "start")]
    require(digest(closed) == pin(closure_pin) and closed["qualification"] == "HOLD",
            "unrecognized observation closure")
    require(start["role"] in TASKS and start["lang"] in ("en", "fr") and
            all(start[k] is True for k in ("consent_attested", "first_use_attested",
                                          "uncoached_protocol", "independent_review_required")),
            "missing consent or first-use protocol")
    for key in ("wheel_sha256", "instructions_sha256"):
        pin(start[key])
    if start["prior_record_sha256"] is not None:
        pin(start["prior_record_sha256"])
    count = closed["events"]
    require(type(count) is int and count > 0 and len(list(root.iterdir())) == count+2,
            "unexpected or missing observation event")
    steps = TASKS[start["role"]]
    last, index, elapsed, stop = digest(start), 0, 0, None
    issues = []
    for i in range(1, count+1):
        require(stop is None and index < len(steps), "activity after end of session")
        event = wallet.read_json(root/f"event-{i:05}.json")
        kind, t = event["event"], event["elapsed_ms"]
        require(event["previous_sha256"] == last and event["step"] == steps[index] and
                kind in KEYS.values() and type(t) is int and t >= elapsed, "broken observation sequence")
        if kind == "done":
            index += 1
        else:
            issues.append(dict(step=steps[index], event=kind, elapsed_ms=t))
            if kind in ("help", "stopped"):
                stop = kind
        last, elapsed = digest(event), t
    require(closed["completed"] == index and closed["last_sha256"] == last and
            closed["status"] == (stop or "finished"), "inconsistent observation summary")
    if stop:
        require(closed["evidence_sha256"] is None, "helped or halted work is incomplete")
    else:
        require(index == len(steps), "unfinished session")
        pin(closed["evidence_sha256"])
    return dict(role=start["role"], language=start["lang"], build=start["wheel_sha256"],
                instructions=start["instructions_sha256"], previous=start["prior_record_sha256"],
                status=closed["status"], completed=index, issues=issues, elapsed_ms=elapsed,
                evidence=closed["evidence_sha256"], qualification="HOLD")


def compare(root, previous, prior_pin, fresh, new_pin):
    require(pin(previous) != pin(fresh), "a retest requires a new participant")
    first = review(root/previous, prior_pin)
    second = review(root/fresh, new_pin)
    require(second["previous"] == prior_pin and first["build"] != second["build"] and
            all(first[k] == second[k] for k in ("role", "language", "instructions")), "unmatched retest")
    for report in (first, second):
        for k in ("previous", "evidence"):
            report.pop(k)
    return dict(before=first, after=second, human_acceptance=False,
                remaining="Independently verify participant eligibility and the signed TEST outcomes.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    for field in ("previous", "prior_pin", "fresh", "new_pin"):
        parser.add_argument(field, type=pin)
    print(json.dumps(compare(**vars(parser.parse_args())), indent=2))
