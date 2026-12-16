"""Tamper tests on the public synthetic history. No signing or live balance claims."""
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from archive import check, engine
from proof_mirror import cid, local, publish, raw
from proofs import retain

EVIDENCE = Path(__file__).with_name('evidence')


class ArchivedClaim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine.keyless()
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.store = Path(cls.tmp.name)
        doc = json.loads(lzma.decompress((EVIDENCE/'history.json.xz').read_bytes()))
        cls.target = retain(cls.store, doc)
        cls.pins = cls.target['pins']
        cls.root = cls.target['root']

    def test_changed_receipt_even_when_rehashed(self):
        m = json.loads(local(self.store, self.root))
        m['receipts'][1] = m['receipts'][0]
        key = cid(raw(m))
        publish(self.store/key, raw(m))
        with self.assertRaisesRegex(ValueError, 'Receipt differs'):
            check(self.store, self.pins, key)

    def test_wrong_chain(self):
        with self.assertRaisesRegex(ValueError, 'Profile'):
            check(self.store, dict(self.pins, chain='other'), self.root)

    def test_wrong_floor(self):
        with self.assertRaisesRegex(ValueError, 'Broken ancestry'):
            check(self.store, self.pins, self.root, dict(height=3, root=self.pins['cid']))

    def test_expired_checkpoint(self):
        from cryptogenesis import history
        from port import c
        m = json.loads(local(self.store, self.root))
        profile = json.loads(local(self.store, m['profile']))
        cp = json.loads(local(self.store, m['checkpoints'][-1]))
        with self.assertRaisesRegex(ValueError, 'expired'):
            history.authenticate(profile['policy'], self.pins['pin'], cp,
                                 at_unix=cp['statement']['valid_until'], backend=c)


if __name__ == '__main__':
    unittest.main()
