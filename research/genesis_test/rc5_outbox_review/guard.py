"""Private TEST outbox. Inspect retained bytes without publishing crash residue."""
from dataclasses import dataclass
import os
import re
import stat

from cryptogenesis.codec import canonical, loads, MAX_BYTES
from cryptogenesis.submission import reserved_nonces, transaction_id
from cryptogenesis.wallet_storage import private_directory, private_lock, regular_fd

HOLD = ("Check the retained payment before continuing. Do not submit again. / "
        "Vérifiez le paiement conservé avant de continuer. Ne le renvoyez pas.")


def require(ok):
    if not ok:
        raise ValueError(HOLD)


@dataclass(frozen=True)
class Record:
    identity: str
    slots: frozenset
    location: str


def fingerprint(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_nlink,
            info.st_size, info.st_mtime_ns, getattr(info, "st_birthtime_ns", None),
            getattr(info, "st_file_attributes", None), info.st_ctime_ns)


def entries(directory):
    out = {}
    for path in directory.iterdir():
        require(len(out) < 256)
        info = path.lstat()
        # On Windows the opened handle is checked against the private ACL by regular_fd.
        if os.name == "posix":
            require(info.st_uid == os.geteuid() and info.st_mode & 0o077 == 0)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink in (1, 2)
                and 0 < info.st_size <= MAX_BYTES + 1)
        named = opened = fingerprint(info)
        if os.name == "nt":
            # After MoveFileExW, lstat can report creation time as ctime
            # while fstat reports change time. Keep both observations stable
            # across the inventory and compare like with like during reads.
            with os.fdopen(regular_fd(path, private=True), "rb") as stream:
                opened = fingerprint(os.fstat(stream.fileno()))
                require(named[:-1] == opened[:-1])
                require(fingerprint(path.lstat()) == named)
        out[path] = (named, opened)
    return out


def read(path, stamp):
    with os.fdopen(regular_fd(path, private=True), "rb") as stream:
        require(fingerprint(os.fstat(stream.fileno())) == stamp)
        raw = stream.read(MAX_BYTES + 2)
        require(fingerprint(os.fstat(stream.fileno())) == stamp)
    require(len(raw) == stamp[5] and raw.endswith(b"\n"))
    item = loads(raw[:-1])
    require(canonical(item) + b"\n" == raw)
    return item


def slots(item, chain):
    require(type(item) is dict and set(item) == {"body", "signatures", "proof", "approvals"})
    require(all(type(v) is dict for v in item.values()))
    body = item["body"]
    require({"chain_id", "actor", "kind", "nonce", "payload"} <= body.keys()
            and type(body["payload"]) is dict)
    require(body["chain_id"] == chain and type(body["kind"]) is str)
    try:
        result = list(reserved_nonces(body))
    except (KeyError, TypeError):
        raise ValueError(HOLD) from None
    require(all(type(actor) is str and actor and type(nonce) is int and nonce >= 0
                for actor, nonce in result))
    require(len(result) == len(set(result)))
    return frozenset(result)


def inventory(local, chain):
    """Call with both locks held. Inventory is local evidence only, never finality."""
    require(os.name in ("posix", "nt"))
    network = local._network(chain)
    folder = network / "pending"
    for directory in (local.root, network, folder):
        try:
            private_directory(directory, HOLD, create=False)
        except FileNotFoundError:
            require(directory != local.root)
            return {}
    initial = entries(folder)
    by_inode = {}
    items = {}
    for path, (_, stamp) in initial.items():
        item = read(path, stamp)
        identity = transaction_id(item)
        staged = re.fullmatch(r"\.cryptogenesis-[A-Za-z0-9_-]+", path.name) is not None
        require(staged or path.name == identity + ".json")
        inode = stamp[:2]
        by_inode.setdefault(inode, []).append((identity, staged))
        require(len(by_inode) <= 128)
        items[inode] = (identity, slots(item, chain), stamp[4])
    result = {}
    used = set()
    for inode, names in by_inode.items():
        identity, held, count = items[inode]
        require(count == len(names) and identity not in result)
        require(all(i == identity for i, _ in names))
        if count == 2:
            require({staged for _, staged in names} == {False, True})
            location = "linked"
        else:
            location = "staged" if names[0][1] else "pending"
        require(held.isdisjoint(used))
        used.update(held)
        result[identity] = Record(identity, held, location)
    require(entries(folder) == initial)
    return result


def verified(history, chain, identity):
    receipt = history.receipt(identity)
    return (type(receipt) is dict and receipt.get("id") == identity
            and receipt.get("chain_id") == chain and receipt.get("state") == "verified")


class GuardedOutbox:
    """Used directly by the installed TEST WalletApplication and its HTTP handlers."""

    def _outbox_lock(self):
        private_directory(self.local.root, HOLD, create=False)
        return private_lock(self.local.root / "outbox.lock")

    def _outbox_ids(self, chain):
        with self._outbox_lock():
            return sorted(inventory(self.local, chain))

    def inspect_original(self, expected_id):
        with self._outbox_lock():
            chain = self.history.ledger().chain_id
            rows = inventory(self.local, chain)
            require(expected_id in rows)
            return rows[expected_id]

    def submit(self, data):
        require(type(data) is dict and set(data) == {"envelope"})
        item = loads(data["envelope"])
        with self._outbox_lock():
            ledger = self.history.ledger()
            chain = ledger.chain_id
            requested = slots(item, chain)
            identity = transaction_id(item)
            rows = inventory(self.local, chain)
            if identity in rows:
                require(verified(self.history, chain, identity))
                return {"id": identity, "delivery": "verified"}
            require(len(rows) < 128)
            require(all(requested.isdisjoint(row.slots) for row in rows.values()))
            require("financial_authority" not in ledger.genesis
                    and ledger.genesis.get("native_asset", {}).get("symbol", "TEST") == "TEST")
            private_directory(self.local._network(chain), HOLD)
            return self._publish_new(ledger, item)

    def retry(self, data):
        # This route has no gateway or submission path, even after a crash.
        require(type(data) is dict and set(data) == {"id"})
        identity = data["id"]
        with self._outbox_lock():
            chain = self.history.ledger().chain_id
            require(identity in inventory(self.local, chain))
            require(verified(self.history, chain, identity))
            return {"id": identity, "delivery": "verified"}

    def forget(self, data):
        require(type(data) is dict and set(data) == {"id"})
        identity = data["id"]
        with self._outbox_lock():
            chain = self.history.ledger().chain_id
            row = inventory(self.local, chain).get(identity)
            require(row is not None and row.location == "pending")
            require(verified(self.history, chain, identity))
            self.local.discard(chain, identity)
            return {"id": identity}
