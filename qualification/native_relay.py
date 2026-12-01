"""Move exact admitted envelopes to a standard peer and verify certified receipts."""

from argparse import ArgumentParser
from pathlib import Path
import sqlite3

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import _object
from cryptogenesis.submission import TransactionPool
from cryptogenesis.wallet import read_json

from .live_admission import submit
from .native_history import NativeHistory, seal_reader


class PeerRelay:
    def __init__(self, genesis, chain_id, role_directory):
        self.role = Path(role_directory)
        self.history = NativeHistory(genesis, chain_id, seal_reader(self.role / "seals", sealed_store=True))

    def snapshot(self, checkpoint):
        status = _object(read_json(self.role / "status.json"), label="untrusted native peer status")
        return self.history.advance(status.get("height"), status.get("tip"), checkpoint=checkpoint)

    def offer(self, item):
        return submit(self.role, item, standard=True)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", type=Path, required=True)
    parser.add_argument("--chain-id", required=True)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--trust-state", type=Path, required=True)
    parser.add_argument("--role-directory", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        pool = TransactionPool(args.pool, args.chain_id)
        peer = PeerRelay(read_json(args.genesis), args.chain_id, args.role_directory)
        print(canonical(pool.drive_native(peer.snapshot, peer.offer, args.trust_state)).decode())
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
