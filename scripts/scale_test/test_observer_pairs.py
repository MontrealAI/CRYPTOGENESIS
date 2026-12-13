"""No stage or credit. Public byte encoding and observer selection tests."""
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import observer_pairs as opt
from qualification import proof_components as parts


class Test(unittest.TestCase):
    def test_exact_and_overflow(self):
        native = parts.pairs_to_bytes
        with opt.installed(), opt.packet():
            for i in range(parts.PAGE_PAIRS+3):
                raw = bytes([i])*parts.PAIR_BYTES
                pair = parts.bytes_to_pairs(raw)
                self.assertEqual(parts.pairs_to_bytes(pair),raw)
                self.assertEqual(parts.pairs_to_bytes(dict(reversed(list(pair.items())))),raw)
            self.assertEqual(len(opt._current.get()),parts.PAGE_PAIRS)
        self.assertIsNone(opt._current.get())
        self.assertIs(native,parts.pairs_to_bytes)

    def test_changed_either_family_and_scope(self):
        pair = parts.bytes_to_pairs(bytes(parts.PAIR_BYTES))
        alternate = parts.bytes_to_pairs(bytes([1])*parts.PAIR_BYTES)
        native = parts.pairs_to_bytes
        with self.assertRaisesRegex(RuntimeError,"interrupted"),opt.installed(),opt.packet():
            parts.pairs_to_bytes(pair)
            for key in parts.SUITES:
                changed = pair | {key:alternate[key]}
                self.assertEqual(parts.pairs_to_bytes(changed),native(changed))
                with self.assertRaises(ValueError):
                    parts.pairs_to_bytes(pair | {key:"!"+pair[key][1:]})
            raise RuntimeError("interrupted")
        self.assertIsNone(opt._current.get())
        self.assertIs(native,parts.pairs_to_bytes)

    def test_observer_only(self):
        class Store:
            _pinned_validator = None
        class Base:
            active = external_signing = base_height = False
            ledger = NS(committee_test=True)
            store = Store()
            public_proof_reservation = disk_history = True
            federation_feed = None
            identity = "seat-7"
            def _install(self,*args,**kw):
                return opt._current.get() is not None
        node = opt.observer(Base,Store)()
        def install(**kw):
            return node._install({},"peer-sync",advanced=NS(_state={"validators":{}}),**kw)
        self.assertTrue(install())
        self.assertFalse(install(durable=True))
        self.assertFalse(node._install({},"peer-sync",advanced=NS(_state={"validators":{"seat-7":{}}})))
        for attr,val in (("active",True),("external_signing",True),("federation_feed",True),
                         ("public_proof_reservation",None),("disk_history",False),("base_height",1)):
            with patch.object(node,attr,val):
                self.assertFalse(install())
        node.store._pinned_validator = node.identity
        self.assertFalse(install())


if __name__ == "__main__":
    unittest.main()
