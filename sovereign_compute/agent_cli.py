"""Run an exact signed agent plan against independently pinned native history."""

from argparse import ArgumentParser
from contextlib import ExitStack
from pathlib import Path

from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json

from .agent import Journal, prepare
from .handoff import Inbox
from .proof_bundle import verified_history
from .service_order import transport
from .workflow import Workbench


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "enroll", "next", "advance", "status", "deliver", "delivery", "confirm", "revoke", "recover-absence", "match-handoff"))
    parser.add_argument("--store", type=Path)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--inbox", type=Path)
    parser.add_argument("--workbench", type=Path)
    parser.add_argument("--owner", help="limit the journal command to an enrolled owner")
    parser.add_argument("--suppliers", type=Path, help="operator-enrolled HTTPS routes for advance")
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
                result = journal.advance(ledger, data["mission"], workbench=workbench, supplier=supplier)
            else:
                result = journal.next(ledger, data["mission"], workbench=workbench)
            if args.inbox and "handoff" in result:
                inbox = stack.enter_context(Inbox(args.inbox))
                result["inbox"] = inbox.deliver(result["handoff"])
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
