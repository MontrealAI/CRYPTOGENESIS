"""Keyless controller for the installed chartered TEST observer.

The standard node owns the certified history, process lock and FULL-sync log.
One write-ahead certificate survives loss of the process before application.
A separately retained checkpoint is required on restart. A coordinated rollback
of all copies above that checkpoint needs a newer external witness to detect.
"""
from contextlib import closing
from pathlib import Path
import sqlite3

from cryptogenesis import chartered_test, continuity_machine, founder_authority, founder_continuity
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _integer, block_id
from cryptogenesis.submission import transaction_id
from .live_admission import TransferQueue
from .unified_network import StandardCrypto
from .unified_rules import StandardNativeLedger, StandardNativeStore


HEAD = "chartered-certified-head-v1"
CONFLICT = "chartered-conflict-v1"


def anchor(chain):
    return dict(chain_id=chain.chain_id, height=chain.height, block_id=chain.tip)


def _require(test, reason):
    if not test:
        raise LedgerError(reason)


def installed_host():
    """TEST identity of the application files, independent of the installation path.

    The environment and distribution require separate external verification.
    This is a reproducible fingerprint, never a self-attestation of authority.
    """
    from hashlib import sha384, sha3_384

    root = Path(__file__).resolve().parents[1]
    files = {}
    for package in ("cryptogenesis", "qualification", "sovereign_compute"):
        directory = root / package
        _require(directory.is_dir() and not directory.is_symlink(), "missing installed package")
        for path in sorted(directory.rglob("*")):
            _require(not path.is_symlink(), "require regular installed files")
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            data = path.read_bytes()
            files[path.relative_to(root).as_posix()] = sha384(data).hexdigest() + ":" + sha3_384(data).hexdigest()
    return digest("sovereign.test.application.v1", files)


def verify_host_segment(path, *, origin, tip, prior=None, prior_pin=None):
    """Signer-free TEST admission under a previously authorized installation.

    Pin the genesis, final tip and previous receipt independently. Replay all
    earlier blocks, then certify only the interval assigned to this host.
    A successor may reconstruct the boundary but cannot certify its adoption.
    No submitted module, interpreter or installation path is executed.
    """
    from cryptogenesis import archive

    for value in (origin, tip):
        founder_continuity._evidence(value)
    start = 0
    if prior is not None:
        _require(digest("sovereign.test.handoff-receipt.v1", prior) == prior_pin, "wrong prior receipt")
        start = _integer(prior["end"]["height"], 1)
    else:
        _require(prior_pin is None, "missing prior receipt")
    local = installed_host()
    boundary = first = changed = None

    def observe(chain, block):
        nonlocal boundary, first, changed
        if chain.height < start:
            return
        _require(changed is None, "successor installation required")
        c = chain.state[founder_authority.FIELD][founder_continuity.FIELD]
        host = c.get("admission_host")
        stamp = dict(**anchor(chain), root=chain.state_commitment(), host=host)
        if chain.height == start:
            _require(host == local, "wrong installed admission host")
            if prior is not None:
                _require(stamp == prior["end"] and c.get("last_handoff")
                         and c["last_handoff"] == prior["handoff"]
                         and c["last_handoff"]["height"] == start
                         and c["last_handoff"]["transition"]["previous"] == prior["reader"]
                         and prior["reader"] != local, "unproved successor boundary")
            boundary = stamp
        if chain.height == start + 1:
            _require(block["body"]["parent_hash"] == boundary["block_id"], "disconnected first result")
            first = stamp
        if host != local:
            changed = c.get("last_handoff")
            _require(changed and changed["height"] == chain.height
                     and changed["transition"]["previous"] == local
                     and changed["transition"]["installed"] == host, "uncertified change of host")

    chain = archive.verify_archive(path, expected_chain_id=origin, expected_tip=tip,
                                   ledger_type=StandardNativeLedger, crypto=StandardCrypto(),
                                   observe_state=observe)
    _require(first and boundary, "missing first successor result")
    end = dict(**anchor(chain), root=chain.state_commitment(),
               host=chain.state[founder_authority.FIELD][founder_continuity.FIELD]["admission_host"])
    return dict(reader=local, previous=prior_pin, start=boundary, first=first, end=end, handoff=changed)


