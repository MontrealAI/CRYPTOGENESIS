"""The wake slot only schedules an ordinary discovery. No certificate is inferred."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import TestCase

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
from follower_wake import Wake, candidate


class Underlying:
    def _after_install(self):
        if self.fail:
            raise ValueError("not installed")

    def _fetch_peers(self, identities, path):
        return iter([path])


class Cases(TestCase):
    def setUp(self):
        self.w = Wake()
        self.addCleanup(self.w.slot.close)
        n = candidate(Underlying,self.w)()
        n.bounded_follower_sync = n.adaptive_poll = True
        n.shared_page_cache = n.public_proof_reservation = object()
        n.active = n.fail = False
        n.peer = n.federation_feed = None
        n.ledger = SimpleNamespace(height=7,committee_test=True)
        self.n = n

    def test_missing_and_stale(self):
        self.assertTrue(all(self.w.due(7) for _ in range(16)))
        self.w.publish(6)
        self.assertTrue(all(self.w.due(7) for _ in range(16)))
        self.w.publish(7)
        self.assertEqual([self.w.due(7) for _ in range(8)], [False,False,False,True]*2)

    def test_restart_and_catchup(self):
        self.w.publish(7)
        self.assertTrue(self.w.due(7))
        self.assertFalse(self.w.due(7))
        self.w.publish(11)
        self.assertTrue(all(self.w.due(h) for h in range(7,12)))

    def test_publication_after_install_only(self):
        self.n.fail = True
        self.assertRaises(ValueError,self.n._after_install)
        self.assertEqual(self.w.slot[:],bytes(8))
        self.n.fail = False
        self.n._after_install()
        self.assertEqual(int.from_bytes(self.w.slot[:],"big"),7)

    def test_keep_all_other_paths(self):
        self.n._after_install()
        self.assertTrue(self.w.due(7))
        for path in ("/round-sync","/transfer-intake","/certified/9","/messages"):
            self.assertEqual(list(self.n._fetch_peers((),path)),[path])
        for field,value in (("active",True),("bounded_follower_sync",False),("adaptive_poll",False),
                             ("peer",True),("shared_page_cache",None),("public_proof_reservation",None),
                             ("federation_feed",True)):
            previous = getattr(self.n,field)
            setattr(self.n,field,value)
            self.assertEqual(list(self.n._fetch_peers((),"/certified/8")),["/certified/8"])
            setattr(self.n,field,previous)
        self.assertEqual(list(self.n._fetch_peers((),"/certified/8")),[])

    def test_forked_publication(self):
        self.w.publish(7)
        self.assertTrue(self.w.due(7))
        self.assertFalse(self.w.due(7))
        pid = os.fork()
        if not pid:
            self.w.publish(8)
            os._exit(0)
        self.assertEqual(os.waitpid(pid,0),(pid,0))
        self.assertTrue(self.w.due(7))
        self.assertEqual(int.from_bytes(self.w.slot[:],"big"),8)
