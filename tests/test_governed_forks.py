"""Verify TEST fork admission, succession and signature boundaries without installing EELS 2."""
from unittest import TestCase
from cryptogenesis import evolution_archive, evolution_registry as registry
from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError
from sovereign_compute import forks, native, prague, prague_client, evm


def descriptor(profile):
    return registry.descriptor(profile, "a"*40,
                               prague.dependencies() if profile == prague.PROFILE else forks.dependencies(),
                               prague.specification() if profile == prague.PROFILE else forks.specification(profile),
                               digest("test-forks", profile))


class GovernedForks(TestCase):
    def setUp(self):
        self.before, self.warm, self.osaka = map(descriptor, (prague.PROFILE, *forks.PROFILES))

    def test_lineage(self):
        for previous, successor in ((self.before,self.warm),(self.warm,self.osaka)):
            registry._edge("evm",previous,successor)
            for field in ("dependencies","specification"):
                for left,right in ((previous | {field:digest("changed",field)},successor),
                                   (previous,successor | {field:digest("changed",field)})):
                    with self.assertRaises(LedgerError):
                        registry._edge("evm",left,right)
        for previous, successor in ((self.before,self.osaka),(self.osaka,self.warm),
                                    (self.osaka,self.before),(self.warm,self.warm)):
            with self.assertRaises(LedgerError):
                registry._edge("evm",previous,successor)

    def test_archived_descriptors(self):
        for d in (self.warm,self.osaka):
            evolution_archive._validate_archived_evm({},self.before,d)
            for genesis, record in (({"financial_authority":{}},d),({},d | {"dependencies":prague.dependencies()})):
                with self.assertRaises(LedgerError):
                    evolution_archive._validate_archived_evm(genesis,self.before,record)

    def test_binding_and_fee(self):
        for name in forks.PROFILES:
            self.assertIn(name,prague_client.PROFILES)
            state = {"evolution_registry":{"active":{"evm":descriptor(name)}}}
            self.assertEqual(forks.active(state),name)
            state["evolution_registry"]["active"]["evm"]["dependencies"] = prague.dependencies()
            with self.assertRaises(LedgerError):
                forks.active(state)
            config = dict(evm=name,profile=native.STRICT_PROFILE,base_fee=1,fuel_price=2,compile_byte_fee=3)
            data = dict(runtime=name, gas=50000, value=0, data="6000")
            def fee(message):
                return native.required_fee(config,dict(action="evm_create",input=message))
            self.assertEqual(fee(data),100007)
            for invalid in (data | {"runtime":prague.PROFILE},data | {"gas":evm.MAX_GAS+1},
                            data | {"runtime":None},data | {"authorizationList":[]},
                            {k:v for k,v in data.items() if k!="runtime"}):
                with self.assertRaises(LedgerError):
                    fee(invalid)
