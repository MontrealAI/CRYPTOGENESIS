from copy import deepcopy
from importlib.util import find_spec
import sys
import unittest

from cryptogenesis import ledger
from cryptogenesis.codec import digest
from qualification import public_commerce as sample
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import economic_delegation as ed, omega_assets, omega_capital, omega_market, service_order


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "Linux Wasmtime isolation required")
class PublicEconomicAuthority(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto,cls.seats,cls.keys,cls.genesis = sample.genesis_material()
        cls.base = StandardNativeLedger(cls.genesis,cls.crypto)
        cls.owner,cls.agent = sample.BUYER,sample.PROCUREMENT
        cls.scope = {"kind":"hire","jobs":["count-a","count-b"],"spec":digest("test-spec","count"),"service":"stock-count",
            "input_commitment":digest("test-input","example"),"providers":[sample.PROVIDER],"reviewer":sample.CHECKER,
            "arbiter":sample.ARBITER,"until":55}

    def setUp(self):
        self.net = SealingFixture(self.base.fork(),self.seats,self.keys)

    def enroll(self, per_use=80, total=160, stage=130):
        return sample.grant(self.net,self.keys,self.owner,self.agent,"purchase",self.scope,per_use,total,50,
                            max_uses=2,stage_size=2,stage_limit=stage)

    def offer(self,job,price):
        from cryptogenesis.wallet import sign_message
        offer = {"schema":service_order.OFFER,"chain":self.net.ledger.chain_id,"provider":sample.PROVIDER,"buyer":self.owner,
               "job":job,"service":self.scope["service"],"spec":self.scope["spec"],"input_commitment":self.scope["input_commitment"],
               "amount":price,"expires":40}
        return {"offer":offer,"signatures":sign_message(self.crypto,self.keys[sample.PROVIDER],service_order.message("offer-v1",offer))}

    def test_exposure_retries_and_revocation(self):
        authority = self.enroll()
        payment = self.offer("count-a",65)
        proposed = ed.act(self.net.ledger,self.agent,authority,{"quote":payment})
        receipt = sample.include(self.net,self.keys,proposed)
        first = self.net.ledger.state_commitment()
        with self.assertRaises(ValueError):
            self.net.include(receipt)
        second = self.offer("count-b",65)
        with self.assertRaisesRegex(ValueError,"stage spending"):
            ed.act(self.net.ledger,self.agent,authority,{"quote":second})
        with self.assertRaises(ValueError):
            ed.act(self.net.ledger,sample.ALTERNATE,authority,{"quote":second})
        self.assertEqual(first,self.net.ledger.state_commitment())
        sample.include(self.net,self.keys,ed.revoke(self.net.ledger,self.owner,authority))
        with self.assertRaises(ValueError):
            ed.act(self.net.ledger,self.agent,authority,{"quote":self.offer("count-b",4)})
        rec = self.net.ledger.state["compute"]["grants"][authority]
        self.assertEqual((rec["spent"],rec["revoked"],rec["uses"]),(77,True,1))

    def test_wrong_scope_and_missing_limit(self):
        authority = self.enroll(per_use=30)
        original = self.offer("count-a",25)
        with self.assertRaisesRegex(ValueError,"signed spending budget"):
            ed.act(self.net.ledger,self.agent,authority,{"quote":original})
        changed = deepcopy(original)
        changed["offer"]["amount"] -= 5
        with self.assertRaises(ValueError):
            ed.act(self.net.ledger,self.agent,authority,{"quote":changed})
        with self.assertRaises(ValueError):
            ed.grant(self.net.ledger,self.owner,self.genesis["omega_reserve"]["account"],"bad",
                     self.scope,20,100,50)
        with self.assertRaises(ValueError):
            ed.grant(self.net.ledger,self.owner,self.agent,"bad",{**self.scope,"providers":[self.agent]},20,100,50)
        with self.assertRaises(ValueError):
            ed.configure({**self.genesis,"financial_authority":{}})
        without = deepcopy(self.genesis)
        del without[ed.FIELD]
        with self.assertRaises(ValueError):
            StandardNativeLedger(without,self.crypto).transaction("compute",self.agent,{"action":ed.ACT,"input":{}})

    def test_market_recognizes_only_unlocked_balance_plus_external_receipts(self):
        from cryptogenesis import monetary_constitution as constitution, wallet
        from qualification import institution_fixture as fixture
        chain = self.net.ledger
        buyer = next(iter(chain.genesis[constitution.FIELD]["vesting"]))
        self.net.include(fixture.signed(chain,self.keys,"transfer",sample.ALTERNATE,{"to":buyer,"amount":1210}))
        call = lambda a,values: sample.include(self.net,self.keys,omega_assets.prepare(
                self.net.ledger,sample.PROVIDER,a,1,values)["proposal"])
        call("register",{"description":sample.DOCUMENT})
        call("quote-licence",{"recipient":buyer,"rights":["operate"],"until":90,"deadline":60,"exclusive":False,
                              "revocable":True,"price":44})
        quote = omega_assets.inspect(self.net.ledger,1,sample.DOCUMENT,account=buyer)["principal"]["paid_quote"]
        def offers(account):
            return omega_market.offers(self.net.ledger,[{"contract":1,"description":sample.DOCUMENT}],account,
                capability="recount",implementations=[sample.DOCUMENT["implementation"]],
                rights=sample.DOCUMENT["rights"],terms=quote["terms"])
        self.assertEqual(offers(buyer)["offers"],[])
        self.assertTrue(offers(buyer)["unavailable"])
        for custodian in (chain.genesis["omega_treasury"]["account"],chain.genesis["contribution_pool"]["account"]):
            with self.assertRaisesRegex(ValueError,"custody accounts"):
                offers(custodian)
        chain=self.net.ledger
        clocks=chain.genesis[constitution.FIELD]["time_attestors"]
        body=chain.transaction(constitution.CLOCK,clocks[0],{"utc":100*86400},valid_for=1)
        self.net.include(ledger.envelope(body,wallet.sign_message(self.crypto,self.keys[clocks[0]],ledger.tx_message(body)),
            proof={s:wallet.sign_message(self.crypto,self.keys[s],constitution.time_message(body,s)) for s in clocks[1:3]}))
        self.assertEqual(offers(buyer)["offers"][0]["price"],44)

    def test_receipt_requires_real_sale_and_no_duplicate_use(self):
        with self.assertRaisesRegex(ValueError,"no certified capital"):
            omega_capital.inspect(self.net.ledger,"0"*64)
        with self.assertRaises(ValueError):
            omega_capital.accounting({"gross":8,"fees":{"x":2},"sale_fee_units":2,"reinvestment_fee_units":1,
                                     "expenses_units":2,"refund_units":1,"refund_reserve_units":1},1)

    def test_public_stock_inputs_are_reproducible_and_include_both_variances(self):
        rows,expected=sample.sample_work()
        self.assertEqual(len(rows),len(set(tuple(row) for row in rows)))
        self.assertTrue(min(expected)<0<max(expected))
        spec,evidence,queue=sample.successor_report()
        self.assertNotEqual(spec,sample.terms()[2])
        self.assertNotEqual(evidence,digest("stock-count-batch",sample.terms()[1]))
        self.assertEqual(len(queue),sum(value<0 for value in expected))
        for (_,opening,inbound,issued,counted),difference in zip(rows,expected,strict=True):
            self.assertEqual(counted+issued-opening-inbound,difference)
