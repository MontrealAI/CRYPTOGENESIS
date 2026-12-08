"""Transactional TEST control journal with keyless, bounded archive segments."""

from contextlib import closing, contextmanager
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time

from cryptogenesis.codec import canonical
from cryptogenesis.custody import _commitment
from cryptogenesis.ledger import LedgerError, _integer, _object
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet import read_json, write_json
from cryptogenesis.wallet_storage import sync_directory

from .operational_control import MAX_BUNDLE, MAX_ENTRIES, entry_id
from .operational_tasks import database


ARCHIVE = "sovereign.operational-control-archive.v1"


def _scan(db, control):
    if db.execute("SELECT pin FROM control").fetchone() != (control.pin,):
        raise LedgerError("control store differs from its independently retained configuration")
    view = control.initial
    for revision, head, body in db.execute("SELECT revision, head, body FROM certificates ORDER BY revision"):
        view = control.replay_entry(view, body)
        if (revision, head) != (view.revision, view.head):
            raise LedgerError("stored certificate index disagrees with its verified state")
        yield view, body


def read(db, control, floor):
    view = control.initial
    found = view.head == _commitment(floor, "retained control floor")
    for view, _ in _scan(db, control):
        found |= view.head == floor
    if not found:
        raise LedgerError("control store lacks the independently retained floor")
    return view


def _append(db, view, body):
    db.execute("INSERT INTO certificates VALUES (?, ?, ?)", (view.revision, view.head, body))


def commit(db, control, floor, entry, now=None):
    _object(entry, {"statement", "current", "incoming", "worker"}, "control certificate")
    statement = _object(entry["statement"], label="control statement")
    with db:
        db.execute("BEGIN IMMEDIATE")
        view = read(db, control, floor)
        if db.execute("SELECT 1 FROM certificates WHERE head=?", (entry_id(statement),)).fetchone():
            return view, False
        advanced = control.advance(view, entry, int(time()) if now is None else now)
        if now is None:
            control.preview(view, statement, int(time()))
        _append(db, advanced, canonical(entry))
    return advanced, True


@contextmanager
def _new_store(path, control):
    with TemporaryDirectory(prefix="operational-store-", dir=path.parent) as temporary:
        staged = Path(temporary) / "control.sqlite"
        staged.touch(mode=0o600)
        with closing(database(staged, write=True)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE control (pin TEXT PRIMARY KEY)")
            db.execute("INSERT INTO control VALUES (?)", (control.pin,))
            db.execute("CREATE TABLE certificates (revision INTEGER PRIMARY KEY, head TEXT UNIQUE NOT NULL, "
                       "body BLOB NOT NULL)")
            yield db
        with staged.open("rb") as stream:
            os.fsync(stream.fileno())
        os.link(staged, path)
        sync_directory(path.parent)


def _lines(data, *, segmented=True):
    if data and not data.endswith(b"\n"):
        raise LedgerError("control segment lacks its terminal delimiter")
    rows = data.split(b"\n")[:-1]
    if segmented and len(rows) > MAX_ENTRIES:
        raise LedgerError("control segment exceeds its certified entry bound")
    return rows


def initialize(path, control, floor, *, legacy=None):
    """Import an existing v1 journal without changing any certificate bytes."""
    found = control.pin == _commitment(floor, "retained control floor")
    view = control.initial
    with _new_store(path, control) as db:
        if legacy is not None:
            for body in _lines(read_bounded(legacy, MAX_BUNDLE), segmented=False):
                view = control.replay_entry(view, body)
                _append(db, view, body)
                found |= view.head == floor
        if not found:
            raise LedgerError("initial control store lacks the independently retained floor")
        _integer(view.issued_at, 0, int(time()), "imported journal issuance")
    return view


def archive_manifest(directory):
    if directory.is_symlink() or not directory.is_dir():
        raise LedgerError("choose a regular control archive directory")
    manifest = _object(read_json(directory / "archive.json"),
                       {"schema", "configuration", "segments", "revision", "head"}, "control archive manifest")
    if manifest["schema"] != ARCHIVE:
        raise LedgerError("unsupported control archive format")
    _integer(manifest["revision"], label="archive terminal revision")
    _integer(manifest["segments"], 0, manifest["revision"], "archive segment count")
    _commitment(manifest["head"], "archive terminal head")
    return manifest


def restore(path, control, floor, directory):
    """Re-verify the complete prefix from its original configuration before publishing a fresh store."""
    manifest = archive_manifest(directory)
    if manifest["configuration"] != control.config:
        raise LedgerError("archive contains a different control configuration")
    view = control.initial
    found = view.head == _commitment(floor, "retained control floor")
    with _new_store(path, control) as db:
        for index in range(manifest["segments"]):
            rows = _lines(read_bounded(directory / f"{index:020d}.jsonl", MAX_BUNDLE))
            if not rows:
                raise LedgerError("control archive contains an empty segment")
            for body in rows:
                view = control.replay_entry(view, body)
                _append(db, view, body)
                found |= view.head == floor
        if (view.revision, view.head) != (manifest["revision"], manifest["head"]) or not found:
            raise LedgerError("control archive lacks its certified terminal state or independently retained floor")
        _integer(view.issued_at, 0, int(time()), "restored journal issuance")
    return view


def export(db, control, floor, destination):
    """Verify, archive and exercise a clean restoration before publishing public history."""
    if destination.exists() or destination.is_symlink():
        raise LedgerError("choose a new control archive directory")
    with TemporaryDirectory(prefix="operational-archive-", dir=destination.parent) as temporary:
        staging = Path(temporary) / "archive"
        staging.mkdir(mode=0o700)

        def write_segment(index, rows):
            with (staging / f"{index:020d}.jsonl").open("xb") as stream:
                stream.writelines(rows)
                stream.flush()
                os.fsync(stream.fileno())

        index, size, rows = 0, 0, []
        view = control.initial
        found = view.head == _commitment(floor, "retained control floor")
        with db:
            db.execute("BEGIN")
            for view, body in _scan(db, control):
                found |= view.head == floor
                line = body + b"\n"
                if rows and (len(rows) >= MAX_ENTRIES or size + len(line) > MAX_BUNDLE):
                    write_segment(index, rows)
                    index, size, rows = index + 1, 0, []
                rows.append(line)
                size += len(line)
        if not found:
            raise LedgerError("control store lacks the independently retained floor")
        if rows:
            write_segment(index, rows)
            index += 1
        manifest = {"schema": ARCHIVE, "configuration": control.config, "segments": index,
                    "revision": view.revision, "head": view.head}
        write_json(staging / "archive.json", manifest)
        recovered = restore(Path(temporary) / "verification.sqlite", control, view.head, staging)
        if recovered != view:
            raise LedgerError("restored control archive differs from the certified source")
        if destination.exists() or destination.is_symlink():
            raise LedgerError("control archive destination appeared during verification")
        sync_directory(staging)
        os.rename(staging, destination)
        sync_directory(destination.parent)
    return manifest
