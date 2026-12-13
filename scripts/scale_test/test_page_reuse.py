"""Installed TEST page differential. No key, network, worker dispatch or vote."""
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import fast_public
from page_reuse import Pages, codec, state_pages


class TestPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = fast_public.compile_local()

    def test_native_equivalence(self):
        examples = [[],[["a",{"value":True}]], [["x", {"key":"a"*1000}]],
                    [{"k":"\\\n\"","n":-codec.MAX_INT}],["z"*codec.MAX_STRING]]
        expected = list(map(state_pages.page_digest,examples))
        memo = Pages(codec.MAX_BYTES,audit=True)
        with fast_public.installed(self.module), memo.use():
            for _ in range(2):
                self.assertEqual(list(map(state_pages.page_digest,examples)),expected)
        self.assertEqual(memo.hits,len(expected))

    def test_mutation_and_order(self):
        memo = Pages(4096,audit=True)
        page = [["a", {"x":True,"y":1}]]
        first = memo(page)
        self.assertEqual(first,memo([["a", {"y":1,"x":True}]]))
        page[0][1]["x"] = 1
        self.assertNotEqual(first,memo(page))
        page[0][0] = "b"
        self.assertNotEqual(first,memo(page))
        self.assertEqual(memo.hits,1)

    def test_wire_refusals(self):
        memo = Pages(codec.MAX_BYTES)
        nested = []
        for _ in range(codec.MAX_DEPTH+1):
            nested = [nested]
        with fast_public.installed(self.module), memo.use():
            for bad in [nested, [True]*codec.MAX_ITEMS, [None,1.0], {"v":2**63},
                        {1:"bad"}, ["é"], ["x"*(codec.MAX_STRING+1)], ["q"*codec.MAX_STRING]*9]:
                with self.assertRaises(codec.CodecError):
                    state_pages.page_digest(bad)
        self.assertEqual(memo.calls,0)

    def test_eviction_and_oversize_bypass(self):
        for limit in [0,210]:
            memo = Pages(limit,audit=True)
            for v in ["a","b","c","a","x"*5000]:
                self.assertEqual(memo([v]),state_pages.page_digest([v]))
                self.assertLessEqual(memo.peak,limit)
            self.assertEqual(memo.evictions,3 if limit else 0)
            self.assertEqual(memo.hits,0)

    def test_cache_failure_and_unwind(self):
        original = state_pages.page_digest
        memo = Pages(4096,audit=True)
        memo([])
        memo.entries[b"[]"] = "wrong"
        with self.assertRaisesRegex(ValueError,"different native"), memo.use():
            state_pages.page_digest([])
        self.assertIs(state_pages.page_digest, original)
        with self.assertRaisesRegex(ValueError,"unexpected"), memo.use(), memo.use():
            self.fail()


class WorkerTests(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace
        from page_worker import candidate
        class Stub:
            active = False
            peer = federation_feed = None
            base_height = 0
            disk_history = public_proof_reservation = True
            ledger = SimpleNamespace(committee_test=True)
            def _open_store(self, genesis, crypto):
                return state_pages.page_digest([])
            def poll(self):
                return state_pages.page_digest([])
        self.orig = state_pages.page_digest
        self.addCleanup(lambda: self.assertIs(state_pages.page_digest,self.orig))
        self.Stub = Stub
        self.Node = self.enterContext(candidate(Stub))
        self.g = {"native_asset":{"symbol":"TEST"}}

    def test_test_scope(self):
        for g in [{},dict(self.g,financial_authority=False),{"native_asset":{"symbol":"SOV"}}]:
            node = self.Node()
            self.assertEqual(node._open_store(g,None),self.orig([]))
            self.assertFalse(hasattr(node,"_test_pages"))
        for name,value in [("base_height",1),("disk_history",False),
                           ("federation_feed",object()),("public_proof_reservation",None)]:
            node = self.Node()
            setattr(node,name,value)
            node._open_store(self.g,None)
            self.assertFalse(hasattr(node,"_test_pages"))

    def test_voter_and_peer_bypass(self):
        for name,value in [("active",True),("peer",object()),("federation_feed",object())]:
            node = self.Node()
            node._open_store(self.g,None)
            setattr(node,name,value)
            self.assertEqual(node.poll(),self.orig([]))
            self.assertEqual(node._test_pages.calls,1)
        other = self.Node()
        other._open_store(self.g,None)
        self.assertEqual(other._test_pages.hits,0)
        other.poll()
        self.assertEqual(other._test_pages.hits,1)

    def test_thread_scope_and_unwind(self):
        from concurrent.futures import ThreadPoolExecutor
        node = self.Node()
        with ThreadPoolExecutor(1) as pool, self.assertRaisesRegex(ValueError,"nested"), node._using_pages():
            self.assertEqual(pool.submit(state_pages.page_digest,[]).result(),self.orig([]))
            self.assertEqual(node._test_pages.calls,0)
            with node._using_pages():
                self.fail()
        state_pages.page_digest([])
        self.assertEqual(node._test_pages.calls,0)

    def test_combined_duty_boundaries(self):
        from types import SimpleNamespace
        from page_worker import candidate
        from exact_ladder import geometry
        with candidate(self.Stub, duties=geometry(250)) as Node:
            node = Node()
            self.assertEqual(node._open_store(self.g,None),self.orig([]))
            for height in [497,498,499,816]:
                node.ledger = SimpleNamespace(committee_test=True,height=height)
                node.poll()
            self.assertFalse(hasattr(node,"_test_pages"))
            node.ledger.height = 500
            node.active = True
            node.poll()
            self.assertFalse(hasattr(node,"_test_pages"))
            node.active = False
            node.poll()
            node.ledger.height = 815
            node.poll()
            node.ledger.height = 816
            node.poll()
            self.assertEqual((node._test_pages.calls,node._test_pages.hits),(2,1))

    def test_priced_memory(self):
        import combined_250 as trial, successor_capacity as sizing
        import json
        request = json.loads((trial.HERE/"exact-request.json").read_bytes())
        baseline = dict(sizing.recovery_projection(),prior=request["previous"])
        fresh = trial.price(baseline)
        cost = 4*codec.MAX_BYTES*250//1024
        self.assertEqual(cost,2048000)
        self.assertEqual(fresh["combined_trial"]["page_memo_estimate_kib"],cost)
        self.assertGreaterEqual(fresh["peak_pss_kib"],baseline["peak_pss_kib"]+cost)
        for bad in [dict(fresh,peak_pss_kib=fresh["peak_pss_kib"]-cost),dict(fresh,combined_trial={})]:
            with self.assertRaisesRegex(ValueError,"unpriced"):
                trial.check(dict(request=request,projection=bad,stage=trial.exact.geometry(250)),request)


if __name__=="__main__":
    unittest.main()
