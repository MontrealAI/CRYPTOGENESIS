"""Local disposable restart tests. All directories belong to this test."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

if __package__:
    from . import cold_restart as lab
else:
    import cold_restart as lab

c = lab.c


def _old_worker(root, store, ready, resume):
    key = lab._open_store(root, store)
    c.require(c.observe(root, key, "source")["generation"] == 2)
    ready.set()
    c.require(resume.wait(45))
    try:
        c.tick(root, key, "source")
    except ValueError:
        raise SystemExit(27)
    raise AssertionError("superseded worker was not fenced")


class ColdTests(unittest.TestCase):
    def fixture(self):
        temp = TemporaryDirectory(prefix="test-cold-")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        root, store = base / "work", base / "private-store"
        self.assertEqual(lab._run(lab._bootstrap, root, store), 0)
        return root, store

    def test_no_parent_key_and_stop(self):
        result = lab.drill()
        self.assertEqual(result["generation"], 3)
        self.assertEqual(result["approvals"], [2, 2])
        self.assertEqual(result["journal"], {"2": c.REQUEST})
        self.assertTrue(result["stop_restart_refused"])
        self.assertFalse(result["live"])

    def test_restore_refusals(self):
        root, store = self.fixture()
        self.assertEqual(lab._run(lab._restore, root, store), 78)  # Source still present.
        shutil.rmtree(root / "source")
        anchor = root / "guard" / "anchor.json"
        prior = anchor.read_bytes()
        def refused():
            self.assertEqual(lab._run(lab._restore, root, store), 78)
            self.assertEqual(anchor.read_bytes(), prior)
            self.assertFalse((root / lab.REPLACEMENT).exists())
        keyfile = store / "disposable.json"
        missing = store / "offline"
        keyfile.rename(missing)
        refused()
        keyfile.symlink_to(missing)
        refused()
        keyfile.unlink()
        missing.rename(keyfile)
        store.chmod(0o755)
        refused()
        store.chmod(0o700)
        with c.fence(root / "guard"):
            refused()
        (root / "guard" / "STOP").touch(mode=0o600)
        refused()
        refused()

    def test_wrong_store_and_forged_anchor(self):
        root, store = self.fixture()
        shutil.rmtree(root / "source")
        path = root / "guard" / "anchor.json"
        doc = c.read(path)
        doc["anchor"]["scope"]["stop"] += 1
        c.wallet.write_json(path, doc, replace=True)
        self.assertEqual(lab._run(lab._restore, root, store), 78)
        doc["anchor"]["scope"]["stop"] -= 1
        c.wallet.write_json(path, doc, replace=True)
        c.wallet.write_json(store / "disposable.json",
                            dict(domain=c.DOMAIN, key="11"*32), replace=True)
        self.assertEqual(lab._run(lab._restore, root, store), 78)
        self.assertFalse((root / lab.REPLACEMENT).exists())

    def test_superseded_worker_with_original_state_and_key(self):
        root, store = self.fixture()
        ready, resume = lab.CTX.Event(), lab.CTX.Event()
        old = lab.CTX.Process(target=_old_worker, args=(root, store, ready, resume))
        old.start()
        try:
            self.assertTrue(ready.wait(30))
            (root / "source").rename(root / "stale")
            self.assertEqual(lab._run(lab._restore, root, store), 0)
            (root / "stale").rename(root / "source")
            anchor = root / "guard" / "anchor.json"
            prior = anchor.read_bytes()
            resume.set()
            old.join(30)
            self.assertEqual(old.exitcode, 27)
            self.assertEqual(prior, anchor.read_bytes())
        finally:
            if old.is_alive():
                old.kill()
            old.join()


if __name__ == "__main__":
    unittest.main()
