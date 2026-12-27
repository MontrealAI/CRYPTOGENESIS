"""Inactive RC5 TEST adapter. Caller retains the normal exclusive wallet lock."""
from dataclasses import dataclass
import os
import re
import stat

from cryptogenesis.codec import canonical, loads, MAX_BYTES
from cryptogenesis.submission import reserved_nonces, transaction_id
from cryptogenesis.wallet_app import WalletApplication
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
            info.st_size, info.st_ctime_ns, info.st_mtime_ns)


def entries(directory):
    out = {}
    for path in directory.iterdir():
        require(len(out) < 256)
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_mode & 0o077 == 0 and info.st_nlink in (1, 2)
                and 0 < info.st_size <= MAX_BYTES + 1)
        out[path] = fingerprint(info)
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


def _network_directory(local, chain, *, create=False):
    # LocalWalletState.stage uses mkdir(parents=True, mode=0o700) for
    # pending. An untracked wallet's intermediate directory can therefore
    # be 0755 (umask 022) or 0750 (027), below its private local-state root.
    # Never chmod existing evidence. New intermediate directories stay 0700.
    private_directory(local.root, HOLD, create=False)
    network = local._network(chain)
    if create:
        network.mkdir(mode=0o700, exist_ok=True)
    try:
        info = network.lstat()
    except FileNotFoundError:
        require(not create)
        return None
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
            and (info.st_mode & 0o077 == 0 or (info.st_mode & 0o777) in (0o750, 0o755)))
    return network


def inventory(local, chain):
    """Call with both locks held. Inventory is local evidence only, never finality."""
    require(os.name == "posix")
    try:
        return _inventory(local, chain)
    except (OSError, ValueError, TypeError, KeyError):
        # Avoid leaking storage paths through the HTTP error response.
        raise ValueError(HOLD) from None


def _inventory(local, chain):
    network = _network_directory(local, chain)
    if network is None:
        return {}
    folder = network / "pending"
    try:
        private_directory(folder, HOLD, create=False)
    except FileNotFoundError:
        return {}
    initial = entries(folder)
    by_inode = {}
    items = {}
    for path, stamp in initial.items():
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


class ReviewWallet(WalletApplication):
    """TEST only. Preserve native checks. Never promote or discard crash residue."""

    def _lock(self):
        require(os.name == "posix")
        private_directory(self.local.root, HOLD, create=False)
        return private_lock(self.local.root / "review.lock")

    def records(self, chain):
        """Caller holds both locks. Subclasses can include restored reservations."""
        return inventory(self.local, chain)

    def _receipt(self, chain, identity):
        from cryptogenesis.wallet_sdk import _ID
        require(type(identity) is str and _ID.fullmatch(identity))
        result = self.history.receipt(identity)
        if result is not None:
            require(type(result) is dict and result.get("id") == identity
                    and result.get("chain_id") == chain and result.get("state") == "verified")
        return result

    def verify(self, data):
        """A local history lookup never forwards retained IDs to a gateway."""
        require(type(data) is dict and set(data) in ({"id"}, {"id", "chain_id"}))
        if self.network is not None:
            chain = self.network.describe()["chain_id"]
        else:
            chain = getattr(self.history, "chain_id", None) or self.history.ledger().chain_id
        require(chain and data.get("chain_id", chain) == chain)
        return {"certificate": self._receipt(chain, data["id"]), "gateway_report": None}

    def retry(self, data):
        # An older tab can still POST retry. Never consult a filename first
        # or feed a formerly retained envelope back into the publication path.
        with self._lock():
            require(type(data) is dict and set(data) == {"id"} and type(data["id"]) is str)
            chain = self.history.ledger().chain_id
            require(data["id"] in self.records(chain))
            require(self._receipt(chain, data["id"]) is not None)
            return {"id": data["id"], "delivery": "verified"}

    def inspect_original(self, expected_id):
        """Operator supplies an independently retained ID. Report metadata only."""
        with self._lock():
            ledger = self.history.ledger()
            rows = self.records(ledger.chain_id)
            require(expected_id in rows)
            return rows[expected_id]

    def submit(self, data):
        with self._lock():
            require(type(data) is dict and set(data) == {"envelope"})
            item = loads(data["envelope"])
            ledger = self.history.ledger()
            identity = transaction_id(item)
            requested = slots(item, ledger.chain_id)
            rows = self.records(ledger.chain_id)
            if identity in rows:
                if self._receipt(ledger.chain_id, identity) is not None:
                    return {"id": identity, "delivery": "verified"}
                raise ValueError(HOLD)
            # A pre-publication file occupies one slot even without a .json name.
            require(len(rows) < 128)
            require(all(requested.isdisjoint(row.slots) for row in rows.values()))
            # The installed wallet independently reads the current chain, runs
            # preview_at_head, stages exact bytes and handles an unknown response.
            # Freeze the parsed bytes across the transition to the native handler.
            _network_directory(self.local, ledger.chain_id, create=True)
            return super().submit({"envelope": canonical(item).decode("ascii")})

    def forget(self, data):
        with self._lock():
            require(type(data) is dict and set(data) == {"id"} and type(data["id"]) is str)
            ledger = self.history.ledger()
            row = self.records(ledger.chain_id).get(data["id"])
            require(row is not None and row.location == "pending")
            require(self._receipt(ledger.chain_id, row.identity) is not None)
            return super().forget(data)
