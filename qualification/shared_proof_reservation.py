"""Reserve physical bytes for the immutable shared TEST proof archive."""

import os
from contextlib import closing
from sqlite3 import connect

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError
from cryptogenesis.research_storage import sha256
from cryptogenesis.wallet_storage import sync_directory


class SharedProofReservation:
    """Deduplicate public content reservations across independent local stores."""

    filename = "test-public-retention.sqlite3"

    @classmethod
    def create(cls, directory, capacity):
        if type(capacity) is not int or capacity <= 0:
            raise LedgerError("a shared TEST proof archive needs a positive reservation")
        path = directory / cls.filename
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        os.close(descriptor)
        with closing(connect(path)) as database, database:
            database.execute("PRAGMA journal_mode=WAL")
            database.execute("CREATE TABLE budget (slot INTEGER PRIMARY KEY, bytes INTEGER, reserved INTEGER)")
            database.execute("CREATE TABLE content (identity TEXT PRIMARY KEY, bytes INTEGER)")
            database.execute("INSERT INTO budget VALUES (1, ?, 0)", (capacity,))
        sync_directory(directory)

    def __init__(self, directory, capacity):
        path = directory / self.filename
        if path.is_symlink():
            raise LedgerError("shared TEST proof reservation cannot be a symbolic link")
        self.database = connect(path.absolute().as_uri() + "?mode=rw", uri=True, isolation_level=None, timeout=10)
        try:
            self.database.execute("PRAGMA synchronous=FULL")
            if self.database.execute("SELECT bytes FROM budget WHERE slot=1").fetchone() != (capacity,):
                raise LedgerError("shared TEST archive differs from the configured physical reservation")
        except BaseException:
            self.close()
            raise

    def close(self):
        self.database.close()

    def _missing(self, content):
        placeholders = ",".join("?" for _ in content)
        rows = dict(self.database.execute(f"SELECT identity, bytes FROM content WHERE identity IN ({placeholders})",
                                          tuple(content)))
        if any(size != content[identity] for identity, size in rows.items()):
            raise LedgerError("an existing shared TEST proof reservation differs from its content")
        return {identity: size for identity, size in content.items() if identity not in rows}

    def reserve(self, prepared):
        content = {identity: len(raw) for identity, raw in prepared.pages.items()}
        manifest = canonical(prepared.manifest) + b"\n"
        content["manifest/" + sha256(manifest)] = len(manifest)
        if not self._missing(content):
            return
        # Reserve before any durable links are published. A crash after the
        # reservation can only leave an idempotently reusable allocation.
        self.database.execute("BEGIN IMMEDIATE")
        try:
            missing = self._missing(content)
            needed = sum(missing.values())
            updated = self.database.execute("UPDATE budget SET reserved=reserved+? WHERE slot=1 AND reserved+?<=bytes",
                                            (needed, needed))
            if updated.rowcount != 1:
                raise LedgerError("shared certified TEST proof storage reservation exhausted")
            self.database.executemany("INSERT INTO content VALUES (?, ?)", missing.items())
            self.database.execute("COMMIT")
        except BaseException:
            self.database.execute("ROLLBACK")
            raise
