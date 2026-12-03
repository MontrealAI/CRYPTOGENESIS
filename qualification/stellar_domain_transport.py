"""Durable, capacity-bounded store-and-forward emulator for canonical public packets."""

from hashlib import sha256
from sqlite3 import connect
from time import perf_counter_ns

from cryptogenesis.codec import MAX_BYTES, loads
from qualification.stellar_domain_escrow import C, QUEUE_LIMIT, check, pin


class Wire:
    def __init__(self, path, emit):
        self.path, self.emit = path, emit
        self.db = self.open()
        with self.db:
            self.db.execute("CREATE TABLE status(tick INTEGER, blocked INTEGER, seq INTEGER, peak INTEGER)")
            self.db.execute("INSERT INTO status VALUES(0,0,0,0)")
            self.db.execute("CREATE TABLE object(digest TEXT PRIMARY KEY, payload BLOB NOT NULL)")
            self.db.execute("""CREATE TABLE queue(number INTEGER PRIMARY KEY, packet TEXT, bytes INTEGER,
                               sent INTEGER, due INTEGER, distance_m INTEGER, jitter_s INTEGER, sha256 TEXT)""")

    def open(self):
        db = connect(self.path)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def close(self):
        self.db.close()

    def status(self):
        return self.db.execute("SELECT tick,blocked,seq,peak FROM status").fetchone()

    def send(self, name, raw, *, distance, jitter=0, loss=False):
        check(isinstance(raw, bytes) and 0 < len(raw) <= MAX_BYTES, "packet exceeds bounded wire encoding")
        check(
            type(distance) is int and distance >= 0 and type(jitter) is int and jitter >= 0,
            "invalid modeled path",
        )
        with self.db:
            tick, _, number, peak = self.status()
            number += 1
            count = self.db.execute("SELECT COUNT(*) FROM queue").fetchone()[0]
            check(loss or count < QUEUE_LIMIT, "bounded transport queue is full")
            fields = {
                "number": number,
                "packet": name,
                "bytes": len(raw),
                "sent": tick,
                "due": tick + (distance + C - 1) // C + jitter,
                "distance_m": distance,
                "jitter_s": jitter,
                "sha256": sha256(raw).hexdigest(),
            }
            if not loss:
                self.db.execute("INSERT OR IGNORE INTO object VALUES(?,?)", (fields["sha256"], raw))
                self.db.execute("INSERT INTO queue VALUES(?,?,?,?,?,?,?,?)", tuple(fields.values()))
            self.db.execute("UPDATE status SET seq=?,peak=?", (number, max(peak, count + int(not loss))))
        self.emit("drop" if loss else "send", **fields)

    def advance(self, tick, *, isolated=False):
        check(type(tick) is int and tick >= self.status()[0], "modeled transport time reversed")
        with self.db:
            self.db.execute("UPDATE status SET tick=?,blocked=?", (tick, int(isolated)))
        self.emit(
            "clock",
            transport_s=tick,
            isolated=isolated,
            earth_clock_s=tick + 86400,
            relay_clock_s=tick - 43200,
        )

    def deliveries(self):
        tick, blocked, _, _ = self.status()
        if blocked:
            return []
        output = []
        names = ("number", "packet", "bytes", "sent", "due", "distance_m", "jitter_s", "sha256")
        rows = self.db.execute(
            """SELECT q.number,q.packet,q.bytes,q.sent,q.due,q.distance_m,q.jitter_s,q.sha256,o.payload
                                  FROM queue q JOIN object o ON q.sha256=o.digest WHERE q.due<=?
                                  ORDER BY q.due,q.number""",
            (tick,),
        ).fetchall()
        for *record, raw in rows:
            fields = dict(zip(names, record, strict=True))
            check(
                len(raw) == fields["bytes"] and sha256(raw).hexdigest() == fields["sha256"],
                "stored packet is incomplete",
            )
            payload = loads(raw)
            with self.db:
                self.db.execute("DELETE FROM queue WHERE number=?", (fields["number"],))
                self.db.execute(
                    "DELETE FROM object WHERE digest=? AND digest NOT IN (SELECT sha256 FROM queue)",
                    (fields["sha256"],),
                )
            self.emit("delivery", **fields, received=tick)
            output.append((fields["packet"], payload))
        return output

    def snapshot(self):
        records = [list(row) for row in self.db.execute("SELECT * FROM queue ORDER BY number")]
        objects = {}
        for digest, raw in self.db.execute("SELECT digest,payload FROM object"):
            check(digest == sha256(raw).hexdigest(), "transport object commitment differs")
            objects[digest] = len(raw)
        state = {"status": list(self.status()), "queued": records, "objects": objects}
        return {"count": len(records), "bytes": sum(r[2] for r in records), "pin": pin("queue", state)}

    def reopen(self):
        before = self.snapshot()
        started = perf_counter_ns()
        self.close()
        self.db = self.open()
        after = self.snapshot()
        check(before == after, "persistent spool changed across transport restart")
        return {"before": before, "reopened": after, "reopen_ns": perf_counter_ns() - started}
