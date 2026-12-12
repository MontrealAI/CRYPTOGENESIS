"""Private kit adapters only. Never enter a campaign, sign a block or create a Job."""
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

sys.path[:0] = [str(Path(__file__).resolve().parent),str(Path(sys.argv.pop(1)).resolve())]
import admission_run as arm
import retain as r


class StopBeforeDuties(Exception):
    pass


class Retain(unittest.TestCase):
    def test_preflight(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError), r.private_arm(root,"a"*64):
                self.fail("volatile mount admitted")
            with self.assertRaises(ValueError), r.retain(arm,root,"a"*64,secrets.token_hex(32),lambda *_:False):
                self.fail("no external custody")
            with patch.object(r,"persistent"):
                link = root/"alias"
                link.symlink_to(root)
                with self.assertRaises(ValueError),r.private_arm(link,"a"*64):
                    self.fail("symlink accepted")
                with self.assertRaises(ValueError),r.private_arm(root,"../escape"):
                    self.fail("bad name")
                with r.private_arm(root,"a"*64):
                    with self.assertRaises(BlockingIOError),r.private_arm(root,"b"*64):
                        self.fail("concurrent owner")
                with self.assertRaises(FileExistsError),r.private_arm(root,"a"*64):
                    self.fail("unsafe restart")

    def test_interrupted_directory(self):
        with TemporaryDirectory() as tmp,patch.object(r,"persistent"):
            root = Path(tmp)
            pid = os.fork()
            if not pid:
                with r.private_arm(root,"c"*64) as work:
                    r.wallet.write_json(work/"genesis-bound.json",{"fixture":True})
                    r.before_vote(work,dict(chain_id="fixture",height=42,transactions=[]))
                    with sqlite3.connect(work/"fixture.sqlite3") as db:
                        db.execute("PRAGMA synchronous=FULL")
                        db.execute("CREATE TABLE fixture(h INTEGER)")
                        db.execute("INSERT INTO fixture VALUES(42)")
                    os._exit(22)
            self.assertEqual(os.waitpid(pid,0)[1],22<<8)
            work = root/("c"*64)
            self.assertFalse((work/"returned.json").exists())
            with sqlite3.connect("file:"+str(work/"fixture.sqlite3")+"?mode=ro",uri=True) as db:
                self.assertEqual(db.execute("SELECT h FROM fixture").fetchone(),(42,))
            r.before_vote(work,dict(chain_id="fixture",height=42,transactions=[]))
            with self.assertRaises(ValueError):
                r.before_vote(work,dict(chain_id="fixture",height=42,transactions=["conflict"]))
            with self.assertRaises(FileExistsError),r.private_arm(root,"c"*64):
                self.fail("partial directory re-used")

    def test_pinned_kit_before_any_duty(self):
        with TemporaryDirectory() as tmp,patch.object(r,"persistent"), \
                patch.object(arm.busy,"prepare",side_effect=StopBeforeDuties):
            root = Path(tmp)
            phrase = secrets.token_hex(32)
            pin = "d"*64
            with self.assertRaises(StopBeforeDuties),r.retain(arm,root,pin,phrase,lambda *_:True):
                with arm.TemporaryDirectory() as path:
                    arm.base.open_pools(Path(path),Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]))
            work = root/pin
            info = r.wallet.read_json(work/"genesis-bound.json")
            self.assertFalse((work/"returned.json").exists())
            self.assertFalse(info["resume"])
            for slot in (0,1):
                vault = work/f"private-{slot}"/"retained"
                manifest = vault/"inventory.json"
                self.assertEqual(info["slots"][slot],r.digest(manifest))
                rows = json.loads(manifest.read_bytes())["held"]
                print("slot",slot,"reloaded TEST backups",len(rows),flush=True)
                self.assertTrue(set(arm.base.SHAPE.roles(slot))<={row["name"] for row in rows})
                for row in rows:
                    data = vault/row["file"]
                    self.assertEqual(r.digest(data),row["encrypted_sha256"])
                    self.assertNotIn(b"private_pem",data.read_bytes())
                with self.assertRaises(r.wallet.WalletError):
                    r.backup._open(r.wallet.read_json(data),secrets.token_hex(32))


if __name__ == "__main__":
    os.umask(0o077)
    unittest.main()
