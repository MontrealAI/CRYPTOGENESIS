"""Valueless TEST only. Carry unresolved reservations with a vault, never signed wire data."""
from copy import copy
from hashlib import sha256
import os
import re
import stat

from cryptogenesis import backup as native_backup, wallet
from cryptogenesis.codec import canonical, loads, MAX_STRING
from cryptogenesis.ledger import _identifier, _object, block_id
from cryptogenesis.wallet_app import WalletApplication, _password
from cryptogenesis.wallet_storage import private_directory, sync_directory
from cryptogenesis.wallet_outbox import HOLD, Record, fingerprint, inventory, read, require, slots, verified
from cryptogenesis.submission import transaction_id

# The authenticated payload format is unchanged from the earlier portable trial.

SCHEMA = "sovereign.rc5.test.wallet-with-reservations.v1"
STATE = "restored-reservations.json"
PENDING = "reservation-transition.json"
MARKER = "rc7-recovery-test.json"
PROFILE = "rc7-loopback-recovery-v4"


def _private_json(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
            and info.st_mode & 0o077 == 0 and info.st_nlink == 1)
    stamp = fingerprint(info)
    result = read(path, stamp)
    require(fingerprint(path.lstat()) == stamp)
    return result


def _index(root):
    # The dedicated directory marker is independent of portable-vault/local-state.
    # Never silently upgrade an existing wallet whose full inventory is unknown.
    marker = _private_json(root / MARKER)
    _object(marker, {"profile", "live", "reservations"}, "recovery directory")
    require(marker["profile"] == PROFILE and marker["live"] is False)
    entries = _object(marker["reservations"], label="indexed reservation files")
    for chain, digest in entries.items():
        require(re.fullmatch("[0-9a-f]{96}:[0-9a-f]{96}", chain)
                and type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest))
    return marker


def open_directory(root):
    private_directory(root, HOLD)
    if not any(root.iterdir()):
        wallet.write_json(root / MARKER, dict(profile=PROFILE, live=False, reservations={}))
    _index(root)


def encode(rows):
    return [{"id": i, "slots": [list(slot) for slot in sorted(rows[i].slots)]} for i in sorted(rows)]


def decode(rows):
    require(type(rows) is list and len(rows) <= 128)
    records, used = {}, set()
    for row in rows:
        _object(row, {"id", "slots"}, "restored payment")
        identity, slots = row["id"], row["slots"]
        require(type(identity) is str and re.fullmatch("[0-9a-f]{64}", identity) and identity not in records)
        require(type(slots) is list and 1 <= len(slots) <= 2)
        held = set()
        for slot in slots:
            require(type(slot) is list and len(slot) == 2)
            actor, nonce = slot
            _identifier(actor, "account")
            require(type(nonce) is int and nonce >= 0 and (actor, nonce) not in used)
            used.add((actor, nonce))
            held.add((actor, nonce))
        records[identity] = Record(identity, frozenset(held), "imported")
    require(encode(records) == rows)
    return records


def union(left, right):
    result = dict(left)
    occupied = {slot for record in left.values() for slot in record.slots}
    for identity, record in right.items():
        if identity in result:
            require(result[identity].slots == record.slots)
            continue
        require(occupied.isdisjoint(record.slots))
        occupied.update(record.slots)
        result[identity] = record
    require(len(result) <= 128)
    return result


def _network_directory(local, chain, *, create=False):
    private_directory(local.root, HOLD, create=False)
    try:
        return private_directory(local._network(chain), HOLD, create=create)
    except FileNotFoundError:
        require(not create)
        return None


