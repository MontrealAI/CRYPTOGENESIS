"""All transport tests are local and use generated TEST credentials."""
from ipaddress import IPv4Address
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptography import x509
from cryptography.x509.oid import ExtendedKeyUsageOID as Usage

if __package__:
    from . import transport as t
else:
    import transport as t


def dispatch(name, body):
    if body != {"action": "status"}:
        raise ValueError("REJECT")
    return {"name": name, "ok": True}


class MutualTLS(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.pins = t.issue(self.base, ["s1", "s2"], ["c1", "c2", "other"])
        ctx = get_context("spawn")
        read, write = ctx.Pipe(duplex=False)
        permitted = {name: self.pins[name] for name in ("c1", "c2")}
        self.server = ctx.Process(target=t.serve, args=(self.base / "s1", permitted, dispatch, write))
        self.server.start()
        self.addCleanup(self.stop)
        write.close()
        with read:
            self.assertTrue(read.poll(15))
            self.port = read.recv()

    def stop(self):
        self.server.terminate()
        self.server.join(10)
        if self.server.is_alive():
            self.server.kill()
            self.server.join()
            self.fail("server stop timed out")
        self.assertEqual(self.server.exitcode, 0)
        self.server.close()

    def ask(self, client="c1", server="s1", action="status"):
        return t.request(self.base / client, self.pins[server], self.port, {"action": action})

    def test_pinned_roles_and_identity(self):
        for name in ("c1", "c2"):
            self.assertEqual(self.ask(name), {"ok": True, "name": name})
        for name in self.pins:
            directory = self.base / name
            self.assertEqual({p.name for p in directory.iterdir()}, {"ca.pem", "key.pem", "cert.pem"})
            cert = x509.load_pem_x509_certificate((directory / "cert.pem").read_bytes())
            role = Usage.SERVER_AUTH if name.startswith("s") else Usage.CLIENT_AUTH
            self.assertEqual(list(cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value), [role])
            san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
            self.assertEqual(list(san), [x509.IPAddress(IPv4Address("127.0.0.1"))])

    def test_authentication(self):
        denied = {"error": "HOLD"}
        self.assertEqual(self.ask("other"), denied)
        self.assertEqual(self.ask("s2"), denied)
        self.assertEqual(self.ask("c1", "s2"), denied)
        t.issue(self.base / "unrelated", ["s1"], ["c1"])
        self.assertEqual(self.ask("unrelated/c1"), denied)
        self.assertEqual(self.ask(), {"ok": True, "name": "c1"})

    def test_hold_and_resume(self):
        self.assertEqual(self.ask(action="unknown"), {"error": "HOLD"})
        self.assertEqual(self.ask(action="x" * t.LIMIT), {"error": "HOLD"})
        self.assertEqual(self.ask(), {"ok": True, "name": "c1"})

    def test_local_files(self):
        with self.assertRaises(FileExistsError):
            t.issue(self.base, ["s1"], ["c1"])
        with self.assertRaises(ValueError):
            t.issue(self.base, ["s3"], ["s3"])
        with self.assertRaises(ValueError):
            t.issue(self.base, ["../../not-a-name"], ["c1"])
        (self.base / "c1" / "key.pem").chmod(0o644)
        self.assertEqual(self.ask(), {"error": "HOLD"})

    def test_bad_frame(self):
        class Fixture:
            def __init__(self, data):
                self.data = data

            def settimeout(self, _):
                pass

            def recv(self, n):
                part, self.data = self.data[:n], self.data[n:]
                return part

        for raw in (b'{"a": 1, "a": 2}', b'[]', b'{"q":NaN}', b''):
            with self.assertRaises(ValueError):
                t._receive(Fixture(len(raw).to_bytes(4, "big") + raw), t.time.monotonic() + 2)
        for frame in ((t.LIMIT + 1).to_bytes(4, "big"), b"\0\0\0\x04{}"):
            with self.assertRaises(ValueError):
                t._receive(Fixture(frame), t.time.monotonic() + 2)
        with self.assertRaises(ValueError):
            t._receive(Fixture(b"\0\0\0\x02{}"), t.time.monotonic() - 1)


if __name__ == "__main__":
    unittest.main()
