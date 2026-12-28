"""One keyless TEST observer. Persist only fully replayed native certificates."""
import argparse
import asyncio
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import time

from cryptogenesis import history, ledger, wallet_sdk
from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_network import inspect_profile
from qualification.native_history import NativeHistory
from qualification.unified_network import StandardCrypto
from cryptogenesis.wallet_storage import private_lock
from .routes import Budget, Transport, check, discover, require


def install(db, config, pin):
    require(sha256(canonical(config)).hexdigest() == pin, "untrusted TEST settings")
    profile = config["profile"]
    require(inspect_profile(profile, config["pin"]) == "research"
            and profile["genesis"]["launch_profile"] == "pq-only-valueless-v1", "TEST only")
    history.require_dual_family_witnesses(profile["witness_policy"])
    seeds = config["seeds"]
    require(type(seeds) is list and len({s["body"]["identity"] for s in seeds}) >= 2,
            "need multiple bootstrap identities")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value BLOB NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS seals (height INTEGER PRIMARY KEY, value BLOB NOT NULL)")
    with db:
        db.execute("INSERT OR IGNORE INTO settings VALUES ('network',?)", (canonical(config["pin"]),))
        require(read(db, "network") == config["pin"], "different network")


def read(db, key, default=None):
    item = db.execute("SELECT value FROM settings WHERE name=?", (key,)).fetchone()
    return loads(item[0]) if item else default


def write(db, key, value):
    db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, canonical(value)))


def seal(db, h):
    return loads(db.execute("SELECT value FROM seals WHERE height=?", (h,)).fetchone()[0])


def authenticate(profile, bundle, previous):
    return history.authenticate(profile["witness_policy"], profile["witness_pin"], bundle,
                                at_unix=int(time.time()), minimum_height=profile["minimum_height"],
                                previous=previous, backend=StandardCrypto())


async def synchronize(db, profile, io, peer, receipt):
    previous = read(db, "checkpoint")
    old = read(db, "head")
    head = await io.get(peer, "head")
    height, tip = head["height"], head["tip"]
    anchor, keys = authenticate(profile, head["checkpoint"], previous)
    start = old["height"] if old else 0
    require(type(height) is int and height >= max(start, anchor["height"]), "rollback")
    target = min(height, start + io.budget.page)
    require(target >= anchor["height"], "increase replay page to reach witness floor")
    with db:
        for h in range(start + 1, target + 1):
            data = await io.get(peer, f"seals/{h:08d}")
            db.execute("INSERT INTO seals VALUES (?,?)", (h, canonical(data)))
        with closing(NativeHistory(profile["genesis"], profile["chain_id"], lambda h: seal(db, h),
                                   retain_blocks=False, witness_keys=keys)) as reader:
            points = [(anchor["height"], anchor["block_id"], anchor["state_root"])]
            if old:
                points.append((start, old["tip"], old["state"]))
            terminal = tip if target == height else ledger.block_id(seal(db, target)["native_block"]["body"])
            points.append((target, terminal, None))
            for n, block, state in sorted(points, key=lambda item: item[0]):
                reader.advance(n, block)
                require(state is None or state == reader.ledger.state_commitment(), "state root")
            report = dict(height=target, tip=terminal, state=reader.ledger.state_commitment())
            verified = wallet_sdk.certify(reader.blocks, receipt) if receipt else None
        authenticate(profile, head["checkpoint"], previous)
        check(peer, io.profile, io.lab)
        write(db, "head", report)
        write(db, "checkpoint", anchor)
        write(db, "bundle", head["checkpoint"])
    return dict(**report, receipt=verified, witnessed=anchor["height"],
                valid_until=head["checkpoint"]["statement"]["valid_until"])


async def poll(db, config, receipt=None, *, lab=False, budget=Budget()):
    io = Transport(config["pin"], budget, lab)
    peers, errors = await discover(io, config["seeds"], read(db, "routes", []))
    if peers:
        with db:
            retained = peers.copy()
            for row in read(db, "routes", []):
                if row not in retained and row["body"]["expires"] > time.time():
                    retained.append(row)
            write(db, "routes", retained[:budget.probes])
    result = None
    for row in peers:
        if row["body"]["role"] == "directory":
            continue
        try:
            candidate = await synchronize(db, config["profile"], io, row, receipt)
            result = candidate
        except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError,
                asyncio.IncompleteReadError, asyncio.LimitOverrunError) as exc:
            errors.append(type(exc).__name__)
    return dict(status="verified" if result and result["valid_until"] > time.time() else "hold",
                chain=config["profile"]["chain_id"], verified=result, signing=False,
                routes=peers, failures=errors, payload_reserved=io.used, requests=io.requests)


def publish(path, data):
    tmp = path.with_suffix(".tmp")
    with tmp.open("wb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp, path)


async def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("settings", type=Path)
    args.add_argument("pin")
    args.add_argument("home", type=Path)
    args.add_argument("--receipt")
    args.add_argument("--watch", action="store_true")
    args.add_argument("--page", type=int, default=64)
    args.add_argument("--mib", type=int, default=32)
    opt = args.parse_args()
    require(opt.page > 0 and opt.mib > 0, "positive budgets")
    os.umask(0o077)
    opt.home.mkdir(exist_ok=True)
    require(opt.home.is_dir() and not opt.home.is_symlink() and opt.home.stat().st_uid == os.getuid()
            and not opt.home.stat().st_mode & 0o077, "private home")
    config = loads(opt.settings.read_bytes())
    with private_lock(opt.home / "observer.lock"), closing(sqlite3.connect(opt.home / "observer.db")) as db:
        install(db, config, opt.pin)
        while True:
            report = await poll(db, config, opt.receipt, budget=Budget(page=opt.page, payload=opt.mib << 20))
            publish(opt.home / "health.json", canonical(report))
            publish(opt.home / "index.html", Path(__file__).with_name("panel.html").read_bytes().replace(
                b"REPORT_DATA", canonical(report).hex().encode()))
            print(json.dumps(report), flush=True)
            if not opt.watch:
                return int(report["status"] != "verified")
            await asyncio.sleep(30)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