class PortableWallet(WalletApplication):
    """Serialize the reservation snapshot and import with native outbox operations."""

    def _publish_new(self, ledger, envelope):
        # RC7's original submit already holds the instance and outbox locks,
        # checks native holdings and excludes financial networks. Extend that
        # same critical section before native preview, staging and transport.
        chain = ledger.chain_id
        rows = self.records(chain)
        identity = transaction_id(envelope)
        if identity in rows:
            require(verified(self.history, chain, identity))
            return {"id": identity, "delivery": "verified"}
        requested = slots(envelope, chain)
        require(len(rows) < 128 and all(requested.isdisjoint(r.slots) for r in rows.values()))
        return super()._publish_new(ledger, envelope)

    def overview(self, data):
        with self._outbox_lock():
            report = dict(interrupted=[], incomplete=False)

            def retained(chain):
                try:
                    rows = self.records(chain)
                except (OSError, ValueError, KeyError, TypeError):
                    report["incomplete"] = True
                    return []
                report["interrupted"] = sorted(i for i, r in rows.items() if r.location in ("staged", "linked"))
                imported = sorted(i for i, r in rows.items() if r.location == "imported")
                if imported:
                    report["imported"] = imported
                return sorted(rows)

            view = copy(self)
            view._outbox_ids = retained
            return {**WalletApplication.overview(view, data), "outbox_review": report}

    def _receipt(self, chain, identity):
        from cryptogenesis.wallet_sdk import _ID
        require(type(identity) is str and _ID.fullmatch(identity))
        certificate = self.history.receipt(identity)
        if certificate is not None:
            require(type(certificate) is dict and certificate.get("id") == identity
                    and certificate.get("chain_id") == chain and certificate.get("state") == "verified")
        return certificate

    def verify(self, data):
        _object(data, {"chain_id", "id"}, "local receipt")
        with self._outbox_lock():
            chain = self.network.describe()["chain_id"]
            require(chain and chain == data["chain_id"])
            certificate = self._receipt(chain, data["id"])
            removable = False
            if certificate is not None:
                try:
                    if self.history.ledger().chain_id == chain:
                        row = self.records(chain).get(data["id"])
                        removable = row is not None and row.location in ("pending", "imported")
                except (ValueError, OSError, TypeError, KeyError):
                    # Expired checkpoints still allow local receipt inspection.
                    pass
            return dict(certificate=certificate, gateway_report=None, removable=removable)

    def retry(self, data):
        _object(data, {"id"}, "retained receipt")
        with self._outbox_lock():
            chain = self.history.ledger().chain_id
            identity = data["id"]
            require(type(identity) is str and identity in self.records(chain))
            require(self._receipt(chain, identity) is not None)
            return dict(id=identity, delivery="verified")

    def _state(self, head, rows):
        selected = self.network.describe()
        require(selected["scope"] == "research" and selected["chain_id"] == head.chain_id)
        return dict(schema=SCHEMA, chain=head.chain_id, pin=selected["pin"],
                    height=head.height, tip=head.tip, payments=encode(rows))

    def _validate(self, chain, state):
        _object(state, {"schema", "chain", "pin", "height", "tip", "payments"}, "recovery snapshot")
        selected = self.network.describe()
        require(state["schema"] == SCHEMA and state["chain"] == chain == selected["chain_id"]
                and selected["scope"] == "research" and state["pin"] == selected["pin"])
        height = state["height"]
        # Accept a newer head only if its local verified history actually
        # proves the previously saved block. No gateway is queried here.
        with self.history._load(fresh=False) as follower:
            head = follower.ledger
            require(type(height) is int and 1 <= height <= head.height and chain == head.chain_id)
            if head.height == height:
                expected = head.tip
            elif follower.base_height == height:
                expected = follower.base_tip
            else:
                with follower.certified_blocks(newest=True, include_archive=True) as blocks:
                    expected = next((block_id(b["body"]) for b in blocks
                                     if b["body"]["height"] == height), None)
            require(expected is not None and state["tip"] == expected)
        return decode(state["payments"])

    def _imported(self, chain):
        expected = _index(self.vault.root.parent)["reservations"].get(chain)
        folder = _network_directory(self.local, chain)
        if folder is None or not os.path.lexists(folder / STATE):
            require(expected is None)
            return {}
        state = _private_json(folder / STATE)
        require(sha256(canonical(state)).hexdigest() == expected)
        return self._validate(chain, state)

    def records(self, chain):
        return union(inventory(self.local, chain), self._imported(chain))

    def _resume(self, chain, *, restore=None, forget=None):
        """Finish a committed metadata transition. Never dispatch a payment."""
        folder = _network_directory(self.local, chain)
        if folder is None or not os.path.lexists(folder / PENDING):
            return False
        expected = _index(self.vault.root.parent)["reservations"].get(chain)
        current = prior = None
        if os.path.lexists(folder / STATE):
            prior = _private_json(folder / STATE)
            current = sha256(canonical(prior)).hexdigest()
        if current == expected:
            return False
        pending = _private_json(folder / PENDING)
        _object(pending, {"operation", "before", "state"}, "interrupted TEST transition")
        state, operation = pending["state"], pending["operation"]
        if restore is not None:
            # Only the exact encrypted export and same vault name can finish
            # an interrupted import. Sync must never import a vault.
            require(operation == {"restore": restore})
        elif type(operation) is not dict or "forget" not in operation:
            return False
        require(pending["before"] == current and sha256(canonical(state)).hexdigest() == expected)
        intended = self._validate(chain, state)
        local = inventory(self.local, chain)
        union(local, intended)
        if restore is None:
            # This removal was already requested and committed to the index
            # before interruption. Require the complete prior file, a fresh
            # local receipt, and exactly one deletion with no other changes.
            _object(operation, {"forget"}, "verified local removal")
            identity = operation["forget"]
            require(prior is not None and type(identity) is str and (forget is None or forget == identity))
            before = self._validate(chain, prior)
            require(identity in before and identity not in local and self.history.ledger().chain_id == chain)
            require(self._receipt(chain, identity) is not None)
            del before[identity]
            require(before == intended)
        wallet.write_json(folder / STATE, state, replace=True)
        require(self._imported(chain) == intended)
        (folder / PENDING).unlink()
        sync_directory(folder)
        return True

    def sync(self, data):
        result = super().sync(data)
        with self._outbox_lock():
            chain = self.network.describe()["chain_id"]
            if chain:
                self._resume(chain)
        return result

    def _persist(self, head, rows, *, operation=None):
        directory = _network_directory(self.local, head.chain_id, create=True)
        sync_directory(self.local.root)
        state = self._state(head, rows)
        root = self.vault.root.parent
        marker = _index(root)
        journal = directory / PENDING
        if operation is not None:
            # No vault, private keys, passphrase, signed envelope or backup bytes.
            before = marker["reservations"].get(head.chain_id)
            wallet.write_json(journal, dict(operation=operation, before=before, state=state), replace=True)
        marker["reservations"][head.chain_id] = sha256(canonical(state)).hexdigest()
        # Sync the requirement first. A crash before the second replace leaves
        # a conservative hold. Never recreate a missing sidecar from a subset.
        wallet.write_json(root / MARKER, marker, replace=True)
        wallet.write_json(directory / STATE, state, replace=True)
        require(self._imported(head.chain_id) == rows)
        if operation is not None:
            journal.unlink()
            sync_directory(directory)

    def backup(self, data):
        with self._outbox_lock():
            _object(data, {"name", "password", "chain_id"}, "portable TEST backup")
            head = self.history.ledger()
            require(data["chain_id"] == head.chain_id)
            password = _password(data["password"])
            encrypted = self.vault.extract(data["name"])
            self.vault.check_backup(encrypted, password)
            state = self._state(head, self.records(head.chain_id))
            packet = dict(schema=SCHEMA, state=state, vault=encrypted)
            result = {"schema": SCHEMA, "sealed": native_backup._seal(canonical(packet), password)}
            require(len(canonical(result)) <= MAX_STRING)
            return result

    def _unpack(self, data):
        raw = loads(data["backup"])
        if type(raw) is not dict or raw.get("schema") != SCHEMA:
            return None
        _object(raw, {"schema", "sealed"}, "portable TEST backup")
        packet = native_backup._open(raw["sealed"], _password(data["password"]))
        _object(packet, {"schema", "state", "vault"}, "portable TEST content")
        require(packet["schema"] == SCHEMA)
        return packet

    def check_backup(self, data):
        _object(data, {"account", "chain_id", "backup", "password"}, "backup check")
        with self._outbox_lock():
            packet = self._unpack(data)
            if packet is None:
                return super().check_backup(data)
            head = self.history.ledger()
            incoming = self._validate(head.chain_id, packet["state"])
            union(self.records(head.chain_id), incoming)
            reply = super().check_backup({**data, "backup": canonical(packet["vault"]).decode("ascii")})
            return {**reply, "saved_payments": len(incoming)}

    def restore(self, data):
        _object(data, {"name", "backup", "password"}, "wallet restoration")
        with self._outbox_lock():
            packet = self._unpack(data)
            if packet is None:
                return super().restore(data)
            name, password = _identifier(data["name"], "vault"), _password(data["password"])
            head = self.history.ledger()
            rows = self._validate(head.chain_id, packet["state"])
            self.vault.check_backup(packet["vault"], password)
            existing = self.vault._path(name)
            present = existing.exists() or existing.is_symlink()
            if present:
                require(self.vault.extract(name) == packet["vault"])
            operation = sha256(canonical([name, loads(data["backup"])])).hexdigest()
            self._resume(head.chain_id, restore=operation)
            local = inventory(self.local, head.chain_id)
            # Keep each imported hold independently of any matching native file.
            stored = union(self._imported(head.chain_id), rows)
            union(local, stored)  # Validate all IDs, reserved slots and capacity before writing.
            self._persist(head, stored, operation={"restore": operation})
            if not present:
                self.vault.restore(name, packet["vault"], password)
            return {"name": name, "saved_payments": len(rows)}

    def forget(self, data):
        # Keep the selector and confirmation under the same lock as inventory.
        _object(data, {"id", "chain_id"}, "local outbox removal")
        with self._outbox_lock():
            head = self.history.ledger()
            require(data["chain_id"] == head.chain_id and type(data["id"]) is str)
            if self._resume(head.chain_id, forget=data["id"]):
                return {"id": data["id"]}
            stored = self._imported(head.chain_id)
            row = union(inventory(self.local, head.chain_id), stored).get(data["id"])
            require(row is not None and row.location in ("pending", "imported"))
            require(self._receipt(head.chain_id, row.identity) is not None)
            # If interrupted after native removal, the imported hold still survives.
            if row.location == "pending":
                self.local.discard(head.chain_id, row.identity)
            if row.identity in stored:
                del stored[row.identity]
                self._persist(head, stored, operation={"forget": row.identity})
            return {"id": row.identity}
