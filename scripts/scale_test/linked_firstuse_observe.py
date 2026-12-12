"""Private observation journal for a consented first-use session. Run separately.

The observer watches without prompting. Supply only the existing localized
instructions and installed product. Use one protected directory and a stable
random 64-hex token per participant across every wave and role. Keep the
allocation record private. Do not enter names, keystrokes or signing data.

Report observed events in real time with a single key and Enter. A stalled
step can still finish. Help ends the uncoached attempt. Keep the observation
even on interruption. A fresh retest references a closed earlier observation
of the same role/language on a different build with the same instructions.

This records the observer's report. It cannot establish identity, first use,
or correctness by itself. Independently verify the retained TEST receipt(s)
and eligibility. No participant or production credit is awarded here.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import re
from time import monotonic_ns

from cryptogenesis import wallet
from cryptogenesis.wallet_storage import private_directory
from qualification.validation_transcendence import require

TASKS = {
    "user": ("payment", "fund", "deliver", "review", "accept", "payout", "verify"),
    "validator": ("install", "verify", "join", "sync", "readiness", "recover", "retire"),
}
KEYS = {"d": "done", "s": "stalled", "e": "error", "h": "help", "q": "stopped"}


def pin(value):
    if not re.fullmatch("[a-f0-9]{64}", value):
        raise ValueError("expected 64 lowercase hexadecimal characters")
    return value


def observe(root, token, role, lang, wheel, instructions, *, previous=None, consent=False, first_use=False):
    require(consent and first_use, "confirm consent and first use via the independent participant register")
    require(role in TASKS and lang in ("en", "fr"), "invalid session")
    root = private_directory(root, "select a private observation directory", create=False)
    prior = None
    if previous is not None:
        location = private_directory(root/pin(previous), "invalid prior observation", create=False)
        closed = wallet.read_json(location/"closed.json")
        before = wallet.read_json(location/"start.json")
        require((before["role"], before["lang"], before["instructions_sha256"]) == (role, lang, instructions)
                and before["wheel_sha256"] != wheel and closed["status"] in ("finished", "help", "stopped"),
                "retest requires a closed observation on a different build with matched instructions")
        prior = sha256((location/"closed.json").read_bytes()).hexdigest()
    row = dict(role=role, lang=lang, wheel_sha256=pin(wheel), instructions_sha256=pin(instructions),
               prior_record_sha256=prior, consent_attested=True, first_use_attested=True,
               uncoached_protocol=True, independent_review_required=True)
    directory = root/pin(token)
    directory.mkdir(mode=0o700)  # Refuse reuse, including after a crash.
    wallet.write_json(directory/"start.json", row)
    last = sha256((directory/"start.json").read_bytes()).hexdigest()
    print("Observer only. No prompts to participants. d done, s stalled, e error, h help, q stopped")
    start = monotonic_ns()
    index = sequence = 0
    while index < len(TASKS[role]):
        stage = TASKS[role][index]
        action = KEYS.get(input(stage + " > ").strip().lower())
        if not action:
            continue
        sequence += 1
        entry = directory / f"event-{sequence:05}.json"
        wallet.write_json(entry, dict(previous_sha256=last, step=stage, event=action,
                                     elapsed_ms=(monotonic_ns()-start)//1_000_000))
        last = sha256(entry.read_bytes()).hexdigest()
        if action in ("help", "stopped"):
            status = action
            break
        index += action == "done"
    else:
        status = "finished"
    evidence = pin(input("Public TEST outcome evidence SHA-256 > ").strip()) if status == "finished" else None
    summary = dict(status=status, events=sequence, completed=index, last_sha256=last, evidence_sha256=evidence,
                   qualification="HOLD")
    wallet.write_json(directory/"closed.json", summary)
    return sha256((directory/"closed.json").read_bytes()).hexdigest()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("token", type=pin)
    parser.add_argument("role", choices=TASKS)
    parser.add_argument("lang", choices=("en", "fr"))
    parser.add_argument("wheel", type=pin, help="installed wheel SHA-256")
    parser.add_argument("instructions", type=pin, help="SHA-256 of the existing instructions")
    parser.add_argument("--previous", type=pin, help="previous participant token for fresh retest")
    parser.add_argument("--consent", action="store_true", required=True)
    parser.add_argument("--first-use", action="store_true", required=True)
    print(observe(**vars(parser.parse_args())))
