"""No external requests. All signing identities here are ephemeral route identities."""
import asyncio
from contextlib import closing
import json
from pathlib import Path
import resource
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .routes import Budget, announce, check, discover, diverse, Transport
from .trial import Mirror


def contact(addr="127.0.0.1", age=0, port=443):
    return announce(Ed25519PrivateKey.generate(), "p", addr, port, b"leaf", "archive", int(time.time())-age)


class TestRoutes(unittest.TestCase):
    def test_binding(self):
        row = contact()
        check(row, "p", True)
        for k, v in dict(address="127.0.0.2", tls="1"*64, role="relay", version=2,
                         port=8123, profile="q", identity="2"*64).items():
            with self.subTest(k=k), self.assertRaises((InvalidSignature, ValueError)):
                check(dict(row, body=dict(row["body"], **{k: v})), "p", True)
        for age in [-100, 3600, 7200]:
            with self.assertRaises(ValueError):
                check(contact(age=age), "p", True)

    def test_public_scope(self):
        for addr in ("127.0.0.1", "169.254.169.254", "192.168.0.1", "100.64.0.1", "::1",
                     "ff02::1", "::ffff:7f00:1", "2002:7f00:1::", "fe80::1%eth0", "localhost"):
            with self.subTest(addr=addr), self.assertRaises(ValueError):
                check(contact(addr), "p")
        for addr in ("2606:4700:4700::1111", "1.1.1.1"):
            check(contact(addr), "p")
            with self.assertRaises(ValueError):
                check(contact(addr, port=8443), "p")

    def test_diversity(self):
        rows = [contact() for _ in range(20)] + [contact("::1")]
        order = list(diverse(rows))
        self.assertEqual(len({x["body"]["address"] for x in order[:2]}), 2)

    def test_socket(self):
        async def run(home):
            m = await Mirror().start(home, "p", "::1", "archive")
            try:
                m.index(m.contact)
                io = Transport("p", lab=True)
                self.assertEqual(await discover(io, [m.contact]*3, []), ([m.contact], []))
                self.assertEqual(io.requests, 1)
                wrong = contact("::1", port=m.contact["body"]["port"])
                with self.assertRaisesRegex(ValueError, "TLS pin"):
                    await io.get(wrong, "index")
                with self.assertRaisesRegex(ValueError, "payload"):
                    await Transport("p", Budget(payload=8), True).get(m.contact, "index")
                m.index(*([m.contact]*17))
                self.assertFalse((await discover(io, [m.contact], []))[0])
            finally:
                m.server.close()

        with TemporaryDirectory() as tmp:
            asyncio.run(run(Path(tmp)))

    def test_interrupted_sqlite(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"db"
            code = """import os, sqlite3, sys
db=sqlite3.connect(sys.argv[1])
db.execute('PRAGMA synchronous=FULL')
db.execute('CREATE TABLE seals (height INTEGER PRIMARY KEY, value BLOB NOT NULL)')
db.execute('INSERT INTO seals VALUES (1,?)',(b'original',))
db.commit()
db.execute('INSERT INTO seals VALUES (2,zeroblob(5000000))')
os._exit(31)"""
            self.assertEqual(subprocess.run([sys.executable, "-ISB", "-c", code, path]).returncode, 31)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
                self.assertEqual(db.execute("SELECT * FROM seals").fetchall(), [(1, b"original")])


def scale():
    for count in (64, 256, 1024, 4096):
        rows = [contact(f"127.0.{i//256}.{i%256}") for i in range(count)]
        start, cpu = time.monotonic(), time.process_time()
        for row in diverse(rows):
            check(row, "p", True)
        elapsed = time.monotonic() - start
        print(json.dumps(dict(records=count, seconds=round(elapsed, 4), cpu=round(time.process_time()-cpu, 4),
                              records_per_second=round(count/elapsed),
                              maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))


if __name__ == "__main__":
    scale()
