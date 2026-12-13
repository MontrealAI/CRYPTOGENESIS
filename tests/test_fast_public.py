"""Differential controls for the optional public history accelerator."""
from copy import deepcopy
from pathlib import Path
from random import Random
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import fast_public as fast
import fast_worker
from cryptogenesis import codec, ledger


class Differential(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native=fast.compile_local()

    def compare(self,value,limit=codec.MAX_BYTES):
        try:
            expected=fast.CANON(value,max_bytes=limit)
        except codec.CodecError as error:
            with self.assertRaises(codec.CodecError) as observed:
                codec.canonical(value,max_bytes=limit)
            self.assertEqual(str(error),str(observed.exception))
        else:
            self.assertEqual(expected,codec.canonical(value,max_bytes=limit))

    def test_boundary(self):
        nested=0
        for _ in range(codec.MAX_DEPTH):
            nested=[nested]
        with fast.installed(self.native,audit=True) as stats:
            for case in (False, None, True, codec.MAX_INT,-codec.MAX_INT,-2**63,2**63,2**128,
                         0.0,float("nan"),"",["\x00","\n","\r","\x7f",'"',"\\","é"], "Ω",
                         {"z":1,"a":[{"vv":False,"aa":"x"}]}, {1:"x"},(1,),nested,[nested],
                         [None]*19999,[None]*20000,"a"*262144,"a"*262145,
                         {str(i):i for i in range(10000)}):
                self.compare(case)
            for limit in (-1,0,1,2,3,5,True,2**66):
                self.compare([1],limit)
            self.assertGreater(stats["canonical"],8)
            self.assertRaises(codec.CodecError,codec.loads,b'{"a":0,"a":1}')

    def test_seeded(self):
        rng=Random(184)
        def sample(level=0):
            kind=rng.randrange(6 if level<5 else 4)
            if kind==0: return None
            if kind==1: return rng.choice([False,True])
            if kind==2: return rng.randint(-codec.MAX_INT,codec.MAX_INT)
            if kind==3: return "".join(chr(rng.randrange(128)) for _ in range(rng.randrange(16)))
            if kind==4: return [sample(level+1) for _ in range(rng.randrange(6))]
            return {str(rng.randrange(100)):sample(level+1) for _ in range(rng.randrange(6))}
        with fast.installed(self.native,audit=True):
            for _ in range(2500):
                item=sample()
                self.compare(item,rng.choice([8,32,128,2048,codec.MAX_BYTES]))
                self.assertEqual(ledger.deepcopy(item),deepcopy(item))

    def test_copy(self):
        class Special(list):
            def __deepcopy__(self,memo):
                return "special"
        with fast.installed(self.native):
            a=[]
            original={"a":a,"b":a}
            a.append(original)
            copy=ledger.deepcopy(original)
            self.assertIs(copy["a"],copy["b"])
            self.assertIs(copy["a"][0],copy)
            self.assertIsNot(copy["a"],a)
            copy["a"].append(2)
            self.assertEqual(len(a),1)
            self.assertEqual(ledger.deepcopy({"a":Special()}),{"a":"special"})
            self.assertEqual(ledger.deepcopy(a,{id(a):5}),5)
            self.compare(a)

    def test_in_place_changes_and_restore(self):
        body={"a":[1],"b":"x"}
        with self.assertRaisesRegex(RuntimeError,"injected"):
            with fast.installed(self.native,audit=True) as stats:
                results=[]
                for value in (1,2,True,False,1):
                    body["a"][0]=value
                    results.append(ledger.block_id(body))
                    self.assertEqual(results[-1],fast.BLOCK(body))
                self.assertEqual(len(set(results)),4)
                self.assertEqual(stats["blocks"],5)
                body["a"][0]=2**70
                self.assertRaises(codec.CodecError,ledger.block_id,body)
                raise RuntimeError("injected")
        self.assertIs(ledger.block_id,fast.BLOCK)
        self.assertIs(codec.canonical,fast.CANON)
        self.assertIs(ledger.deepcopy,deepcopy)

    def test_launcher_closes_cleanly(self):
        from qualification import committee_rotation_campaign as campaign
        pool=fast_worker.pool_type(campaign)()
        pool.close()
        self.assertEqual(pool.server.returncode,0)


if __name__=="__main__":
    unittest.main()
