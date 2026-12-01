"""Continuously verify public native certificates and retain crash-consistent progress."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
import fcntl
import json
import os
from pathlib import Path
import signal
import sqlite3
import stat
from threading import Event

from cryptogenesis.archive import write_archive
from cryptogenesis.codec import canonical, loads
from cryptogenesis.ledger import LedgerError
from cryptogenesis.peer_tls import Credentials, PeerClient, certificate_pin, read_topology
from cryptogenesis.wallet import read_json, write_json

from .native_monitor import survey
from .reserve_verifier import _ReplayCrypto, open_verifiers
from .unified_campaign import seal_path
from .unified_network import verify_certified
from .unified_rules import UnifiedLedger


def _bootstrap(db, source, initial, checkpoint_height, checkpoint_tip):
    receipt_path = source / "observer-receipt.json"
    receipt = None
    conflicts = []
    if receipt_path.exists() or receipt_path.is_symlink():
        receipt = read_json(receipt_path)
        if (type(receipt) is not dict or set(receipt) != {"chain_id", "height", "tip", "quarantined", "conflicts"}
                or receipt["chain_id"] != initial.chain_id or type(receipt["height"]) is not int
                or not 0 <= receipt["height"] <= 10000 or type(receipt["tip"]) is not str
                or type(receipt["quarantined"]) is not bool or type(receipt["conflicts"]) is not list):
            raise LedgerError("invalid observer export receipt")
        conflicts = receipt["conflicts"]
        if len(conflicts) == 1 or len(conflicts) > 32 or bool(conflicts) != receipt["quarantined"]:
            raise LedgerError("incomplete observer quarantine receipt")
    expected = {f"conflict-{n + 1}.json" for n in range(len(conflicts))}
    if any(path.name not in expected for path in source.glob("conflict-*.json")):
        raise LedgerError("observer export contains unlisted conflict evidence")
    minimum = 0 if receipt is not None else 1
    if type(checkpoint_height) is not int or not minimum <= checkpoint_height <= 10000:
        raise LedgerError("bootstrap needs a bounded independent checkpoint")
    if receipt and checkpoint_height > receipt["height"]:
        raise LedgerError("observer export stops below the independent checkpoint")
    if checkpoint_height == 0 and initial.tip != checkpoint_tip:
        raise LedgerError("bootstrap history differs from its independent checkpoint")
    # A quarantined export also proves a fork above the independently pinned floor.
    end = receipt["height"] if conflicts else checkpoint_height
    ledger = initial
    with db:
        for height in range(1, end + 1):
            proof = read_json(seal_path(source, height))
            ledger = verify_certified(ledger, proof)
            if ledger.height != height:
                raise LedgerError("bootstrap height differs from its verified prefix")
            if height == checkpoint_height and ledger.tip != checkpoint_tip:
                raise LedgerError("bootstrap history differs from its independent checkpoint")
            db.execute("INSERT INTO proofs VALUES (?, ?, ?)", (height, ledger.tip, canonical(proof)))
        if receipt and end == receipt["height"] and ledger.tip != receipt["tip"]:
            raise LedgerError("verified observer export differs from its receipt")
        tips = set()
        for index, entry in enumerate(conflicts, 1):
            name = f"conflict-{index}.json"
            if (type(entry) is not dict or set(entry) != {"height", "tip", "file"} or entry["file"] != name
                    or type(entry["height"]) is not int or entry["height"] != end + 1):
                raise LedgerError("invalid observer conflict entry")
            proof = read_json(source / name)
            child = verify_certified(ledger, proof)
            if child.height != end + 1 or child.tip != entry["tip"] or child.tip in tips:
                raise LedgerError("observer conflict evidence differs from its receipt")
            tips.add(child.tip)
            db.execute("INSERT INTO proofs VALUES (?, ?, ?)", (child.height, child.tip, canonical(proof)))


@contextmanager
def open_journal(directory, initial, checkpoint_height, checkpoint_tip, *, bootstrap=None):
    """Acquire one private observer directory and replay committed public proofs."""
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        mode = os.fstat(descriptor)
        if mode.st_uid != os.geteuid() or mode.st_mode & 0o077:
            raise LedgerError("observer journal requires an operator-owned private directory")
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path = directory / "certificates.sqlite3"
        if path.is_symlink() or (path.exists() and not stat.S_ISREG(path.lstat().st_mode)):
            raise LedgerError("observer journal requires a regular SQLite file")
        db = sqlite3.connect(path)
        try:
            path.chmod(0o600)
            db.execute("PRAGMA synchronous=FULL")
            with db:
                db.execute("CREATE TABLE IF NOT EXISTS chain (slot INTEGER PRIMARY KEY, id TEXT NOT NULL)")
                db.execute("INSERT OR IGNORE INTO chain VALUES (1, ?)", (initial.chain_id,))
                if list(db.execute("SELECT slot,id FROM chain")) != [(1, initial.chain_id)]:
                    raise LedgerError("observer journal belongs to a different chain")
                db.execute("""CREATE TABLE IF NOT EXISTS proofs (
                    height INTEGER NOT NULL, tip TEXT NOT NULL, seal BLOB NOT NULL,
                    PRIMARY KEY(height, tip))""")
            if (bootstrap is not None and
                    db.execute("SELECT 1 FROM proofs LIMIT 1").fetchone() is None):
                _bootstrap(db, bootstrap, initial, checkpoint_height, checkpoint_tip)
            yield Journal(db, initial, checkpoint_height, checkpoint_tip)
        finally:
            db.close()
    finally:
        os.close(descriptor)


class Journal:
    """Each transaction records every distinct verified tip observed in a poll."""

    def __init__(self, db, initial, checkpoint_height, checkpoint_tip):
        self.db = db
        self.ledger = initial
        self.quarantined = False
        if type(checkpoint_height) is not int or checkpoint_height < 0:
            raise LedgerError("invalid independent checkpoint height")
        floor = initial.tip if checkpoint_height == 0 else None
        rows = db.execute("SELECT height, count(*) FROM proofs GROUP BY height ORDER BY height")
        for height, count in rows:
            if self.quarantined or height != self.ledger.height + 1 or count > 32:
                raise LedgerError("observer journal lacks a contiguous verified prefix")
            for tip, raw in db.execute("SELECT tip,seal FROM proofs WHERE height=?", (height,)):
                advanced = verify_certified(self.ledger, loads(raw))
                if advanced.tip != tip or advanced.height != height:
                    raise LedgerError("stored observer proof differs from its index")
            if count > 1:
                self.quarantined = True
            else:
                self.ledger = advanced
                if height == checkpoint_height:
                    floor = advanced.tip
        if floor is None or floor != checkpoint_tip:
            raise LedgerError("observer journal does not reach its independent checkpoint")

    def poll(self, names, fetch, pool):
        if self.quarantined:
            raise LedgerError("observer quarantined conflicting certificates")
        if not 1 <= len(names) <= 32 or len(set(names)) != len(names):
            raise LedgerError("choose one to 32 distinct observer peers")
        verified, event = survey(self.ledger, names, fetch, pool)
        if verified:
            with self.db:
                self.db.executemany("INSERT INTO proofs VALUES (?, ?, ?)",
                                    ((event["height"], tip, canonical(seal))
                                     for tip, (_, seal, _) in verified.items()))
            if len(verified) == 1:
                self.ledger = next(iter(verified.values()))[0]
            else:
                self.quarantined = True
        return {**event, "verified_height": self.ledger.height, "verified_tip": self.ledger.tip,
                "quarantined": self.quarantined}


def export(journal, possession, output):
    """Export the verified prefix and any conflicting proofs without copying local credentials."""
    ledger = journal.ledger
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    write_json(output / "genesis.json", ledger.genesis)
    write_json(output / "genesis-possession.json", possession)
    blocks = []
    conflicts = []
    for height, tip, raw in journal.db.execute("SELECT height,tip,seal FROM proofs ORDER BY height,tip"):
        seal = loads(raw)
        if height <= ledger.height:
            write_json(seal_path(output, height), seal)
            blocks.append(seal["native_block"])
        else:
            name = f"conflict-{len(conflicts) + 1}.json"
            conflicts.append({"height": height, "tip": tip, "file": name})
            write_json(output / name, seal)
    write_archive(output / "ledger.jsonl", ledger.genesis, blocks, crypto=ledger.crypto, ledger_type=UnifiedLedger)
    write_json(output / "observer-receipt.json", {"chain_id": ledger.chain_id, "height": ledger.height,
                                                 "tip": ledger.tip, "quarantined": journal.quarantined,
                                                 "conflicts": conflicts})


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    for name in ("genesis", "genesis-possession", "journal", "sqisign-archive", "faest-archive"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    for name in ("chain-id", "checkpoint-tip"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--checkpoint-height", type=int, required=True)
    parser.add_argument("--cmake-root", type=Path)
    parser.add_argument("--poll-seconds", type=int, choices=range(1, 61), default=5, metavar="1..60")
    parser.add_argument("--once", action="store_true", help="check one successor then exit")
    for name in ("topology", "ca", "certificate", "tls-key"):
        parser.add_argument(f"--{name}", type=Path)
    parser.add_argument("--topology-sha256")
    parser.add_argument("--bootstrap", type=Path, help="seed an empty journal from public seals and restore any exported quarantine")
    parser.add_argument("--export", type=Path, help="replay an existing journal and export its public evidence offline")
    args = parser.parse_args(argv)
    if not args.export and not all((args.topology, args.ca, args.certificate, args.tls_key, args.topology_sha256)):
        parser.error("monitoring requires a pinned topology, CA, observer certificate and TLS key")
    if args.export and not args.bootstrap and not (args.journal / "certificates.sqlite3").is_file():
        parser.error("offline export requires an existing observer journal")
    stopping = Event()
    try:
        with ExitStack() as stack:
            for number in (signal.SIGTERM, signal.SIGINT):
                stack.callback(signal.signal, number, signal.signal(number, lambda *_: stopping.set()))
            backends = stack.enter_context(open_verifiers(args.sqisign_archive, args.faest_archive,
                                                          cmake_root=args.cmake_root))
            ledger = UnifiedLedger(read_json(args.genesis), crypto=_ReplayCrypto(*backends))
            if ledger.chain_id != args.chain_id:
                raise LedgerError("genesis differs from the independent chain pin")
            possession = read_json(args.genesis_possession)
            ledger.verify_genesis_possession(possession)
            journal = stack.enter_context(open_journal(args.journal, ledger, args.checkpoint_height,
                                                       args.checkpoint_tip, bootstrap=args.bootstrap))
            if args.export:
                export(journal, possession, args.export)
                if journal.quarantined:
                    parser.exit(2, "exported the verified prefix and conflicting certificates\n")
                return
            topology = read_topology(args.topology, args.topology_sha256, args.chain_id)
            if certificate_pin(args.certificate) not in topology.observer_pins:
                raise LedgerError("observer needs its own enrolled TLS leaf")
            client = PeerClient(Credentials(args.ca, args.certificate, args.tls_key))
            names = tuple(sorted(topology.endpoints))
            pool = stack.enter_context(ThreadPoolExecutor(max_workers=min(7, len(names))))
            while not stopping.is_set() and not journal.quarantined:
                event = journal.poll(names, lambda name, path: client.fetch(topology.endpoints[name], path), pool)
                print(json.dumps(event, sort_keys=True), flush=True)
                if args.once:
                    break
                if not event["certified"]:
                    stopping.wait(args.poll_seconds)
            if journal.quarantined:
                parser.exit(2, "observer quarantined conflicting certificates\n")
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"public observer stopped: {error}\n")


if __name__ == "__main__":
    main()