class HostProducer:
    """Signer-free opening TEST producer for one predecessor-approved tenure.

    Supply origin, previous segment pin and reviewed transition from the
    operator's retained records. Never load code from a proposal. External
    review must verify the environment and the substantive comparisons.
    A new installation replays the old decisions but cannot approve its own
    admission. At a handoff, retain verify_host_segment's receipt and stop.
    """

    def __init__(self, *, origin, genesis=None, path=None, prior=None,
                 prior_pin=None, reviewed=None):
        from cryptogenesis import archive

        self._local = installed_host()
        self._pending = None
        if prior is None:
            _require(path is None and prior_pin is None and reviewed is None and genesis is not None,
                     "require only original TEST enrollment")
            chain = StandardNativeLedger(genesis, crypto=StandardCrypto())
        else:
            _require(genesis is None and path is not None and
                     digest("sovereign.test.handoff-receipt.v1", prior) == prior_pin,
                     "require pinned predecessor receipt")
            _require(prior["reader"] != self._local and prior["end"]["host"] == self._local,
                     "require successor installation")
            chain = archive.verify_archive(Path(path), expected_chain_id=origin,
                                           expected_tip=prior["end"]["block_id"],
                                           ledger_type=StandardNativeLedger, crypto=StandardCrypto())
        _require(chain.chain_id == origin and chartered_test.OPENING in chain.genesis,
                 "wrong TEST origin or profile")
        self._chain = chain
        boundary = self.checkpoint()
        _require(boundary["host"] == self._local, "wrong installed producer")
        if prior is not None:
            last = self._continuity().get("last_handoff")
            _require(last and last["height"] == chain.height and last == prior["handoff"]
                     and last["transition"]["previous"] == prior["reader"]
                     and last["transition"]["installed"] == self._local
                     and last["transition"] == reviewed and prior["end"] == boundary,
                     "unproved producer transition")

    def _continuity(self):
        return self._chain.state[founder_authority.FIELD][founder_continuity.FIELD]

    def checkpoint(self):
        return dict(**anchor(self._chain), root=self._chain.state_commitment(),
                    host=self._continuity().get("admission_host"))

    @property
    def retired(self):
        return self._continuity().get("admission_host") != self._local

    def propose(self, transactions, *, parent, timestamp):
        from .unified_rules import live_intents

        _require(not self.retired and self._pending is None, "retired or awaiting certificate")
        _require(parent == self._chain.tip, "wrong proposal parent")
        body = self._chain.prepare_block(transactions, timestamp=timestamp)
        live_intents(self._chain, body, standard=True, governed=True)
        self._pending = canonical(body)
        return body

    def certify(self, block):
        _require(self._pending is not None and canonical(block["body"]) == self._pending,
                 "certificate must match the pending proposal")
        self._chain.commit(block)
        self._pending = None
        return self.checkpoint()


