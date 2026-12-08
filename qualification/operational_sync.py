"""Recover quorum-certified TEST control and service records from interchangeable mirrors."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import fcntl
from hashlib import sha256
from http.client import HTTPConnection, HTTPException, HTTPSConnection
import os
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic, sleep, time
from types import MappingProxyType
from urllib.parse import urlsplit

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.custody import _commitment
from cryptogenesis.ledger import LedgerError, _integer, _object
from cryptogenesis.peer_tls import Endpoint, Topology, _address, _deadline
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet import load_wallet, read_json
from cryptogenesis.wallet_storage import sync_directory

from . import operational_store as store
from . import operational_tasks as tasks
from . import resilience
from .operational_control import Control, MAX_BUNDLE, entry_id, initialize_votes, journal_url
from .operational_review import render


MAX_ORIGINS = 8
TIMEOUT = 3
RECOVERY = "sovereign.operational-recovery.v1"


class MirrorUnavailable(LedgerError):
    """No reachable mirror reached the retained floor."""


def read_bundle(path):
    try:
        return read_bounded(path, MAX_BUNDLE)
    except FileNotFoundError:
        return b""


def retained(control, path, floor):
    data = read_bundle(path)
    view, heads = control.replay(data)
    if floor not in heads:
        raise LedgerError("control history lacks the independently retained floor")
    return data, view, heads


@contextmanager
def writer(path):
    descriptor = os.open(path.with_name(path.name + ".lock"),
                         os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def write_bundle(path, data, *, replace=True):
    if path.is_symlink():
        raise LedgerError("control journal cannot be a symbolic link")
    with TemporaryDirectory(prefix="control-bundle-", dir=path.parent) as temporary:
        stage = Path(temporary) / "journal"
        descriptor = os.open(stage, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(stage, path)
        else:
            os.link(stage, path)
        sync_directory(path.parent)


def commit(control, journal, floor, entry, now=None):
    _object(entry, {"statement", "current", "incoming", "worker"}, "control certificate")
    statement = _object(entry["statement"], label="control statement")
    with writer(journal):
        current, view, heads = retained(control, journal, floor)
        if entry_id(statement) in heads:
            return view, False
        advanced = control.advance(view, entry, int(time()) if now is None else now)
        if now is None:
            control.preview(view, statement, int(time()))
        combined = current + canonical(entry) + b"\n"
        if len(combined) > MAX_BUNDLE:
            raise LedgerError("control journal exceeds its retained bundle limit")
        write_bundle(journal, combined)
    return advanced, True


def fetch(origin):
    url = urlsplit(journal_url(origin))
    connection_type = HTTPSConnection if url.scheme == "https" else HTTPConnection
    with closing(connection_type(url.hostname, url.port, timeout=TIMEOUT)) as conn:
        started = monotonic()
        conn.connect()
        timer = _deadline(conn.sock, TIMEOUT - (monotonic() - started))
        try:
            conn.request("GET", url.path, headers={"Accept": "application/x-ndjson", "Connection": "close"})
            with conn.getresponse() as response:
                values = response.headers.get_all("Content-Length", [])
                if (response.status != 200 or response.chunked or len(values) != 1
                        or not re.fullmatch(r"[0-9]{1,8}", values[0])):
                    raise LedgerError("journal mirror returned an invalid response")
                size = int(values[0])
                if not 1 <= size <= MAX_BUNDLE:
                    raise LedgerError("journal mirror response exceeds its byte bound")
                data = response.read(size)
                if len(data) != size:
                    raise LedgerError("journal mirror response was incomplete")
                return data
        finally:
            timer.cancel()


def journal_routes(view, now):
    return [item["locator"] for item in view.discoveries(now).values() if item["kind"] == "journal"]


def consistent(long, short):
    if long[:len(short)] != short:
        raise LedgerError("conflicting certified control histories require quorum investigation")


def _adopt(control, journal, data, verified, heads):
    with writer(journal):
        current = read_bundle(journal)
        current_view, current_heads = control.replay(current)
        if len(current_heads) > len(heads):
            consistent(current_heads, heads)
            return current_view
        consistent(heads, current_heads)
        if len(heads) > len(current_heads) or not journal.exists():
            write_bundle(journal, data)
    return verified


def export_recovery(control, journal, floor, output, now):
    data, view, _ = retained(control, journal, floor)
    _integer(view.issued_at, 0, now, "recovery head issuance")
    header = {"schema": RECOVERY, "control": control.config, "head": view.head,
              "journal_bytes": len(data), "journal_sha256": sha256(data).hexdigest()}
    write_bundle(output, canonical(header) + b"\n" + data, replace=False)
    return view


def load_recovery(recovery, pin, now):
    raw = read_bounded(recovery, MAX_BYTES + 1 + MAX_BUNDLE)
    header_line, sep, data = raw.partition(b"\n")
    if not sep:
        raise LedgerError("offline recovery file requires a header and journal delimiter")
    header = _object(loads(header_line), {"schema", "control", "head", "journal_bytes", "journal_sha256"},
                     "offline recovery header")
    if (header_line != canonical(header) or header["schema"] != RECOVERY
            or _integer(header["journal_bytes"], 0, MAX_BUNDLE, "recovery journal length") != len(data)
            or header["journal_sha256"] != sha256(data).hexdigest()):
        raise LedgerError("offline recovery file differs from its canonical journal inventory")
    control = Control(header["control"], pin)
    view, heads = control.replay(data)
    if header["head"] != view.head:
        raise LedgerError("offline recovery head differs from the certified journal")
    _integer(view.issued_at, 0, now, "recovery head issuance")
    return control, data, view, heads


def restore_recovery(recovery, pin, journal, floor, now):
    control, data, view, heads = load_recovery(recovery, pin, now)
    if _commitment(floor, "retained control floor") not in heads:
        raise LedgerError("offline recovery lacks the independently retained floor")
    return _adopt(control, journal, data, view, heads)


def recover(control, journal, floor, seeds, now):
    """Adopt an authenticated comparable prefix from independent mirror locations."""
    _commitment(floor, "retained control floor")
    if not 1 <= len(seeds) <= MAX_ORIGINS:
        raise LedgerError("select between one and eight bootstrap mirrors")
    origin_queue = list(dict.fromkeys(journal_url(origin) for origin in seeds))
    local = read_bundle(journal)
    best, best_heads = control.replay(local)
    data = local
    origin_queue.extend(journal_routes(best, now))
    seen, accepted = set(), []
    with ThreadPoolExecutor(max_workers=4) as workers:
        while origin_queue and len(seen) < MAX_ORIGINS:
            batch = []
            for origin in origin_queue:
                if origin not in seen:
                    seen.add(origin)
                    batch.append(origin)
                if len(batch) == 4 or len(seen) == MAX_ORIGINS:
                    break
            origin_queue = [origin for origin in origin_queue if origin not in seen]
            futures = [workers.submit(fetch, origin) for origin in batch]
            for origin, future in zip(batch, futures, strict=True):
                try:
                    body = future.result()
                    view, heads = control.replay(body)
                    _integer(view.issued_at, 0, now, "mirror head issuance")
                except (HTTPException, OSError, ValueError, TypeError, KeyError):
                    continue
                if len(heads) >= len(best_heads):
                    consistent(heads, best_heads)
                    best, best_heads, data = view, heads, body
                else:
                    consistent(best_heads, heads)
                if floor in heads:
                    accepted.append(origin)
            for origin in (*seeds, *journal_routes(best, now)):
                if origin not in seen:
                    origin_queue.append(origin)
    if not accepted or floor not in best_heads:
        raise MirrorUnavailable("no reachable authenticated mirror reached the retained control floor")
    return _adopt(control, journal, data, best, best_heads), accepted


def validator_routes(control, view, topology, now):
    """Use discovery as a route hint while preserving exact enrolled peer identities."""
    endpoints = dict(topology.endpoints)
    for name, item in view.discoveries(now).items():
        if item["kind"] != "validator" or item["domain"] != control.domain or name not in endpoints:
            continue
        route = Endpoint(**item["locator"])
        enrolled = endpoints[name]
        if (route.name, route.pin) != (enrolled.name, enrolled.pin):
            raise LedgerError("validator route tried to replace the enrolled mTLS identity")
        endpoints[name] = Endpoint(route.address, route.port, enrolled.name, enrolled.pin, enrolled.alternate_pins)
    if len({(_address(peer.address), peer.port) for peer in endpoints.values()}) != len(endpoints):
        raise LedgerError("discovered validator routes must remain distinct")
    return Topology(MappingProxyType(endpoints), topology.observer_pins)


def status(view, now):
    _integer(view.issued_at, 0, now, "verified journal issuance")
    _integer(now, view.issued_at, label="control observation time")
    result = {"head": view.head, "revision": view.revision, "epoch": view.epoch,
            "coordinators": sorted(view.coordinators), "eligible_workers": list(view.active_workers),
            "worker": view.worker if now < view.lease_until else None,
            "lease": view.lease if now < view.lease_until else None, "lease_until": view.lease_until,
            "result": view.result, "services": view.discoveries(now), "catalog_until": view.catalog_until}
    if view.checkpoint_revision:
        result.update(checkpoint_revision=view.checkpoint_revision, task_id=view.task_id,
                      task_checkpoint=view.task_checkpoint,
                      eligible_operation="verify-native-test-checkpoint" if view.task_id is None
                      else "backup-native-test-checkpoint")
    return result


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--config", type=Path)
    source.add_argument("--bootstrap", type=Path, help="portable public recovery file")
    parser.add_argument("--pin", required=True)
    storage = parser.add_mutually_exclusive_group(required=True)
    storage.add_argument("--journal", type=Path)
    storage.add_argument("--store", type=Path, help="transactional control journal")
    parser.add_argument("--floor", required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    report = commands.add_parser("status")
    report.add_argument("--format", choices=("json", "html"), default="json")
    report.add_argument("--lang", choices=("en", "fr"), default="en")
    report.add_argument("--resilience-register", type=Path)
    report.add_argument("--resilience-pin")
    report.add_argument("--continuity-dependencies", type=Path)
    commands.add_parser("schedule")
    supervise = commands.add_parser("supervise", help="propose a catalog renewal or an eligible assignment")
    supervise.add_argument("--renew-before", type=int, required=True)
    supervise.add_argument("--lifetime", type=int, required=True)
    init = commands.add_parser("init-store", help="initialize a store or import the original flat journal")
    init.add_argument("--legacy", type=Path)
    archive = commands.add_parser("archive-store", help="export and verify a clean recovery of a control store")
    archive.add_argument("--output", required=True, type=Path)
    commands.add_parser("restore-store", help="restore a new store from an authenticated archive directory")
    commands.add_parser("propose-checkpoint", help="prepare an unsigned checkpoint of the verified control state")
    successor = commands.add_parser("propose-task", help="prepare the next approved TEST checkpoint backup")
    successor.add_argument("--checkpoint", required=True, type=Path)
    run = commands.add_parser("execute-backup", help="prepare a scoped public backup for the current assignment")
    run.add_argument("--archive", required=True, type=Path)
    run.add_argument("--output", required=True, type=Path)
    propose = commands.add_parser("propose-workers", help="prepare an unsigned replacement policy")
    propose.add_argument("--workers", required=True, type=Path)
    proof = commands.add_parser("worker-proof", help="prove possession or verify and sign an assigned result")
    proof.add_argument("--role", required=True)
    proof.add_argument("--wallet", required=True, type=Path)
    proof.add_argument("--statement", required=True, type=Path)
    proof.add_argument("--archive", type=Path)
    verify = commands.add_parser("verify")
    verify.add_argument("--archive", required=True, type=Path)
    mirror = commands.add_parser("recover")
    mirror.add_argument("--origin", action="append", required=True)
    mirror.add_argument("--poll-seconds", type=int, help="retry mirror discovery at this interval")
    export = commands.add_parser("export-recovery", help="retain the authenticated public journal and configuration")
    export.add_argument("--output", required=True, type=Path)
    commands.add_parser("restore-recovery", help="restore using the independently pinned --bootstrap file")
    apply = commands.add_parser("commit")
    apply.add_argument("--entry", required=True, type=Path)
    for action in ("init-votes", "vote"):
        vote = commands.add_parser(action)
        vote.add_argument("--wallet", required=True, type=Path)
        vote.add_argument("--vote-journal", required=True, type=Path)
        vote.add_argument("--role", required=True)
        if action == "vote":
            vote.add_argument("--purpose", choices=("current", "incoming"), required=True)
            vote.add_argument("--statement", required=True, type=Path)
            vote.add_argument("--worker-proof", type=Path)
            vote.add_argument("--archive", type=Path)
    args = parser.parse_args(argv)
    if args.action == "status":
        resilience_inputs = (args.resilience_register, args.resilience_pin, args.continuity_dependencies)
        if any(resilience_inputs) and not all(resilience_inputs):
            parser.error("resilience status requires --resilience-register, --resilience-pin and --continuity-dependencies")
    if args.action == "restore-recovery" and args.bootstrap is None:
        parser.error("restore-recovery requires --bootstrap")
    if args.action in ("init-store", "archive-store", "restore-store") and args.store is None:
        parser.error(f"{args.action} requires --store")
    if args.action in ("recover", "export-recovery", "restore-recovery") and args.journal is None:
        parser.error(f"{args.action} requires a flat --journal")
    if args.action == "restore-store" and args.bootstrap is None:
        parser.error("restore-store requires a --bootstrap directory")
    try:
        if args.action == "restore-recovery":
            view = restore_recovery(args.bootstrap, args.pin, args.journal, args.floor, int(time()))
            print(canonical(status(view, int(time()))).decode("ascii"))
            return
        if args.bootstrap is not None and args.bootstrap.is_dir():
            control = Control(store.archive_manifest(args.bootstrap)["configuration"], args.pin)
        elif args.bootstrap is not None:
            control, _, _, _ = load_recovery(args.bootstrap, args.pin, int(time()))
        else:
            control = Control(read_json(args.config), args.pin)
        if args.action == "init-store":
            view = store.initialize(args.store, control, args.floor, legacy=args.legacy)
            print(canonical(status(view, int(time()))).decode("ascii"))
            return
        if args.action == "restore-store":
            view = store.restore(args.store, control, args.floor, args.bootstrap)
            print(canonical(status(view, int(time()))).decode("ascii"))
            return
        if args.action == "archive-store":
            with writer(args.output), closing(tasks.database(args.store)) as db:
                manifest = store.export(db, control, args.floor, args.output)
            print(canonical({"head": manifest["head"], "revision": manifest["revision"],
                             "segments": manifest["segments"], "clean_restore_verified": True}).decode("ascii"))
            return
        if args.action == "export-recovery":
            view = export_recovery(control, args.journal, args.floor, args.output, int(time()))
            print(canonical(status(view, int(time()))).decode("ascii"))
            return
        if args.action == "recover":
            if args.poll_seconds is not None:
                _integer(args.poll_seconds, 1, 60, "recovery poll interval")
            while True:
                now = int(time())
                try:
                    view, sources = recover(control, args.journal, args.floor, args.origin, now)
                    print(canonical({**status(view, now), "verified_origins": sources}).decode("ascii"), flush=True)
                except (OSError, ValueError) as error:
                    if args.poll_seconds is None:
                        raise
                    # Conflicts require investigation and must stop automatic adoption.
                    if not isinstance(error, MirrorUnavailable):
                        raise
                    print(canonical({"state": "waiting-for-mirror", "floor": args.floor}).decode("ascii"), flush=True)
                if args.poll_seconds is None:
                    return
                sleep(args.poll_seconds)
        if args.action == "commit":
            entry = read_json(args.entry)
            if args.store is None:
                view, appended = commit(control, args.journal, args.floor, entry)
            else:
                with closing(tasks.database(args.store, write=True)) as db:
                    view, appended = store.commit(db, control, args.floor, entry)
            print(canonical({**status(view, int(time())), "appended": appended}).decode("ascii"))
            return
        if args.store is None:
            _, view, _ = retained(control, args.journal, args.floor)
        else:
            with closing(tasks.database(args.store)) as db:
                view = store.read(db, control, args.floor)
        if args.action == "schedule":
            result = control.schedule(view, int(time()))
        elif args.action == "supervise":
            result = control.supervise(view, int(time()), args.renew_before, args.lifetime)
        elif args.action == "propose-checkpoint":
            now = int(time())
            result = control.proposal(view, "checkpoint", {"projection": control.projection(view)}, now)
            control.preview(view, result, now)
        elif args.action == "propose-task":
            now = int(time())
            result = control.proposal(view, "next-task", {"previous_result": view.result,
                                      "checkpoint": read_json(args.checkpoint)}, now)
            control.preview(view, result, now)
        elif args.action == "execute-backup":
            result = control.execute_backup(view, args.archive, args.output, int(time()))
        elif args.action == "propose-workers":
            now = int(time())
            result = control.proposal(view, "replace-workers", {"workers": read_json(args.workers)}, now)
            control.preview(view, result, now)
        elif args.action == "worker-proof":
            keys = load_wallet(args.wallet, control.crypto)
            result = control.prove_worker(view, read_json(args.statement), args.role, keys, int(time()),
                                          archive=args.archive)
        elif args.action == "verify":
            result = control.verify_archive(view, args.archive)
        elif args.action in ("init-votes", "vote"):
            keys = load_wallet(args.wallet, control.crypto)
            if args.action == "init-votes":
                initialize_votes(args.vote_journal, control, args.role, keys)
                return
            proof = read_json(args.worker_proof) if args.worker_proof else {}
            with closing(tasks.database(args.vote_journal, write=True)) as db:
                result = control.reserve_vote(db, view, read_json(args.statement), proof, args.purpose,
                                              args.role, keys, archive=args.archive)
        else:
            now = int(time())
            result = status(view, now)
            register = None
            if args.resilience_register is not None:
                register, order = resilience.load_register(
                    args.resilience_register, args.continuity_dependencies, args.resilience_pin)
                result["resilience"] = resilience.assess(register, order, args.resilience_pin)
            if args.format == "html":
                print(render(result, control.checkpoint(view), args.floor, now, args.lang,
                             resilience_register=register))
                return
        print(canonical(result).decode("ascii"))
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as error:
        parser.exit(2, f"operational control refused: {error}\n")


if __name__ == "__main__":
    main()
