import tempfile, unittest, sqlite3
from pathlib import Path
from reboot_guard import snapshot, empty_grant_state

class GuardTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/"journal"
        self.root.mkdir(mode=0o700)
        for n in range(41):
            (self.root/str(n)).touch()
        for n,tables in (("public.sqlite",("grant_nonce","journal")),("public-00001.sqlite",("reservations",))):
            db=sqlite3.connect(self.root/n)
            for t in tables:
                db.execute("CREATE TABLE "+t+" (x INTEGER)")
            db.close()

    def test_clean(self):
        before=snapshot(self.root)
        empty_grant_state(self.root)
        self.assertEqual(snapshot(self.root),before)

    def test_stop(self):
        (self.root.parent/"STOP").symlink_to("missing")
        self.assertRaises(ValueError,snapshot,self.root)

    def test_extra_claim(self):
        (self.root/"sponsor-2.claim").touch()
        self.assertRaises(ValueError,snapshot,self.root)

    def test_reservation(self):
        db=sqlite3.connect(self.root/"public-00001.sqlite")
        db.execute("INSERT INTO reservations VALUES (2)")
        db.commit()
        db.close()
        self.assertRaises(ValueError,empty_grant_state,self.root)

if __name__=="__main__":
    unittest.main()
