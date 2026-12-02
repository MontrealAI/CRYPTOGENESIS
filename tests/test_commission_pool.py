"""Round composition, independent inclusion, native roles, and bounded roster inputs."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qualification import commission_pool as pool
from sovereign_compute.evm import native_address


def entry(index):
    return pool.Commission(native_address(10 + index%4),sha256(str(index).encode()).hexdigest(),1)


class CommissionPool(unittest.TestCase):
    def test_complete_4097_roster_and_boundary_payees(self):
        rows = [entry(i) for i in range(4097)]
        manifest = pool.Manifest(rows)
        self.assertEqual(manifest.root[1],4097)
        for idx in (0,255,256,4095,4096):
            proof = manifest.proof(idx)
            self.assertTrue(pool.verify(manifest.root,len(rows),idx,rows[idx],proof))
            self.assertFalse(pool.verify(manifest.root,len(rows),idx,replace(rows[idx],amount=2),proof))
            with self.subTest(index=idx):
                self.assertFalse(pool.verify((manifest.root[0],4096),len(rows),idx,rows[idx],proof))
                self.assertFalse(pool.verify(manifest.root,len(rows),idx,rows[idx],list(reversed(proof))))
        with self.assertRaises(ValueError):
            manifest.proof(4097)

    def test_manifest_rejects_duplicate_spec_and_overflow(self):
        row = entry(0)
        for invalid in ([],[row,replace(row,payee=native_address(15))],
                        [replace(row,amount=pool.MAX_AMOUNT),entry(1)],[replace(row,amount=0)],
                        [replace(row,payee="00"*20)],[row]*(pool.CAPACITY+1)):
            with self.subTest(count=len(invalid)), self.assertRaises(ValueError):
                pool.Manifest(invalid)

    def test_custody_preparation_and_scope(self):
        tree = pool.Manifest([entry(0)])
        roles = [native_address(i) for i in (1,2,3)]
        encoded = pool.creation(tree,100,*roles)
        self.assertTrue(encoded.startswith(pool.contract()["create"]))
        self.assertEqual(len(encoded)-len(pool.contract()["create"]),6*64)
        for bad in ((roles[0],roles[1],roles[1]),(roles[0],entry(0).payee,roles[2])):
            with self.assertRaises(ValueError):
                pool.creation(tree,100,*bad)
        calldata=pool.review_call(0,entry(0),"ab"*32,tree.proof(0))
        self.assertEqual(len(calldata),8+31*64)
        with self.assertRaises(ValueError):
            pool.review_call(0,entry(0),"00"*32,tree.proof(0))

    def test_valid_manifest_identity_and_oversize_line(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"manifest.jsonl"
            row=entry(0)
            content=(json.dumps(vars(row))+"\n").encode()
            path.write_bytes(content)
            tree, digest=pool.read_manifest(path)
            self.assertEqual(digest,sha256(content).hexdigest())
            self.assertEqual(tree.commissions,(row,))
            path.write_bytes(b" "*513)
            with self.assertRaises(ValueError):
                pool.read_manifest(path)


if __name__=="__main__":
    unittest.main()
