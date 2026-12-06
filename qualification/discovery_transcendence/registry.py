"""Signed application-engine journal with restart and pinned historical replay."""

from dataclasses import dataclass, replace
import os
from pathlib import Path
import sqlite3

from cryptogenesis.codec import MAX_BYTES, MAX_INT, canonical, digest, loads
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.research_storage import sha256
from sovereign_compute.runtime import ExecutionFailure

from . import contract as api


@dataclass(frozen=True)
class _Engine:
    descriptor: dict
    status: str = "registered"
    qualification: str | None = None
    vectors: tuple = ()


class Registry:
    """Derive lifecycle state from signed events rather than mutable projections."""

    def __init__(self, path, policy, *, trusted_head=None, at=None, readonly=False, crypto=None):
        if at is not None and (not readonly or trusted_head is not None):
            raise api.DiscoveryError("historical replay takes one exact checkpoint and is read-only")
        self.crypto = crypto if crypto is not None else OpenSSLCrypto()
        self._policy = loads(canonical(policy))
        self.policy = api.policy_pin(self._policy, self.crypto)
        self.head = digest("discovery-journal-origin-v1", self.policy)
        self.height = 0
        self._engines = {}
        self._versions = set()
        self._lineage = {}
        self._readers = {}
        self._readonly = readonly

        uri = Path(path).resolve().as_uri()
        self._db = sqlite3.connect(uri + ("?mode=ro" if readonly else "?mode=rwc"),
                                   uri=True, isolation_level=None, timeout=3)
        try:
            self._db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 2 * MAX_BYTES)
            self._db.execute("PRAGMA trusted_schema = OFF")
            if not readonly:
                self._db.execute("PRAGMA synchronous = FULL")
                self._db.executescript("""
                    CREATE TABLE IF NOT EXISTS events (
                        sequence INTEGER PRIMARY KEY, pin TEXT UNIQUE NOT NULL, envelope BLOB NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS modules (
                        pin TEXT PRIMARY KEY, code BLOB NOT NULL
                    ) WITHOUT ROWID;
                """)
            self._db.execute("BEGIN")
            if at is None or api.commitment(at) != self.head:
                rows = self._db.execute("SELECT sequence, pin, envelope FROM events ORDER BY sequence")
                for sequence, pin, raw in rows:
                    event = loads(raw)
                    actual, change = self._prepare(event)
                    if actual != pin or sequence != self.height + 1:
                        raise api.DiscoveryError("journal order or signed event pin changed")
                    self._apply(event["body"]["action"], actual, change)
                    if at == actual:
                        break
                rows.close()
            expected = at if at is not None else trusted_head
            if expected is not None and api.commitment(expected) != self.head:
                raise api.DiscoveryError("journal does not match the independently trusted checkpoint")
            if not readonly:
                self._db.commit()
        except BaseException:
            self._db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._db.close()

    def store(self, module):
        """Retain an inert module. Only a qualified and activated pin can run."""
        if self._readonly or type(module) is not bytes or not 1 <= len(module) <= api.MAX_MODULE:
            raise api.DiscoveryError("module store is read-only or the artifact exceeds its bounds")
        pin = sha256(module)
        self._db.execute("INSERT OR IGNORE INTO modules VALUES (?, ?)", (pin, module))
        if self._module(pin) != module:
            raise api.DiscoveryError("retained engine artifact differs")
        return pin

    def _module(self, pin):
        row = self._db.execute("SELECT code FROM modules WHERE pin = ?", (pin,)).fetchone()
        if row is None or type(row[0]) is not bytes or not 1 <= len(row[0]) <= api.MAX_MODULE or sha256(row[0]) != pin:
            raise api.DiscoveryError("missing or corrupted engine artifact")
        return row[0]

    def _engine(self, pin):
        entry = self._engines.get(api.commitment(pin))
        if entry is None:
            raise api.DiscoveryError("engine pin has not been registered")
        return entry

    def _ready(self, descriptor):
        if any(self._engine(pin).status != "active" for pin in descriptor["dependencies"]):
            raise api.DiscoveryError("exact engine dependencies must be active")

    def _register(self, detail):
        api.fields(detail, "descriptors", "registration")
        batch = detail["descriptors"]
        if type(batch) is not list or not 1 <= len(batch) <= api.MAX_BATCH:
            raise api.DiscoveryError("registration batch is outside its resource budget")
        releases, versions = {}, set()
        for descriptor in batch:
            pin = api.descriptor_pin(descriptor)
            name, version = descriptor["id"], descriptor["version"]
            if (name, version) in self._versions or (name, version) in versions:
                raise api.DiscoveryError("discovery version is already registered")
            versions.add((name, version))
            previous = descriptor["predecessor"]
            if previous is not None:
                ancestor = self._engine(previous).descriptor
                if ancestor["id"] != name or ancestor["version"] >= version:
                    raise api.DiscoveryError("predecessor must be an earlier version of the same engine")
            for dependency in descriptor["dependencies"]:
                self._engine(dependency)
            self._module(descriptor["module"])
            releases[pin] = _Engine(descriptor)
        return releases

    def _test(self, descriptor, vectors, inherited):
        if type(vectors) is not list or not 1 <= len(vectors) <= api.MAX_VECTORS:
            raise api.DiscoveryError("qualification needs a bounded exact-vector suite")
        module = self._module(descriptor["module"])
        seen = set()
        for vector in [*inherited, *vectors]:
            api.fields(vector, "words args expected", "qualification vector")
            api.number(vector["expected"], 0, MAX_INT, "expected result")
            key = canonical(vector)
            if key in seen:
                continue
            seen.add(key)
            try:
                observed, _ = api.query(descriptor, module, vector["words"], vector["args"])
            except ExecutionFailure as error:
                raise api.DiscoveryError("engine reverted during qualification") from error
            if observed != vector["expected"]:
                raise api.DiscoveryError("engine differs from a signed qualification vector")

    def _change(self, action, detail, qualified_pin):
        if action == "qualify":
            api.fields(detail, "engine vectors", "qualification")
        elif action == "admit":
            api.fields(detail, "engine qualification", "admission")
        else:
            api.fields(detail, "engine", "lifecycle operation")
        pin = detail["engine"]
        entry = self._engine(pin)
        descriptor = entry.descriptor
        status = entry.status
        if action == "qualify" and status == "registered":
            self._ready(descriptor)
            previous = descriptor["predecessor"]
            inherited = ()
            if previous is not None:
                prior = self._engine(previous)
                # Allow a different fuel budget across implementations of the same interface.
                interface = descriptor["interface"]
                if prior.qualification is None or any(
                    interface[key] != value for key, value in prior.descriptor["interface"].items() if key != "fuel"
                ):
                    raise api.DiscoveryError("successor cannot replace the qualified interface")
                if len(prior.descriptor["dependencies"]) != len(descriptor["dependencies"]):
                    raise api.DiscoveryError("successor changed the dependency argument layout")
                inherited = prior.vectors
            self._test(descriptor, detail["vectors"], inherited)
            return pin, replace(entry, status="qualified", qualification=qualified_pin, vectors=tuple(detail["vectors"]))
        if action == "admit" and status == "qualified":
            if detail["qualification"] != entry.qualification:
                raise api.DiscoveryError("admission requires the exact qualification event")
            self._ready(descriptor)
            return pin, replace(entry, status="admitted")
        if (action, status) in {("activate", "admitted"), ("resume", "suspended")}:
            self._ready(descriptor)
            if action == "activate" and self._lineage.get(descriptor["id"]) != descriptor["predecessor"]:
                raise api.DiscoveryError("activation requires the exact current lineage predecessor")
            return pin, replace(entry, status="active")
        if (action == "suspend" and status == "active") or (action == "retire" and status != "retired"):
            if any(self._engines[reader].status == "active" for reader in self._readers.get(pin, ())):
                raise api.DiscoveryError("an active engine depends on this exact version")
            return pin, replace(entry, status="suspended" if action == "suspend" else "retired")
        raise api.DiscoveryError("lifecycle action is unavailable in the current state")

    def _prepare(self, event):
        pin = api.event_pin(event, self.policy, self.head, self._policy, self.crypto)
        action, detail = event["body"]["action"], event["body"]["detail"]
        change = self._register(detail) if action == "register" else self._change(action, detail, pin)
        return pin, change

    def _apply(self, action, pin, change):
        if action == "register":
            self._engines.update(change)
            for key, entry in change.items():
                descriptor = entry.descriptor
                self._versions.add((descriptor["id"], descriptor["version"]))
                for dependency in descriptor["dependencies"]:
                    self._readers.setdefault(dependency, set()).add(key)
        else:
            key, entry = change
            self._engines[key] = entry
            if action == "activate":
                self._lineage[entry.descriptor["id"]] = key
        self.height += 1
        self.head = pin

    def append(self, event):
        if self._readonly:
            raise api.DiscoveryError("journal is read-only")
        raw = canonical(event)
        event = loads(raw)
        pin, change = self._prepare(event)
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            last = self._db.execute("SELECT sequence, pin FROM events ORDER BY sequence DESC LIMIT 1").fetchone()
            expected = (self.height, self.head) if self.height else None
            if last != expected:
                raise api.DiscoveryError("journal advanced concurrently; reload before signing a new event")
            self._db.execute("INSERT INTO events VALUES (?, ?, ?)", (self.height + 1, pin, raw))
        self._apply(event["body"]["action"], pin, change)
        return pin

    def describe(self, pin):
        entry = self._engine(pin)
        return {"descriptor": loads(canonical(entry.descriptor)), "status": entry.status,
                "qualification": entry.qualification}

    def events(self):
        rows = self._db.execute("SELECT pin, envelope FROM events WHERE sequence <= ? ORDER BY sequence", (self.height,))
        for pin, raw in rows:
            yield {"pin": pin, "event": loads(raw)}

    def execute(self, call):
        """Compose exact engine versions and bind their outputs to this journal checkpoint."""
        budget = [api.MAX_CALLS, api.MAX_QUERY_FUEL]
        return self._execute(call, budget, 1)

    def _execute(self, call, budget, depth):
        api.fields(call, "engine words args children", "engine call")
        if depth > api.MAX_DEPTH or budget[0] < 1:
            raise api.DiscoveryError("composition exceeds its call budget")
        budget[0] -= 1
        pin = call["engine"]
        entry = self._engine(pin)
        if entry.status != "active":
            raise api.DiscoveryError("query requires an active engine at this exact checkpoint")
        descriptor = entry.descriptor
        children, args = call["children"], call["args"]
        sources = descriptor["dependencies"]
        if (type(children) is not list or len(children) != len(sources) or type(args) is not list
                or len(args) + len(sources) != descriptor["interface"]["arguments"]):
            raise api.DiscoveryError("composition differs from the exact dependency and argument layout")
        inputs = []
        for child, source in zip(children, sources, strict=True):
            if type(child) is not dict or child.get("engine") != source:
                raise api.DiscoveryError("composition requested an unpinned dependency")
            inputs.append(self._execute(child, budget, depth + 1))
        if descriptor["interface"]["fuel"] > budget[1]:
            raise api.DiscoveryError("composition exceeds its aggregate fuel budget")
        try:
            result, fuel = api.query(descriptor, self._module(descriptor["module"]), call["words"],
                                     [child["result"] for child in inputs] + args)
        except ExecutionFailure as error:
            raise api.DiscoveryError("isolated engine query reverted") from error
        budget[1] -= fuel
        body = {"engine": pin, "qualification": entry.qualification, "checkpoint": self.head,
                "input": digest("discovery-query-v1", call), "dependencies": [child["pin"] for child in inputs],
                "result": result, "fuel": fuel, "authority": api.AUTHORITY}
        return {**body, "pin": digest("discovery-query-receipt-v1", body)}

    def backup(self, destination):
        """Write a separate SQLite snapshot without replacing an existing copy."""
        target = Path(destination)
        fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        copy = sqlite3.connect(target)
        try:
            self._db.backup(copy)
        finally:
            copy.close()
