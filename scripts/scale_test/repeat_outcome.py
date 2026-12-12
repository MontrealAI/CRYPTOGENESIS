"""Bind first-use observer records to independently replayed public TEST results.

Run privately on a separate observer installation. Supply the six-stage user's
retained pin or the operator's independently retained ready and exit checkpoints.
Use the emitted evidence_sha256 when closing the observation. Repeat with
--observation and --closure-pin to check the actual journal. Nothing here
establishes consent, identity, human independence or live admission.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import useful_work, useful_operator, wallet
from qualification.validation_transcendence import require

sys.path.insert(0, str(Path(__file__).resolve().parent))
import linked_observation_audit as observation


def user(public, checkpoint):
    state = useful_work.verify(public, checkpoint)
    receipts = state["receipts"]
    require([r["intent"]["action"] for r in receipts] == list(useful_work.STEPS[:6]) and
            all(r["status"] == "final" for r in receipts) and
            len({r["id"] for r in receipts}) == 6 and
            state["escrow"] == state["vault"] == 0 and state["total"] == 50000 and state["fees"] == 17 and
            set(state["jobs"]) == {"work"} and state["jobs"]["work"]["status"] == "settled" and
            state["jobs"]["work"]["amount"] == 83 and state["balances"]["recipient"] == 10017 and
            state["balances"]["agent"] == 10080, "incomplete first-use payment or Job")
    return dict(role="user", checkpoint=state["pin"], tip=state["tip"], root=state["root"],
                paid=1, fees=state["fees"], txids=[r["id"] for r in receipts])


def validator(public, member, ready, retired):
    genesis = wallet.read_json(public/"genesis.json")
    require(member not in genesis["validators"], "expected a joining operator")
    with TemporaryDirectory() as tmp:
        _, recovered = useful_operator.replay(public, member, ready, destination=Path(tmp)/"observer")
        require(recovered["reopened_without_source"] and recovered["roster_status"] == "assigned" and
                recovered["joins"] and recovered["cosigned"] and recovered["payee_balance_test"] > 0,
                "missing assigned duty or keyless restore")
    _, final = useful_operator.replay(public, member, retired, previous=ready)
    paid = final["certified_exit"]
    require(final["previous_checked"] and final["disjoint_handoffs"] and not final["eligible"] and
            paid and paid["height"] > ready["height"] and
            paid["payee"] == recovered["payee"] and
            paid["before_test"] == paid["after_test"] == final["payee_balance_test"] > 0,
            "missing handoff, retirement or earned reward")
    return dict(role="validator", member=member, ready=recovered["checkpoint"],
                terminal=final["checkpoint"], certified_exit=paid, keyless=True)


def bind(evidence, build, instructions, language, journal=None, closure=None):
    require((journal is None) == (closure is None), "use both observer references")
    require(language in ("en","fr"), "unexpected language")
    root = observation.digest(dict(schema="first-use-184-v1", outcome=evidence, language=language,
                                   wheel=observation.pin(build), instructions=observation.pin(instructions)))
    if journal is not None:
        session = observation.review(journal, closure)
        require(session["role"] == evidence["role"] and session["language"] == language and
                session["build"] == build and session["instructions"] == instructions and
                session["evidence"] == root and session["status"] == "finished", "unmatched outcome")
    return dict(evidence_sha256=root, journal_checked=journal is not None, role=evidence["role"],
                language=language, human_acceptance=False, live_credit=0, decision="HOLD")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path)
    parser.add_argument("build")
    parser.add_argument("instructions")
    parser.add_argument("language", choices=("en","fr"))
    parser.add_argument("--observation",type=Path)
    parser.add_argument("--closure-pin")
    modes = parser.add_subparsers(dest="role", required=True)
    modes.add_parser("user").add_argument("checkpoint")
    operator = modes.add_parser("validator")
    operator.add_argument("member")
    operator.add_argument("ready", type=Path)
    operator.add_argument("retired", type=Path)
    args = parser.parse_args()
    evidence = (user(args.public, args.checkpoint) if args.role == "user" else
                validator(args.public, args.member, wallet.read_json(args.ready), wallet.read_json(args.retired)))
    print(json.dumps(bind(evidence,args.build,args.instructions,args.language,
                          args.observation,args.closure_pin),indent=2))
