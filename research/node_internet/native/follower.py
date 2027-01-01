"""Follow one pinned valueless TEST profile. No account, signer, enrollment or submission."""
import argparse
import asyncio
from contextlib import ExitStack
from hashlib import sha256
import math
import os
from pathlib import Path
import platform
import random
import shutil
import sqlite3
import ssl
import sys
import time

import cryptography
from cryptography.exceptions import InvalidSignature

from cryptogenesis import history, wallet, wallet_sdk
from cryptogenesis.codec import canonical
from cryptogenesis.wallet_network import inspect_profile
from cryptogenesis.wallet_storage import private_directory, private_lock
from qualification.internet.observer import read, write
from qualification.internet.routes import Budget, require
from qualification.unified_network import StandardCrypto
from service import (CapacityHold, Endpoint, Limits, Meter, MIB, Publication, Replica, Server,
                     UpstreamBook, database)

SCHEMA = "omega.native.follower.v1"
CHECKS = (ValueError, TypeError, KeyError, IndexError, InvalidSignature, AttributeError)
OPERATIONAL = (*CHECKS, sqlite3.Error, OSError, CapacityHold)
RANDOM = random.SystemRandom()


def emit(record):
    print(canonical(record).decode("ascii"), flush=True)


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("positive integer required")
    return number


