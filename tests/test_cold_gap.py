"""Refusal controls for the interrupted TEST public replay probe."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import cold_gap as gap


def page(data):
    return sha256(data).hexdigest()


class MissingSeals(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.cache=gap.wire.SharedPageCache(self.root/"cache")
        self.records={h:SimpleNamespace(pages={page(b):b}) for h,b in ((499,b"first"),(500,b"second"))}
        self.reads=[(h,role) for h in (499,500) for role in (gap.PROVIDER,"seat-169")]

    def test_verified_alternate_required_at_both_heights(self):
        gap.check_pulls(self.reads)
        for item in self.reads:
            self.assertRaises(ValueError,gap.check_pulls,[x for x in self.reads if x!=item])

    def test_corrupt_page_is_detected_and_replaced(self):
        key=gap.poison(self.cache,self.records)
        self.assertEqual(self.cache.slot(key).read_bytes(),bytes(6))
        self.assertIsNone(self.cache.read(key,6))
        self.cache.store(key,b"second")
        self.assertEqual(self.cache.read(key,6),b"second")

    def test_warm_cache_cannot_claim_cold_start(self):
        self.cache.store(page(b"first"),b"first")
        self.assertRaisesRegex(ValueError,"already present",gap.poison,self.cache,self.records)

    def test_broken_cache_that_trusts_bad_data_fails(self):
        with patch.object(self.cache,"read",return_value=bytes(6)):
            self.assertRaisesRegex(ValueError,"corruption accepted",gap.poison,self.cache,self.records)

    def test_provider_pin_precedes_replay(self):
        lib=self.root/"wrong"
        lib.write_bytes(b"unregistered")
        self.assertRaisesRegex(ValueError,"provider drift",gap.probe,self.root,lib)

    def test_inventory_checked_before_launch(self):
        with patch.object(gap,"digest",return_value="95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab"), \
                patch.object(gap.ladder_index,"index",return_value="wrong"), \
                patch.object(gap,"sources") as serve:
            self.assertRaisesRegex(ValueError,"wrong original evidence",gap.probe,self.root,self.root)
            serve.assert_not_called()


class Readback(TestCase):
    def setUp(self):
        import json
        from importlib.util import spec_from_file_location, module_from_spec
        folder=Path(gap.__file__).parent/"receipts/a3-gap"
        spec=spec_from_file_location("gap_accounting",folder/"compare.py")
        self.reader=module_from_spec(spec)
        spec.loader.exec_module(self.reader)
        self.rows=[json.loads((folder/f"{i}.json").read_bytes()) for i in range(1,4)]

    def test_all_arms_required_and_no_credit(self):
        receipt=self.reader.compare(self.rows)
        self.assertEqual(receipt["decision"],"HOLD")
        self.assertFalse(receipt["qualification_credit"])
        self.assertRaises(ValueError,self.reader.compare,self.rows[:2])

    def test_modified_measurements_refused(self):
        from copy import deepcopy
        for key,value in (("private_journal_checked",True),("dispatch",True),("wallet_calls",1),
                          ("within_30s",True),("source_sha256","bad"),("engine_files_verified",921),
                          ("verification_calls",15009),("discovery",[]),("damaged_page_replaced","drift")):
            rows=deepcopy(self.rows)
            if key=="within_30s":
                rows[1]["within_30s"]=not rows[1]["within_30s"]
            else:
                rows[1][key]=value
            self.assertRaises(ValueError,self.reader.compare,rows)
        rows=deepcopy(self.rows)
        rows[2]["opening"]["wall_ns"]-=1
        self.assertRaises(ValueError,self.reader.compare,rows)
