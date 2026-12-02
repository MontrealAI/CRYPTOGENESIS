"""Run an exact signed agent plan against independently pinned native history."""

from argparse import ArgumentParser
from base64 import b64decode
from contextlib import ExitStack
import json
from pathlib import Path

from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json

from .agent import Journal, prepare
from . import planning
from .handoff import Inbox
from .proof_bundle import verified_history
from .service_order import transport
from .workflow import Workbench


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "draft", "missions", "enroll", "next", "advance", "status", "deliver", "delivery", "confirm", "revoke", "recover-absence", "match-handoff"))
    parser.add_argument("--store", type=Path)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--inbox", type=Path)
    parser.add_argument("--workbench", type=Path)
    parser.add_argument("--owner", help="limit the journal command to an enrolled owner")
    parser.add_argument("--suppliers", type=Path, help="operator-enrolled HTTPS routes for advance")
    parser.add_argument("--planning-catalogue", type=Path, help="exact enrolled actions for an unsigned draft")
    parser.add_argument("--planner", type=Path, help="operator-enrolled local planning executable")
    parser.add_argument("--planned", action="store_true", help="restrict a paired action to locally drafted and signed missions")
    args = parser.parse_args(argv)
    history = verified_history(args.history, read_json(args.pins))
    ledger = history.ledger
    data = read_json(args.input)
    if args.action == "prepare":
        print(canonical(prepare(ledger, data)).decode("ascii"))
        return
    if args.store is None:
        parser.error("agent journal actions require --store")
    with ExitStack() as stack:
        journal = stack.enter_context(Journal(args.store, ledger.chain_id))
        if args.action == "draft":
            if args.owner is None or args.planning_catalogue is None or set(data) not in ({"objective"}, {"objective_base64"}):
                parser.error("a draft needs an enrolled owner, catalogue and objective")
            objective = data["objective"] if "objective" in data else b64decode(data["objective_base64"], validate=True).decode("utf-8")
            with args.planning_catalogue.open("rb") as source:
                raw = source.read(4 * planning.LIMIT + 1)
            if len(raw) > 4 * planning.LIMIT:
                parser.error("the planning catalogue exceeds its bound")
            choose = planning.provider(args.planner) if args.planner else None
            plan = planning.draft(ledger, args.owner, objective, json.loads(raw), choose)
            print(canonical({"draft": journal.stage_draft(ledger, plan["statement"]), "authority": plan["authority"],
                             "budget": plan["budget"]}).decode("ascii"))
            return
        if args.action == "missions":
            if args.owner is None or data != {}:
                parser.error("mission listing requires the enrolled owner")
            print(canonical({"missions": journal.planned(ledger, args.owner)}).decode("ascii"))
            return
        if args.planned and (args.owner is None or args.action not in ("status", "advance")
                             or not journal.is_planned(args.owner, data["mission"])):
            parser.error("the mission was not drafted and approved for the local pairing")
        if args.owner is not None:
            owner = data["statement"]["owner"] if args.action == "enroll" else journal.status(ledger, data["mission"])["owner"]
            if owner != args.owner:
                parser.error("the mission does not belong to the enrolled owner")
        if args.action == "enroll":
            result = {"mission": journal.enroll(ledger, data["statement"], data["signatures"],
                                               service_approvals=data.get("service_approvals"))}
        elif args.action == "revoke":
            journal.revoke(ledger, data["mission"], data["signatures"])
            result = {"status": "revoked", "mission": data["mission"]}
        elif args.action == "status":
            result = journal.status(ledger, data["mission"])
        elif args.action == "delivery":
            result = journal.delivery(ledger, data["mission"], data["step"])
        elif args.action == "deliver":
            result = journal.deliver(ledger, data["mission"], data["step"], data["receipt"])
        elif args.action == "confirm":
            result = journal.confirm(ledger, data["mission"], data["step"], data["transaction"], history=history)
        elif args.action == "recover-absence":
            result = journal.recover_absence(history, data["mission"], data["step"])
        elif args.action == "match-handoff":
            value = journal.match_handoff(ledger, data["mission"], data["step"], data["handoff"])
            inbox = stack.enter_context(Inbox(args.inbox)) if args.inbox else None
            result = {"inbox": inbox.deliver(value)} if inbox else value
        else:
            workbench = stack.enter_context(Workbench(args.workbench, ledger.chain_id)) if args.workbench else None
            if args.action == "advance":
                supplier = transport(read_json(args.suppliers)) if args.suppliers else None
                result = journal.advance(ledger, data["mission"], workbench=workbench, supplier=supplier, history=history)
            else:
                result = journal.next(ledger, data["mission"], workbench=workbench)
            if args.inbox and "handoff" in result:
                inbox = stack.enter_context(Inbox(args.inbox))
                result["inbox"] = inbox.deliver(result["handoff"])
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
