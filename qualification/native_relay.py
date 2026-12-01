"""Move exact admitted envelopes to a standard peer and verify certified receipts."""

from argparse import ArgumentParser
from pathlib import Path
import sqlite3
import sys
from time import sleep

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import _object
from cryptogenesis.submission import TransactionPool
from cryptogenesis.wallet import read_json

from .live_admission import submit
from .intake_bridge import IntakeClient
from .native_history import NativeHistory, seal_reader


class PeerRelay:
    def __init__(self, genesis, chain_id, role_directory=None, *, head=None, seals=None, intake=None):
        role = Path(role_directory) if role_directory else None
        self.head = role / "status.json" if role else Path(head)
        self.intake = (lambda item: submit(role, item, standard=True)) if role else intake.offer
        source = seal_reader(role / "seals" if role else seals, sealed_store=bool(role))
        self.history = NativeHistory(genesis, chain_id, source, retain_blocks=False)

    def snapshot(self, checkpoint):
        status = _object(read_json(self.head), label="untrusted native peer status")
        return self.history.advance(status.get("height"), status.get("tip"), checkpoint=checkpoint)

    def offer(self, item):
        return self.intake(item)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", type=Path, required=True)
    parser.add_argument("--chain-id", required=True)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--trust-state", type=Path, required=True)
    parser.add_argument("--role-directory", type=Path)
    parser.add_argument("--head", type=Path)
    parser.add_argument("--seals", type=Path)
    parser.add_argument("--intake-socket", type=Path)
    parser.add_argument("--intake-uid", type=int)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args(argv)
    try:
        pool = TransactionPool(args.pool, args.chain_id)
        separated = (args.head, args.seals, args.intake_socket, args.intake_uid)
        if args.role_directory:
            if any(option is not None for option in separated):
                parser.error("choose local mailbox access or a separated relay")
            peer = PeerRelay(read_json(args.genesis), args.chain_id, args.role_directory)
        else:
            if any(option is None for option in separated):
                parser.error("a separated relay requires public history and an operator-local intake socket")
            peer = PeerRelay(read_json(args.genesis), args.chain_id, head=args.head, seals=args.seals,
                             intake=IntakeClient(args.intake_socket, args.intake_uid))
        while True:
            try:
                result = pool.drive_native(peer.snapshot, peer.offer, args.trust_state, batch=True)
                if result["state"] != "idle" or not args.follow:
                    print(canonical(result).decode(), flush=True)
            except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
                if not args.follow:
                    raise
                print("native relay is waiting for its verified source or intake service", file=sys.stderr, flush=True)
            if not args.follow:
                break
            sleep(1)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
