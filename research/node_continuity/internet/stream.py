"""Resumable, keyless TEST follower for the authenticated /omega/ archive format."""
import argparse
import asyncio
from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3
import time

from cryptography.exceptions import InvalidSignature

from cryptogenesis import history, ledger, wallet, wallet_sdk
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_storage import private_directory, private_lock
from qualification.native_history import NativeHistory
from qualification.unified_network import StandardCrypto
from .observer import authenticate, install, publish, read, seal, write
from .routebook import Routebook
from .routes import Budget, Transport, check, discover, require


class Stream:
    """One writer. Replay from Genesis on open. Never deserialize a trusted state."""

    def __init__(self, db, config, pin):
        install(db, config, pin)
        self.db = db
        self.config = loads(canonical(config))
        self.profile = self.config["profile"]
        self.reader = None
        self.replayed = 0
        self.backend = StandardCrypto()
        db.executescript("""
            CREATE TABLE IF NOT EXISTS barriers (height INTEGER PRIMARY KEY, bundle BLOB NOT NULL);
            CREATE TEMP TABLE IF NOT EXISTS roots (height INTEGER PRIMARY KEY, root TEXT NOT NULL);
            CREATE TEMP TABLE IF NOT EXISTS receipts (id TEXT PRIMARY KEY, height INTEGER NOT NULL);
        """)
        self.book = Routebook(self.config, self.backend) if "route_policy" in self.config else None
        self.selected = None
        if read(db, "route_pin") is not None:
            require(self.book and self.book.pin == read(db, "route_pin"), "discovery policy downgrade or change")
        self.version = self._version()
        self._resume()
        if self.book and read(db, "route_pin") is None:
            with self._write():
                write(db, "route_pin", self.book.pin)

    def close(self):
        if self.reader is not None:
            self.reader.close()
            self.reader = None

    def _version(self):
        return self.db.total_changes, self.db.execute("PRAGMA data_version").fetchone()[0]

    @contextmanager
    def _write(self):
        """Invalidate volatile verification on any unaccounted database change."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.version != self._version():
                raise sqlite3.DatabaseError("observer changed, reopen for full replay")
            try:
                yield
            except BaseException:
                # SQLite total_changes includes our aborted writes. No other writer
                # can advance the data version inside this immediate transaction.
                self.version = self._version()
                raise
            version = self._version()
        self.version = version

    def _historical(self, bundle, previous):
        p = self.profile
        # This proves a past commitment only. A poll must still obtain a current bundle.
        return history.authenticate(p["witness_policy"], p["witness_pin"], bundle,
                                    at_unix=bundle["statement"]["issued_at"],
                                    minimum_height=p["minimum_height"], previous=previous,
                                    backend=self.backend)[0]

    def _match(self, height, tip, root):
        saved = self.db.execute("SELECT root FROM roots WHERE height=?", (height,)).fetchone()
        require(saved == (root,) and self.reader.tip_at(height) == tip, "commitment mismatch")

    def _match_anchor(self, anchor):
        self._match(anchor["height"], anchor["block_id"], anchor["state_root"])

    def _advance(self, h, data):
        body = data["native_block"]["body"]
        self.reader.advance(h, ledger.block_id(body))
        root = self.reader.ledger.state_commitment()
        self.db.execute("INSERT INTO roots VALUES (?,?)", (h, root))
        self.db.executemany("INSERT OR IGNORE INTO receipts VALUES (?,?)",
                            ((transaction_id(tx), h) for tx in body["transactions"]))
        self.replayed += 1

    def _resume(self):
        self.close()
        db, p = self.db, self.profile
        try:
            with self._write():
                db.execute("DELETE FROM roots")
                db.execute("DELETE FROM receipts")
                keys = history.validate_policy(p["witness_policy"], p["witness_pin"], self.backend)
                if self.book:
                    keys.update(self.book.keys)
                self.reader = NativeHistory(p["genesis"], p["chain_id"], lambda h: seal(db, h),
                                            retain_blocks=False, witness_keys=keys, backend=self.backend)
                head, bundle, previous = read(db, "head"), read(db, "bundle"), read(db, "checkpoint")
                require((head is None) == (bundle is None) == (previous is None), "missing anchor")
                if head is not None:
                    require(self._historical(bundle, None) == previous and
                            head["height"] >= previous["height"], "anchor mismatch")
                for h, raw in db.execute("SELECT height,value FROM seals ORDER BY height"):
                    require(h == self.reader.ledger.height + 1, "gap in archive")
                    self._advance(h, loads(raw))
                if head is not None:
                    self._match(head["height"], head["tip"], head["state"])
                    self._match_anchor(previous)
                pending = False
                for h, raw in db.execute("SELECT height,bundle FROM barriers ORDER BY height"):
                    previous = self._historical(loads(raw), previous)
                    require(h == previous["height"], "wrong barrier")
                    if h <= self.reader.ledger.height:
                        self._match_anchor(previous)
                    else:
                        pending = True
                published = head["height"] if head else 0
                require(pending == (self.reader.ledger.height > published), "missing witness barrier")
                self.floor = previous
        except BaseException:
            self.close()
            raise

    def _receipt(self, identity):
        if identity is None:
            return None
        wallet_sdk.certify((), identity)  # Validate the exact ID even when it is absent.
        row = self.db.execute("SELECT height FROM receipts WHERE id=?", (identity,)).fetchone()
        if row is None:
            return None
        result = wallet_sdk.certify((self.reader.blocks[row[0] - 1],), identity)
        require(result is not None, "receipt index mismatch")
        return result

    def _commit(self, peer, io, head, anchor, data):
        """Commit one seal. Earlier seals survive a timeout, refusal or abrupt exit."""
        db, p = self.db, self.profile
        start = self.reader.ledger.height
        try:
            with self._write():
                if data is not None:
                    h = self.reader.ledger.height + 1
                    db.execute("INSERT INTO seals VALUES (?,?)", (h, canonical(data)))
                    self._advance(h, data)
                    barrier = db.execute("SELECT bundle FROM barriers WHERE height=?", (h,)).fetchone()
                    if barrier:
                        self._match_anchor(loads(barrier[0])["statement"])
                current = self.reader.ledger
                if current.height == head["height"]:
                    require(current.tip == head["tip"], "terminal tip")
                bundle = head["checkpoint"]
                ready = current.height >= anchor["height"]
                if ready:
                    self._match_anchor(anchor)
                    write(db, "head", dict(height=current.height, tip=current.tip,
                                           state=current.state_commitment()))
                    write(db, "bundle", bundle)
                    write(db, "checkpoint", anchor)
                    db.execute("DELETE FROM barriers")
                else:
                    require(current.height > start, "still below witness")
                    db.execute("INSERT OR REPLACE INTO barriers VALUES (?,?)",
                               (anchor["height"], canonical(bundle)))
                # Same bytes authenticated before the download. Enforce expiry again at commit.
                history.validate_statement(bundle["statement"], p["witness_policy"], p["witness_pin"],
                                           at_unix=int(time.time()), minimum_height=p["minimum_height"])
                check(peer, io.profile, io.lab)
                if self.book:
                    self.book.current(self.selected, peer)
            self.floor = anchor
            return ready
        except BaseException:
            if self.reader.ledger.height > start:
                # SQLite rolled back but the in-memory ledger moved. Rebuild before reuse.
                self.close()
            raise

    async def _peer(self, peer, io, receipt, remaining):
        if self.book:
            self.book.current(self.selected, peer)
        head = await io.get(peer, "head")
        height = head["height"]
        anchor, _ = authenticate(self.profile, head["checkpoint"], self.floor)
        start = self.reader.ledger.height
        require(type(height) is int and height >= max(start, anchor["height"]), "rollback")
        target = min(height, start + remaining)
        if target == start:
            ready = self._commit(peer, io, head, anchor, None)
        for h in range(start + 1, target + 1):
            if self.book:
                self.book.current(self.selected, peer)
            data = await io.get(peer, f"seals/{h:08d}")
            ready = self._commit(peer, io, head, anchor, data)
        if ready:
            with self._write():
                return dict(**read(self.db, "head"), receipt=self._receipt(receipt),
                            witnessed=anchor["height"], valid_until=head["checkpoint"]["statement"]["valid_until"])

    def audit(self, receipt=None):
        """Local replay. Disclose receipts only through the last published head."""
        if self.reader is None:
            self._resume()
        with self._write():
            head = read(self.db, "head")
            historical = None
            found = self._receipt(receipt)
            if head:
                anchor = read(self.db, "checkpoint")
                historical = dict(**head, witnessed=anchor["height"],
                                  receipt=found if found and found["height"] <= head["height"] else None)
            return dict(status="historical" if head else "hold", chain=self.profile["chain_id"],
                        historical=historical, verified=None, signing=False, routes=[], failures=[],
                        requests=0, payload_reserved=0, published=head["height"] if head else 0,
                        staged=self.reader.ledger.height - (head["height"] if head else 0),
                        replayed_in_session=self.replayed)

    async def poll(self, receipt=None, *, lab=False, budget=Budget()):
        """One bounded pass. Watch mode reuses only this process's verified prefix."""
        require(min(budget.page, budget.payload, budget.probes, budget.fanout, budget.timeout) > 0,
                "positive budgets")
        if receipt is not None:
            wallet_sdk.certify((), receipt)
        if self.reader is None:
            self._resume()
        started = self.reader.ledger.height
        io = Transport(self.config["pin"], budget, lab)
        if self.book:
            self.selected, conflict, peers, errors = await self.book.refresh(
                io, self.config["seeds"], read(self.db, "catalog"), read(self.db, "route_conflict", 0))
            with self._write():
                write(self.db, "catalog", self.selected)
                write(self.db, "route_conflict", conflict)
        else:
            cached = read(self.db, "routes", [])
            peers, errors = await discover(io, self.config["seeds"], cached)
            with self._write():
                retained = list(peers)
                for row in cached:
                    if row not in retained and row["body"]["expires"] > time.time():
                        retained.append(row)
                write(self.db, "routes", retained[:budget.probes])
        result = None
        for row in peers:
            if row["body"]["role"] == "directory":
                continue
            remaining = budget.page - (self.reader.ledger.height - started)
            if remaining <= 0:
                break
            try:
                candidate = await self._peer(row, io, receipt, remaining)
                if candidate is not None:
                    result = candidate
            except (ValueError, KeyError, TypeError, IndexError, AttributeError, InvalidSignature,
                    OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError) as exc:
                errors.append(type(exc).__name__)
                if self.reader is None:
                    self._resume()
        with self._write():
            height = self.reader.ledger.height
            published = read(self.db, "head", {}).get("height", 0)
            if not result or result["height"] != height or time.time() >= result["valid_until"]:
                result = None
            return dict(status="verified" if result else "hold", chain=self.profile["chain_id"],
                        verified=result, signing=False, routes=peers, failures=errors,
                        discovery="dual-pq-catalog" if self.book else "ed25519",
                        catalog_generation=self.selected["body"]["generation"] if self.selected else None,
                        payload_reserved=io.used, requests=io.requests, published=published,
                        staged=height - published, advanced=height - started,
                        witness_target=self.floor["height"] if self.floor else None,
                        replayed_in_session=self.replayed)