def args_for(argv):
    parser = argparse.ArgumentParser(prog="omega-follow", description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("doctor", help="check host dependencies without network access")
    demo = actions.add_parser("demo", help="disposable loopback exercise using generated TEST evidence")
    demo.add_argument("--validators", action="store_true", help="run four ephemeral native validators over mTLS")
    actions.add_parser("fixture", help="serve disposable loopback evidence until stdin closes")
    for mode in ("watch", "audit"):
        p = actions.add_parser(mode)
        p.add_argument("settings", type=Path)
        p.add_argument("pin", help="independent SHA-256 of canonical settings")
        p.add_argument("home", type=Path)
        p.add_argument("--receipt", help="original 64-character transaction ID")
        p.add_argument("--loopback", action="store_true", help="strictly local disposable TEST sources only")
        p.add_argument("--min-free-mib", type=positive, default=128)
        p.add_argument("--max-db-mib", type=positive)
        if mode == "watch":
            p.add_argument("--once", action="store_true")
            p.add_argument("--catalog", type=Path, help="optional signed routes.json from another channel")
            p.add_argument("--mirror", nargs=4, metavar=("BIND_IP", "PORT", "CERT_PEM", "KEY_PEM"))
            p.add_argument("--advertise", help="approved literal public IP mapped to the listener on public port 443")
            p.add_argument("--interval", type=positive, default=30, help="seconds between steady-state polls")
            p.add_argument("--max-backoff", type=positive, default=300)
            p.add_argument("--connections", type=positive, default=8)
            p.add_argument("--timeout", type=positive, default=10)
            p.add_argument("--page", type=positive, default=64)
            p.add_argument("--mib", type=positive, default=32)
            p.add_argument("--probes", type=positive, default=24)
            p.add_argument("--fanout", type=positive, default=4)
            p.add_argument("--in-mib-hour", type=positive)
            p.add_argument("--out-mib-hour", type=positive)
    return parser.parse_args(argv)


def doctor():
    crypto = StandardCrypto()
    require(sys.version_info >= (3, 12) and ssl.HAS_TLSv1_3 and os.name == "posix", "TEST host requirements")
    return dict(status="ready", python=platform.python_version(), system=platform.system(),
                arch=platform.machine(), cryptography=cryptography.__version__, sqlite=sqlite3.sqlite_version,
                openssl=crypto.version, tls13=True, signing=False)


def authenticate(config, pin):
    require(sha256(canonical(config)).hexdigest() == pin, "untrusted settings")
    require(set(config) == {"profile", "pin", "seeds", "route_policy"}, "dual-family settings required")
    profile = config["profile"]
    require(inspect_profile(profile, config["pin"]) == "research" and
            profile["genesis"]["launch_profile"] == "pq-only-valueless-v1", "TEST only")
    history.require_dual_family_witnesses(profile["witness_policy"])
    UpstreamBook(config, StandardCrypto())
    require(type(config["seeds"]) is list and len({s["body"]["identity"] for s in config["seeds"]}) >= 2,
            "multiple bootstrap identities required")


def import_catalog(stream, path, lab):
    """An out-of-band contact refresh is valid only under the original pinned publisher keys."""
    book = wallet.read_json(path)
    body = stream.book.verify(book, lab)
    with stream._write():
        prior = read(stream.db, "catalog")
        if prior:
            old = stream.book.verify(prior, lab, current=False)
            if body["generation"] == old["generation"]:
                if canonical(body) != canonical(old):
                    write(stream.db, "route_conflict", max(body["generation"], read(stream.db, "route_conflict", 0)))
                    return "ConflictingCatalog"
                return None
            if body["generation"] < old["generation"] or body["issued"] < old["issued"]:
                return "StaleCatalog"
        write(stream.db, "catalog", book)
    return None


class Backoff:
    """Catch up quickly, poll slowly at rest and randomize retries after loss."""

    def __init__(self, interval, maximum):
        self.interval, self.maximum, self.delay = interval, maximum, 0

    def next(self, healthy, advanced):
        if healthy or advanced:
            self.delay = 0
            return 1 if advanced else self.interval
        self.delay = min(self.maximum, max(2, self.delay * 2))
        return RANDOM.randint(max(1, math.ceil(self.delay / 2)), self.delay)


def output(options, profile, *, poll=None, server=None, delay=0, failure=None):
    poll = poll or {}
    verified, historical = poll.get("verified"), poll.get("historical")
    match = (verified or historical or {}).get("receipt")
    mirror = server.publication if server else None
    path = options.home / "observer.db"
    report = dict(schema=SCHEMA, scope="isolated-test" if options.loopback else "test",
                  status=poll.get("status", "hold"), role=mirror.route["body"]["role"]
                  if mirror and mirror.route else "observer", chain=profile["chain_id"],
                  signing=False, observed_at=int(time.time()), retry_seconds=delay,
                  published=poll.get("published", 0), staged=poll.get("staged", 0),
                  advanced=poll.get("advanced", 0), witness_target=poll.get("witness_target"),
                  verified=verified, historical=historical,
                  receipt_found=bool(match) if options.receipt else None,
                  catalog_generation=poll.get("catalog_generation"),
                  peers=len(poll.get("routes", [])), requests=poll.get("requests", 0),
                  reachable_catalog_tls=poll.get("reachable_catalog_tls", 0),
                  verified_source_tls=poll.get("verified_source_tls", 0),
                  payload_reserved=poll.get("payload_reserved", 0),
                  storage_bytes=path.stat().st_size if path.is_file() else 0,
                  free_bytes=shutil.disk_usage(options.home).free,
                  served_bytes=server.sent if server else 0, served_objects=server.objects if server else 0,
                  refused_objects=server.refused if server else 0, mirror_ready=bool(mirror and mirror.ready()),
                  failures=[failure] if failure else sorted(set(poll.get("failures", []))))
    if options.action == "watch":
        try:
            wallet.write_json(options.home / "health.json", report, replace=True)
        except (OSError, ValueError):
            report["status"] = "hold"
            report["verified"] = None
            report["failures"].append("HealthWriteError")
    emit(report)
    return int(report["status"] == "hold" or report["receipt_found"] is False)


async def session(options, config, backoff, limits):
    home, lab = options.home, options.loopback
    auditing = options.action == "audit"
    endpoint = None
    if not auditing and options.mirror:
        host, port, cert, key = options.mirror
        endpoint = Endpoint.open(host, int(port), Path(cert), Path(key), lab=lab, advertised=options.advertise)
    limits.check_disk(home)
    with ExitStack() as stack:
        db = database(home / "observer.db")
        stack.callback(db.close)
        stream = Replica(db, config, options.pin, home, limits, endpoint.tls if endpoint else None)
        stack.callback(stream.close)
        if auditing:
            return output(options, stream.profile, poll=stream.audit(options.receipt))
        costs = database(home / "usage.db")
        stack.callback(costs.close)
        meter = Meter(costs, limits)
        server = None
        try:
            if endpoint:
                mirror = Publication(stream, endpoint, lab)
                try:
                    mirror.refresh()
                except CHECKS:
                    pass  # An expired checkpoint must not prevent the next network refresh.
                server = Server(mirror, meter, options.connections, options.timeout)
                await server.start()
            while True:
                limits.check_disk(home, db)
                extra = []
                if options.catalog:
                    try:
                        result = import_catalog(stream, options.catalog, lab)
                        if result:
                            extra.append(result)
                    except (*CHECKS, OSError) as exc:
                        extra.append(type(exc).__name__)
                try:
                    hour, reserved = meter.reserve("rx", options.mib * MIB)
                except CapacityHold:
                    # An inbound quota does not invalidate an existing, current witnessed prefix.
                    local = stream.audit()
                    poll = dict(status="hold", failures=["CapacityHold"], published=local["published"],
                                staged=local["staged"], advanced=0)
                else:
                    budget = Budget(page=options.page, payload=reserved, probes=options.probes,
                                    fanout=options.fanout, timeout=options.timeout)
                    stream.sources.clear()
                    poll = await stream.poll(options.receipt, lab=lab, budget=budget)
                    meter.settle(hour, reserved, poll["payload_reserved"])
                    poll["reachable_catalog_tls"] = len(stream.book.reachable)
                    poll["verified_source_tls"] = len(stream.sources)
                if server:
                    try:
                        mirror.refresh()
                    except CHECKS as exc:
                        extra.append(type(exc).__name__)
                poll["failures"].extend(extra)
                delay = 0 if options.once else backoff.next(poll["status"] == "verified", poll["advanced"])
                code = output(options, stream.profile, poll=poll, server=server, delay=delay)
                if options.once:
                    return code
                await asyncio.sleep(delay)
        finally:
            if server:
                await server.close()


async def supervise(options):
    config = wallet.read_json(options.settings)
    authenticate(config, options.pin)
    if options.receipt is not None:
        wallet_sdk.certify((), options.receipt)
    watch = options.action == "watch"
    if watch:
        require(not (options.mirror and options.once) and (options.mirror or not options.advertise),
                "continuous watch is required for a mirror")
        if options.mirror:
            Endpoint.open(options.mirror[0], int(options.mirror[1]), Path(options.mirror[2]),
                          Path(options.mirror[3]), lab=options.loopback, advertised=options.advertise)
    if not watch:
        require((options.home / "observer.db").is_file(), "no local history")
    home = private_directory(options.home, "private observer directory required", create=watch)
    backoff = Backoff(options.interval, options.max_backoff) if watch else None
    limits = Limits(options.min_free_mib * MIB, options.max_db_mib and options.max_db_mib * MIB,
                    options.in_mib_hour * MIB if watch and options.in_mib_hour else None,
                    options.out_mib_hour * MIB if watch and options.out_mib_hour else None)
    with private_lock(home / "observer.lock"):
        while True:
            try:
                return await session(options, config, backoff, limits)
            except OPERATIONAL as exc:
                delay = backoff.next(False, False) if watch and not options.once else 0
                code = output(options, config["profile"], failure=type(exc).__name__, delay=delay)
                if not delay:
                    return code
                await asyncio.sleep(delay)


def main(argv=None):
    options = args_for(sys.argv[1:] if argv is None else argv)
    os.umask(0o077)
    try:
        if options.action == "doctor":
            emit(doctor())
            return 0
        if options.action in ("demo", "fixture"):
            from demo import demo
            result = asyncio.run(demo(fixture=options.action == "fixture",
                                      processes=getattr(options, "validators", False)))
            if result:
                emit(result)
            return 0
        return asyncio.run(supervise(options))
    except OPERATIONAL as exc:
        emit(dict(schema=SCHEMA, status="hold", failures=[type(exc).__name__], signing=False))
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
