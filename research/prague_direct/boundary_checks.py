"""Boundary checks for the standalone direct-call TEST experiment."""
from types import SimpleNamespace
import unittest

from cryptogenesis import evolution_registry as registry
from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError
from sovereign_compute import evm, evm_review, native, prague, prague_call_lab as lab
from sovereign_compute import prague_resource_execution as v3, prague_resources as policy


SOURCE = 'a697dce09cce5a0539d406af9fe4c4a29bc56248'


class TestLeaf(unittest.TestCase):
    def setUp(self):
        self.proof = digest('direct-call-lab-v1', lab.registration(SOURCE))
        self.message = dict(runtime=lab.PROFILE, to='01'*20, gas=3_000_000,
                            value=0, data='c9c65396', code=evm.code_commitment('00'))
        self.before = registry.descriptor(policy.PROFILE, SOURCE, prague.dependencies(),
                                          v3.specification(), self.proof)
        self.after = registry.descriptor(lab.PROFILE, SOURCE, prague.dependencies(),
                                         lab.specification(), self.proof)
        self.genesis = {'name':'SOVEREIGN Compute qualification','launch_profile':'pq-only-valueless-v1',
                        'evolution_registry':{'active':{'evm':{'source':SOURCE,'evidence':self.proof}}}}

    def test_fixture_registration(self):
        lab.require_lab(self.genesis,self.after)
        for field, value in [('name','other'),('launch_profile','other'),('financial_authority',{})]:
            with self.subTest(field=field), self.assertRaises(LedgerError):
                lab.require_lab({**self.genesis,field:value},self.after)
        with self.assertRaises(LedgerError):
            lab.require_lab(self.genesis,{**self.after,'source':'0'*40})

    def test_successor_edge(self):
        registry._edge('evm',self.before,self.after)
        self.assertNotEqual(v3.specification(),lab.specification())
        for side in ['before','after']:
            for field in ['dependencies','specification']:
                before,after = self.before.copy(),self.after.copy()
                (before if side=='before' else after)[field] = self.proof
                with self.subTest(side=side,field=field), self.assertRaises(LedgerError):
                    registry._edge('evm',before,after)
        with self.assertRaises(LedgerError):
            registry._edge('evm',self.after,self.before)

    def test_call_bound_and_profile(self):
        self.assertEqual(lab.prepare('evm_call',self.message)['gas'],3_000_000)
        for update in [{'gas':0},{'gas':True},{'gas':3_000_001},{'runtime':policy.PROFILE}]:
            with self.subTest(update=update), self.assertRaises(LedgerError):
                lab.prepare('evm_call',{**self.message,**update})
        with self.assertRaises(LedgerError):
            lab.prepare('evm_wasm_atomic',self.message)
        with self.assertRaises(LedgerError):
            policy.prepare('evm_call',{**self.message,'runtime':policy.PROFILE})

    def test_creation_cap_unchanged(self):
        self.assertEqual(policy.MAX_CALL_GAS,2_000_000)
        create = dict(runtime=lab.PROFILE, data='00', gas=8_000_000, value=0)
        self.assertEqual(lab.prepare('evm_create',create)['gas'],8_000_000)
        with self.assertRaises(LedgerError):
            lab.prepare('evm_create',{**create,'gas':8_000_001})

    def test_receipt_profile(self):
        result = dict(outcome='success', gas_used=2_502_304, address='01'*20, output='', logs=[])
        lab.validate_receipt(result,'evm_call')
        with self.assertRaises(LedgerError):
            v3.validate_receipt(result,'evm_call')
        with self.assertRaises(LedgerError):
            lab.validate_receipt({**result,'gas_used':3_000_001},'evm_call')

    def test_native_charge_and_review(self):
        config = dict(profile=native.STRICT_PROFILE,evm=lab.PROFILE,base_fee=3,fuel_price=1)
        payload = dict(action='evm_call',input=self.message,fee=3_000_003)
        self.assertEqual(native.required_fee(config,payload),3_000_003)
        self.assertEqual(native.declared_fuel(payload),3_000_000)
        fields = evm_review.signing_review(SimpleNamespace(compute_config=lambda:config),payload)
        self.assertEqual(fields['evm_gas'],'3000000')
        self.assertEqual(fields['evm_native_debit'],'3000003')
        self.assertEqual(fields['evm_runtime'],lab.PROFILE)
        self.assertEqual(fields['evm_code'],self.message['code'])


if __name__=='__main__':
    unittest.main(verbosity=2)
