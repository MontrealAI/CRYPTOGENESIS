from copy import deepcopy
from importlib.util import find_spec
import sys
import unittest

from sovereign_compute import graph_catalogue as catalogue, omega_assets
from tests import test_omega_assets


@unittest.skipUnless(sys.platform == 'linux' and find_spec('wasmtime'), 'strict Linux worker is required')
class GraphCatalogueTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_omega_assets.OmegaAssetsTest.setUpClass()

    def setUp(self):
        self.native = test_omega_assets.OmegaAssetsTest()
        self.native.setUp()
        self.description = {**self.native.document,'capabilities':[f'cap-{i:02d}' for i in range(32)]}
        self.native.certify(omega_assets.prepare(self.native.chain,'member','register',3,
                                                {'description':self.description})['proposal'])
        self.chain = self.native.chain
        self.request = {'goal':'cap-31','account':'member','unit':'capability'}

    def test_exact_continuation_within_a_single_sealed_description(self):
        first = catalogue.page(self.chain,lambda _:self.description,**self.request)
        cursor = catalogue.verify_page(self.chain,first,**self.request)
        self.assertEqual((cursor['contract'],cursor['offset']),(3,16))
        second = catalogue.page(self.chain,lambda _:self.description,after=cursor,**self.request)
        catalogue.verify_page(self.chain,second,expected_after=cursor,**self.request)
        self.assertEqual([row['capability'] for row in first['entries']+second['entries'] if row['matches']],['cap-31'])
        self.assertEqual(first['entries'][0]['qualification'],'unestablished')
        self.assertTrue(second['entries'][-1]['operating_right'])
        with self.assertRaises(ValueError):
            catalogue.verify_page(self.chain,second,**self.request)
        with self.assertRaises(ValueError):
            catalogue.page(self.chain,lambda _:self.description,after=cursor,**{**self.request,'account':'reviewer'})

    def test_missing_wrong_extra_and_duplicate_are_detected(self):
        first = catalogue.page(self.chain,lambda _:self.description,**self.request)
        for alteration in ('missing','wrong','extra','duplicate','short','premature-end'):
            invalid = deepcopy(first)
            if alteration=='missing': invalid['descriptions'].clear()
            if alteration=='wrong': invalid['descriptions']['3']['version']='other'
            if alteration=='extra': invalid['descriptions']['1']=self.description
            if alteration=='duplicate': invalid['entries'][1]=invalid['entries'][0]
            if alteration=='short': invalid['entries'].pop()
            if alteration=='premature-end': invalid['next']=None
            with self.subTest(alteration=alteration),self.assertRaises(ValueError):
                catalogue.verify_page(self.chain,invalid,**self.request)

    def test_individually_valid_deep_metadata_can_be_verified_in_a_wallet_request(self):
        nested = 1
        for _ in range(21):
            nested = [nested]
        deep = {**self.description, 'extensions': {'research.depth':nested}}
        self.native.certify(omega_assets.prepare(self.chain,'member','register',4,{'description':deep})['proposal'])
        query = {**self.request, 'unit':'asset'}
        packet = catalogue.page(self.chain,lambda key:{3:self.description,4:deep}[key],**query)
        self.assertIsInstance(packet['descriptions']['4'],str)
        catalogue.verify_page(self.chain,packet,**query)
