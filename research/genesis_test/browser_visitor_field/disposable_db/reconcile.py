"""Test-only reader for closed, disposable SQLite fixtures. No field controller."""
import os
import sqlite3
import stat


def private_existing(path, kind):
    metadata = path.lstat()
    if (not kind(metadata.st_mode) or metadata.st_uid != os.geteuid()
            or metadata.st_mode & 0o077):
        raise ValueError("expected private test input")


def sql_snapshot(path):
    private_existing(path, stat.S_ISREG)
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
