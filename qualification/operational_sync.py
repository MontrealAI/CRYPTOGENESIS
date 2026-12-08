"""Recover quorum-certified TEST control and service records from interchangeable mirrors."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import fcntl
from http.client import HTTPConnection, HTTPException, HTTPSConnection
import os
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic, sleep, time
from types import MappingProxyType
from urllib.parse import urlsplit

from cryptogenesis.codec import canonical
from cryptogenesis.custody import _commitment
from cryptogenesis.ledger import LedgerError, _integer, _object
from cryptogenesis.peer_tls import Endpoint, Topology, _address, _deadline
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet import load_wallet, read_json
from cryptogenesis.wallet_storage import sync_directory

from . import operational_tasks as tasks
from .operational_control import Control, MAX_BUNDLE, entry_id, initialize_votes, journal_url


MAX_ORIGINS = 8
TIMEOUT = 3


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


def write_bundle(path, data):
    if path.is_symlink():
        raise LedgerError("control journal cannot be a symbolic link")
    with TemporaryDirectory(prefix="control-bundle-", dir=path.parent) as temporary:
        stage = Path(temporary) / "journal"
        descriptor = os.open(stage, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(stage, path)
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
    with writer(journal):
        current = read_bundle(journal)
        current_view, current_heads = control.replay(current)
        if len(current_heads) > len(best_heads):
            consistent(current_heads, best_heads)
            return current_view, accepted
        consistent(best_heads, current_heads)
        if len(best_heads) > len(current_heads):
            write_bundle(journal, data)
    return best, accepted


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
    _integer(now, view.issued_at, label="control observation time")
    return {"head": view.head, "revision": view.revision, "epoch": view.epoch,
            "coordinators": sorted(view.coordinators), "eligible_workers": list(view.active_workers),
            "worker": view.worker if now < view.lease_until else None,
            "lease": view.lease if now < view.lease_until else None, "lease_until": view.lease_until,
            "result": view.result, "services": view.discoveries(now), "catalog_until": view.catalog_until}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--journal", required=True, type=Path)
    parser.add_argument("--floor", required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("status")
    commands.add_parser("schedule")
    verify = commands.add_parser("verify")
    verify.add_argument("--archive", required=True, type=Path)
    mirror = commands.add_parser("recover")
    mirror.add_argument("--origin", action="append", required=True)
    mirror.add_argument("--poll-seconds", type=int, help="retry mirror discovery at this interval")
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
    try:
        control = Control(read_json(args.config), args.pin)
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
            view, appended = commit(control, args.journal, args.floor, read_json(args.entry))
            print(canonical({**status(view, int(time())), "appended": appended}).decode("ascii"))
            return
        _, view, _ = retained(control, args.journal, args.floor)
        if args.action == "schedule":
            result = control.schedule(view, int(time()))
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
            result = status(view, int(time()))
        print(canonical(result).decode("ascii"))
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as error:
        parser.exit(2, f"operational control refused: {error}\n")


if __name__ == "__main__":
    main()