class Controller:
    """Single-writer, signer-free TEST intake. Never accepts a requested engine."""

    @classmethod
    def create(cls, directory, genesis):
        return cls(directory, genesis, None, create=True)

    @staticmethod
    def _check_journal(path, chain_id):
        # Inspect before the live queue prunes already-settled transfers.
        _require(path.is_file() and not path.is_symlink(), "missing durable payment journal")
        try:
            with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                _require(db.execute("SELECT slot,id FROM chain").fetchall() == [(1, chain_id)],
                         "contradictory payment journal")
                for key, actor, nonce, raw in db.execute("SELECT id,actor,nonce,envelope FROM pending"):
                    item = loads(raw)
                    body = item["body"]
                    _require(raw == canonical(item) and body["kind"] == "transfer"
                             and (body["chain_id"], body["actor"], body["nonce"]) == (chain_id, actor, nonce)
                             and digest("unified-live-transfer-v1", item) == key, "inconsistent retained payment")
        except sqlite3.DatabaseError as exc:
            raise LedgerError("unreadable durable payment journal") from exc

    def __init__(self, directory, genesis, checkpoint, *, create=False):
        root = Path(directory)
        _require((chartered_test.schedule(genesis) or {}).get(continuity_machine.FIELD) == continuity_machine.ABI,
                 "requires enrolled chartered TEST")
        db_path = root / "ledger.sqlite3"
        _require(not db_path.exists() if create else db_path.is_file(), "missing or existing controller history")
        journal = root / "payments.sqlite"
        if create:
            _require(not journal.exists(), "payment journal already exists")
        self._store = StandardNativeStore(root, genesis, crypto=StandardCrypto())
        self._pending = self._queue = None
        self._receipts = {}
        try:
            db = self._store.db
            _require(not db.execute("SELECT 1 FROM metadata WHERE key=?", (CONFLICT,)).fetchone(),
                     "conflicting certified evidence requires independent resolution")
            if create:
                checkpoint = anchor(self._store.ledger)
                _require(checkpoint["height"] == 0, "expected empty TEST store")
                db.execute("INSERT INTO metadata VALUES (?,?)", (HEAD, canonical(checkpoint).decode()))
            row = db.execute("SELECT value FROM metadata WHERE key=?", (HEAD,)).fetchone()
            _require(row, "missing durable certificate")
            record = loads(row[0])
            chain = self._store.ledger
            for h in range(1, chain.height + 1):
                self._index(self._store.block(h))
            _require(type(record) is dict, "missing durable certificate")
            if chain.height or record != anchor(chain):
                self._pending = record
                if record.get("body", {}).get("height") == chain.height:
                    _require(record == self._store.block(chain.height), "contradictory certified tip")
                    self._pending = None
                else:
                    # Verify the retained certificate under its predecessor before
                    # materializing anything. A gap or stale tip cannot be skipped.
                    _require(record.get("body", {}).get("height") == chain.height + 1,
                             "incomplete certified history")
                    chain = chain.fork()
                    chain.commit(record)
            height = _integer(checkpoint["height"], 0, chain.height)
            tip = (chain.tip if height == chain.height else
                   block_id(self._store.block(height)["body"]) if height else chain.chain_id)
            _require(checkpoint == dict(chain_id=chain.chain_id, height=height, block_id=tip),
                     "contradictory trusted checkpoint")
            if not create:
                self._check_journal(journal, chain.chain_id)
            if self._pending:
                self.apply()
            self._queue = TransferQueue(journal, self.ledger, governed=True)
        except BaseException:
            self.close()
            raise

    @property
    def ledger(self):
        _require(self._store.db is not None and self._pending is None, "controller stopped or awaiting replay")
        return self._store.ledger

    def _index(self, block):
        body = block["body"]
        for offset, tx in enumerate(body["transactions"]):
            if tx["body"]["kind"] != "transfer":
                continue
            key = transaction_id(tx)
            _require(key not in self._receipts, "repeated certified payment identity")
            self._receipts[key] = dict(transaction_id=key, height=body["height"],
                                       block_id=block_id(body), offset=offset)

    def record(self, block):
        """Persist certified evidence without advancing the applied ledger."""
        chain, db = self._store.ledger, self._store.db
        raw = canonical(block)
        candidate = loads(raw)
        height = _integer(candidate["body"]["height"], 1, chain.height + 1)
        if height <= chain.height or self._pending:
            prior = self._pending if height > chain.height else self._store.block(height)
            if prior == candidate:
                return
            # A different quorum may certify the very same body. Hold only
            # for a second *valid* body at this height and parent.
            prefix = chain.fork() if height > chain.height else StandardNativeLedger(chain.genesis, chain.crypto)
            for index in range(prefix.height + 1, height):
                prefix.commit(self._store.block(index))
            prefix.commit(candidate)
            if block_id(prior["body"]) == prefix.tip:
                return
            try:
                db.execute("INSERT INTO metadata VALUES (?,?)", (CONFLICT, raw.decode()))
            finally:
                self.close()
            raise LedgerError("conflicting certified evidence")
        chain.fork().commit(candidate)
        self._pending = candidate
        try:
            _require(db.execute("UPDATE metadata SET value=? WHERE key=?", (raw.decode(), HEAD)).rowcount == 1,
                     "missing durable certificate")
        except BaseException:
            self.close()
            raise

    def apply(self):
        _require(self._pending is not None, "no pending certificate")
        try:
            self._store.commit(self._pending)
            self._index(self._pending)
            if self._queue:
                self._queue.prune(self._store.ledger)
            self._pending = None
        except BaseException:
            self.close()
            raise

    def pending(self):
        """Return retained authorized envelopes only while caught up."""
        _require(self._queue is not None and self._pending is None, "controller stopped or awaiting replay")
        return self._queue.pending()

    def submit(self, item):
        """An identical certified envelope returns its original inclusion, even after expiry."""
        chain = self.ledger
        _require(item["body"]["kind"] == "transfer", "payment required")
        txid = transaction_id(item)
        if txid in self._receipts:
            receipt = self._receipts[txid]
            original = self._store.block(receipt["height"])["body"]["transactions"][receipt["offset"]]
            _require(canonical(original) == canonical(item), "payment identity mismatch")
            return dict(status="certified", id=digest("unified-live-transfer-v1", item), **receipt)
        return dict(status="pending", transaction_id=txid, **self._queue.admit(chain, item))

    def close(self):
        try:
            if self._queue:
                self._queue.close()
                self._queue = None
        finally:
            self._store.close()


