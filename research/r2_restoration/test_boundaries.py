"""Read public rehearsal material only. Probe refusal contracts on independent drafts."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from cryptogenesis import codec, crypto
from cryptogenesis.ledger import LedgerError
from qualification.unified_rules import StandardNativeLedger
from qualification.unified_network import StandardCrypto

def stop(*args):
    raise AssertionError("no signing")

class PublicChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        crypto.OpenSSLCrypto.generate = crypto.OpenSSLCrypto.sign = StandardCrypto.sign = stop
        cls.origin=codec.loads((root/"origin").read_bytes())

    def test_binding(self):
        for field in ("pdf","supplement","register","distribution"):
            g=deepcopy(self.origin)
            g["opening_continuity"]["panel_recovery"]["restoration"]["pins"][field]="0"*64
            with self.assertRaisesRegex(LedgerError,"pinned R2"):
                StandardNativeLedger(g,StandardCrypto())
        for path in (("native_asset","symbol"),("opening_continuity","admission_host"),
                     ("opening_continuity","candidate_text"),("founder_authority","continuity_charter")):
            g=deepcopy(self.origin)
            g[path[0]][path[1]]="SOV" if path[1]=="symbol" else "0"*96+":"+"0"*96
            with self.assertRaises(LedgerError):
                StandardNativeLedger(g,StandardCrypto())

    def test_boundaries(self):
        chain=StandardNativeLedger(self.origin,StandardCrypto())
        for i in range(1,18):
            b=codec.loads((root/f"block-{i:02}").read_bytes())
            if i in (4,9,11,12,13,17):
                before=chain.state_commitment()
                bad=deepcopy(b)
                bad["certificate"].popitem()
                with self.assertRaises(LedgerError):
                    chain.commit(bad)
                self.assertEqual(before,chain.state_commitment())
            chain.commit(b)
            if i in (4,9,11,12,13,17):
                before=chain.state_commitment()
                with self.assertRaises(LedgerError):
                    chain.commit(b)
                self.assertEqual(before,chain.state_commitment())
            if i in (4,9,11):
                with self.assertRaisesRegex(LedgerError,"vacant governor"):
                    chain._governance_policy(chain.state,"rotate_governor",dict(governor="governor-1",policy={}))
                with self.assertRaisesRegex(LedgerError,"vacant governor"):
                    chain._quorum(chain.state,dict.fromkeys(["governor-1","governor-2","governor-3"]),b"no vote",governance=True)
            if i==9:
                self.assertEqual(chain.state["founder_authority"]["continuity"]["absent_reviewers"],
                                 ["reader-a","reader-b"])
if __name__=="__main__":
    root=Path(sys.argv.pop(1))
    unittest.main(verbosity=2)