async def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("settings", type=Path)
    p.add_argument("pin")
    p.add_argument("home", type=Path)
    p.add_argument("--receipt")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--watch", action="store_true")
    mode.add_argument("--audit", action="store_true", help="replay the local archive without network access")
    p.add_argument("--page", type=int, default=64)
    p.add_argument("--mib", type=int, default=32)
    opt = p.parse_args()
    os.umask(0o077)
    home = private_directory(opt.home, "private observer directory required")
    path = home / "observer.db"
    require(not path.is_symlink(), "private observer database required")
    config = wallet.read_json(opt.settings)
    budget = Budget(page=opt.page, payload=opt.mib << 20)
    panel = Path(__file__).with_name("panel.html").read_bytes()
    panel = panel.replace(b"</script>", """
line('Published / Publié',report.published)
line('Awaiting witness / En attente d’attestation',report.staged)
line('Target / Cible',report.witness_target)
line('Discovery / Découverte',report.discovery)
line('Requests / Requêtes',report.requests)
line('Reserved bytes / Octets réservés',report.payload_reserved)
line('Verified seals in this session / Sceaux vérifiés durant la session',report.replayed_in_session)
</script>""".encode())
    with private_lock(home / "observer.lock"), closing(sqlite3.connect(path)) as db:
        with closing(Stream(db, config, opt.pin)) as stream:
            if opt.audit:
                historical = stream.audit(opt.receipt)
                print(canonical(historical).decode(), flush=True)
                return int(historical["status"] != "historical")
            while True:
                report = await stream.poll(opt.receipt, budget=budget)
                raw = canonical(report)
                publish(home / "health.json", raw)
                publish(home / "index.html", panel.replace(b"REPORT_DATA", raw.hex().encode()))
                print(raw.decode(), flush=True)
                if not opt.watch:
                    return int(report["status"] != "verified")
                await asyncio.sleep(30)


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, OSError, sqlite3.Error) as exc:
        print(canonical(dict(status="hold", signing=False, error=type(exc).__name__)).decode())
        raise SystemExit(2)
