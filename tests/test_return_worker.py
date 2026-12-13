"""The experimental verifier must never escape the initial TEST store open."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import return_worker as r
import early_seal


class ReturnScope(unittest.TestCase):
    def setUp(self):
        self.node=r.Returning.__new__(r.Returning)
        self.node._opening_provider="provider"
        self.node.store_type=r.join.JoinStore
        self.node.base_height=0
        self.node.disk_history=True
        self.node.federation_feed=None
        self.genesis=dict(validator_capacity=r.join.cc.COMMITTEE_TEST_PROFILE,native_asset=dict(symbol="TEST"))

    def test_outside_initial_test_index(self):
        for name,value in (("_opening_provider",None),("store_type",object),("base_height",1),
                           ("disk_history",False),("federation_feed",object())):
            with (self.subTest(name=name),patch.object(self.node,name,value),
                  patch.object(early_seal,"overlap") as hook,
                  patch.object(r.join.JoinNode,"_open_store",return_value=17)):
                self.assertEqual(self.node._open_store(self.genesis,None),17)
                hook.assert_not_called()
        for invalid in (dict(native_asset=dict(symbol="other")),dict(financial_authority=False),
                        dict(validator_capacity="wrong")):
            with (patch.object(early_seal,"overlap") as hook,
                  patch.object(r.join.JoinNode,"_open_store",return_value=17)):
                self.assertEqual(self.node._open_store(self.genesis|invalid,None),17)
                hook.assert_not_called()

    def test_failure_restores_hooks(self):
        before=early_seal.unified_network.verify_certified,early_seal.OpenSSLCrypto.verify
        def fail(*args):
            self.assertIsNot(early_seal.OpenSSLCrypto.verify,before[1])
            raise RuntimeError("test failure")
        with patch.object(r.join.JoinNode,"_open_store",fail):
            self.assertRaisesRegex(RuntimeError,"test failure",self.node._open_store,self.genesis,None)
        self.assertEqual(before,(early_seal.unified_network.verify_certified,early_seal.OpenSSLCrypto.verify))

    def test_provider_lifetime(self):
        with patch.object(r.join.JoinNode,"__init__",side_effect=RuntimeError("injected")):
            self.assertRaises(RuntimeError,self.node.__init__,memory_library="unused")
        self.assertIsNone(self.node._opening_provider)


if __name__=="__main__":
    unittest.main()
