"""Linux integration with the original desktop writer and a local TEST sink."""
from contextlib import contextmanager
from multiprocessing import get_context
import os
from pathlib import Path
from stat import S_IMODE
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_app import WalletApplication, desktop_instance
from test_guard import application, crash, network, request, signed, Sink


@contextmanager
def mask(value):
    old = os.umask(value)
    try:
        yield
    finally:
        os.umask(old)


def mode(path):
    return S_IMODE(path.lstat().st_mode)


def retained(path):
    info = path.lstat()
    return (info.st_ino, info.st_mode, info.st_nlink, info.st_ctime_ns, path.read_bytes())


@unittest.skipUnless(os.name == "posix", "POSIX private outbox")
class DesktopPermissions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.net = network(4)
        cls.chain = cls.net.ledger.chain_id
        cls.item = signed(cls.net, "actor-0")
        cls.identity = transaction_id(cls.item)
        cls.rival = request(signed(cls.net, "actor-0", 8))
        cls.other = signed(cls.net, "actor-1", 5)

    def test_untracked_wallet(self):
        for setting, expected in ((0o022, 0o755), (0o027, 0o750), (0o077, 0o700)):
            for layout in ("staged", "linked", "pending"):
                with self.subTest(mask=oct(setting), layout=layout), mask(setting), TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    if layout == "pending":
                        baseline = application(root, self.net, Sink(), WalletApplication)
                        with desktop_instance(root):
                            baseline.submit(request(self.item))
                    else:
                        worker = get_context("spawn").Process(
                            target=crash, args=(root, self.chain, self.item, layout == "linked"))
                        worker.start()
                        worker.join(30)
                        if worker.is_alive():
                            worker.kill()
                            worker.join()
                        self.assertEqual(worker.exitcode, 73)
                    sink = Sink()
                    with desktop_instance(root):
                        app = application(root, self.net, sink)
                        network_dir = app.local._network(self.chain)
                        pending = network_dir / "pending"
                        self.assertEqual(mode(network_dir), expected)
                        self.assertEqual(mode(app.local.root), 0o700)
                        self.assertEqual(mode(pending), 0o700)
                        before = {path: retained(path) for path in pending.iterdir()}
                        self.assertEqual(app.inspect_original(self.identity).location, layout)
                        with self.assertRaises(ValueError):
                            app.submit(self.rival)
                        with self.assertRaises(ValueError):
                            app.submit(request(self.item))
                        self.assertEqual(sink.calls, [])
                        self.assertEqual(app.submit(request(self.other))["delivery"], "unknown")
                        self.assertEqual(sink.calls, [transaction_id(self.other)])
                        self.assertEqual(mode(network_dir), expected)
                        self.assertEqual({path: retained(path) for path in before}, before)

    def test_clean_creation(self):
        with mask(0o022), TemporaryDirectory() as tmp:
            root = Path(tmp)
            with desktop_instance(root):
                app = application(root, self.net, Sink())
                app.submit(request(self.item))
                network_dir = app.local._network(self.chain)
                self.assertEqual(mode(network_dir), 0o700)
                self.assertEqual(mode(network_dir / "pending"), 0o700)
                self.assertEqual(mode(network_dir / "pending" / (self.identity + ".json")), 0o600)

    def test_unsafe_layouts(self):
        for case in ("root", "pending", "writable", "world", "network-link", "pending-link",
                     "file", "different-owner"):
            with self.subTest(case=case), mask(0o022), TemporaryDirectory() as tmp:
                root, sink = Path(tmp), Sink()
                with desktop_instance(root):
                    app = application(root, self.net, sink)
                    app.local.stage(self.chain, self.item)
                    parent = app.local._network(self.chain)
                    pending = parent / "pending"
                    if case == "root":
                        app.local.root.chmod(0o755)
                    elif case == "pending":
                        pending.chmod(0o750)
                    elif case == "writable":
                        parent.chmod(0o775)
                    elif case == "world":
                        parent.chmod(0o777)
                    elif case == "file":
                        (pending / (self.identity + ".json")).chmod(0o644)
                    elif case.endswith("-link"):
                        target = parent if case == "network-link" else pending
                        moved = target.with_name("held")
                        target.rename(moved)
                        target.symlink_to(moved, target_is_directory=True)

                    original = Path.lstat

                    def observed(path):
                        info = original(path)
                        if case == "different-owner" and path == parent:
                            values = list(info)
                            values[4] = os.geteuid() + 1
                            return os.stat_result(values)
                        return info

                    with patch.object(Path, "lstat", observed):
                        with self.assertRaises(ValueError):
                            app.inspect_original(self.identity)
                        with self.assertRaises(ValueError):
                            app.submit(request(self.other))
                    self.assertEqual(sink.calls, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