def verify_payment(path, policy, pin, original, final, receipt, payment, *, at_unix, retained):
    """Reconstruct a single-transfer TEST block from the wallet's retained anchor.

    This narrow consumer checks a self-paid transfer in its own certified block.
    Fee allocation is recomputed independently of Ledger.split_fee. No queue,
    controller database, private signer or cached balance is trusted.
    """
    from copy import deepcopy
    from cryptogenesis import archive, history
    from cryptogenesis.ledger import _object

    sender = payment["body"]["actor"]
    payload = _object(payment["body"]["payload"], {"to", "amount", "fee"}, "self-paid payment")
    _require(payment["body"]["kind"] == "transfer", "payment required")
    txid = transaction_id(payment)
    start, _ = history.authenticate(policy, pin, original, at_unix=original["statement"]["issued_at"])
    _require(start == retained, "wallet checkpoint differs from the retained anchor")
    end, keys = history.authenticate(policy, pin, final, previous=start, at_unix=at_unix)
    _require(start["height"] < receipt["height"] <= end["height"], "receipt outside witnessed range")
    check = history._observes_history(keys, start, end)
    previous = None
    verified = None

    def observe(chain, block):
        nonlocal previous, verified
        check(chain, block)
        state = chain.state
        if block is not None:
            entries = block["body"]["transactions"]
            for item in entries:
                if transaction_id(item) != txid:
                    continue
                _require(verified is None and entries == [payment], "ambiguous payment inclusion")
                expected = dict(status="certified", id=digest("unified-live-transfer-v1", payment),
                                transaction_id=txid, block_id=chain.tip, height=chain.height, offset=0)
                _require(canonical(receipt) == canonical(expected), "receipt differs from certified payment")
                accounts = deepcopy(previous["accounts"])
                fees = chain.genesis["native_fees"]
                fee, amount = fees["transfer"], payload["amount"]
                _require(payload["fee"] == fee and payment["body"]["nonce"] == accounts[sender]["nonce"],
                         "payment terms changed")
                accounts[sender]["balance"] -= amount + fee
                accounts[sender]["nonce"] += 1
                accounts[payload["to"]]["balance"] += amount
                seats = sorted(previous["validator_payees"])
                share = chain.genesis["validator_economics"]["share_bps"]
                reward, fraction = divmod(fee * share + previous["fee_fraction"], 10_000)
                accounts[fees["collector"]]["balance"] += fee - reward
                cursor = previous["reward_cursor"]
                for n, seat in enumerate(seats):
                    payee = previous["validator_payees"][seat]
                    accounts[payee]["balance"] += reward // len(seats) + (
                        (n - cursor) % len(seats) < reward % len(seats))
                _require(state["accounts"] == accounts and state["fee_fraction"] == fraction
                         and state["reward_cursor"] == (cursor + reward) % len(seats)
                         and state["compute"] == previous["compute"], "payment or escrow mismatch")
                verified = dict(**expected, fee=fee, amount=amount, nonce=accounts[sender]["nonce"])
        previous = state

    replay = archive.verify_archive(path, expected_chain_id=start["chain_id"], expected_tip=end["block_id"],
                                    observe_state=observe, ledger_type=StandardNativeLedger, crypto=StandardCrypto())
    _require(replay.height == end["height"] and verified is not None, "missing witnessed payment")
    return verified


def main():
    """Resume using public origin and a separately retained minimum checkpoint."""
    from argparse import ArgumentParser
    parser = ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("origin", type=Path)
    parser.add_argument("checkpoint", type=Path)
    args = parser.parse_args()
    with closing(Controller(args.directory, loads(args.origin.read_bytes()),
                            loads(args.checkpoint.read_bytes()))) as controller:
        chain = controller.ledger
        current = chain.state[founder_authority.FIELD][founder_continuity.FIELD]
        print(canonical(dict(**anchor(chain), state_root=chain.state_commitment(),
                             revision=current["revision"], verifier=digest("certified-verifier", current["verification"]))).decode())


if __name__ == "__main__":
    main()
