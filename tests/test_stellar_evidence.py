from contextlib import closing
from copy import deepcopy
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis.codec import digest
from cryptogenesis import evolution_archive as archive, evolution_receipt as receipt, evolution_registry as registry
from sovereign_compute import capability_index as index, query_continuation as composition, native


class IndexedDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = Path(self.directory.name)/'immutable.sqlite'
        self.seal = digest('test-catalogue-commitment', 1)
        pins = dict.fromkeys(('chain_id','root','tip'), self.seal)
        pins['height'] = 1
        with closing(sqlite3.connect(self.database)) as db, db:
            self.checkpoint = index._populate(db,pins,[
                (name, i, self.seal, 'unestablished')
                for name,count in [('alpha',1),('omega',19)] for i in range(1, count+1)])

    def test_nonmembership_and_full_range_across_pages(self):
        for absent in ['aaa','beta','zzz']:
            result = index.find(self.database,self.checkpoint,name=absent)
            self.assertEqual(index.verify(self.checkpoint,result,name=absent),{'bindings': [], 'next_after': None})
        offset, all_ids = 0, []
        while offset is not None:
            result = index.find(self.database,self.checkpoint,name='omega',after=offset)
            page = index.verify(self.checkpoint,result,name='omega',after=offset)
            all_ids.extend(row[1] for row in page['bindings'])
            offset = page['next_after']
        self.assertEqual(all_ids, list(range(1,20)))

    def test_changed_proof_incomplete_answer_and_wrong_scope_refused(self):
        packet = index.find(self.database,self.checkpoint,name='omega')
        for damage in ('root','omit','left','sibling','scope'):
            bad, checkpoint = deepcopy(packet), deepcopy(self.checkpoint)
            if damage == 'root':
                checkpoint['root'] = self.seal
            elif damage == 'omit':
                bad['rows'].pop()
            elif damage == 'left':
                bad['before'] = None
            elif damage == 'sibling':
                bad['rows'][0]['siblings'][0] = self.seal
            else:
                bad['after'] = 1
            with self.subTest(damage=damage), self.assertRaises(ValueError):
                index.verify(checkpoint,bad,name='omega')

    def test_partition_can_serve_a_complete_cross_boundary_page(self):
        left = Path(self.directory.name)/'first.sqlite'
        right = Path(self.directory.name)/'second.sqlite'
        index.partition(self.database,self.checkpoint,0,6,left)
        index.partition(self.database,self.checkpoint,6,14,right)
        self.database.unlink()
        page = index.find(left,self.checkpoint,name='omega')
        self.assertEqual(index.verify(self.checkpoint,page,name='omega')['next_after'],8)
        with self.assertRaisesRegex(ValueError,'partition'):
            index.find(left,self.checkpoint,name='omega',after=8)
        continued = index.find(right,self.checkpoint,name='omega',after=8)
        self.assertEqual(index.verify(self.checkpoint,continued,name='omega',after=8)['next_after'],16)
        absent = index.find(right,self.checkpoint,name='zzz')
        self.assertEqual(index.verify(self.checkpoint,absent,name='zzz')['bindings'],[])

    def test_corrupt_index_cannot_omit_a_result(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("DELETE FROM leaves WHERE name='omega' AND contract=2")
        with self.assertRaises(ValueError):
            index.find(self.database,self.checkpoint,name='omega')


class ReadonlyMissionTests(unittest.TestCase):
    def test_refuses_changed_plan_checkpoint_and_resource_budgets(self):
        commitment = digest('test-readonly-contract', 1)
        class Snapshot:
            chain_id = tip = commitment
            height = 3
            def compute_config(self):
                return {'profile': native.STRICT_PROFILE}
            def state_commitment(self):
                return commitment
        chain = Snapshot()
        step = {'contract': 1, 'code': commitment, 'epoch': 1, 'operation': 0,
                'args':[1,0],'fuel':30,'dependencies': {}}
        tail = {'step': step, 'following': composition.END}
        head = {'step': step, 'following': composition.step_link(**tail)}
        cursor = composition.start(chain, composition.step_link(**head),initial=2,max_fuel=31,max_steps=2)
        original = deepcopy(cursor)
        with patch.object(native,'query',return_value={'fuel_used': 5,'result': 3}):
            with self.assertRaisesRegex(ValueError,'unplanned'):
                composition.advance(chain,cursor,composition.checkpoint_id(cursor),[tail])
            with self.assertRaisesRegex(ValueError,'resource'):
                composition.advance(chain,cursor,composition.checkpoint_id(cursor),[head,tail])
            with self.assertRaisesRegex(ValueError,'reference'):
                composition.advance(chain,{**cursor,'result':900},composition.checkpoint_id(cursor),[head])
            with self.assertRaisesRegex(ValueError,'bounded page'):
                composition.advance(chain,cursor,composition.checkpoint_id(cursor),[head]*9)
            partial = composition.advance(chain,cursor,composition.checkpoint_id(cursor),[head])
            with self.assertRaisesRegex(ValueError,'snapshot'):
                chain.height += 1
                composition.advance(chain,partial,composition.checkpoint_id(partial),[tail])
        self.assertEqual(cursor, original)


class EvolutionSegments(unittest.TestCase):
    def test_external_endpoints_bind_complete_order_and_chain(self):
        domain = digest('segment-test',0)
        desc = registry.descriptor('native-test','0'*40,domain,domain,domain)
        start = archive.origin({'verification':desc},domain)
        rows = []
        for number in range(1, 17):
            new = {**desc,'evidence':digest('segment-row-evidence',number)}
            rows.append({'component':'verification','previous':digest('evolution-capability-v1',desc),'successor':new,
                         'constitution':domain,'parent':domain,'state_root':domain,'height':number})
            desc = new
        packet = {'schema':receipt.SCHEMA,'chain_id':domain,'segment':1,'start':start,'rows':rows}
        end = archive.fold(start,rows)
        pins = {'chain_id':domain,'segment':1,'first':receipt.anchor_id(domain,start),'last':receipt.anchor_id(domain,end)}
        self.assertEqual(receipt.verify(packet,**pins),end)
        for changed in (rows[::-1],rows[:-1],rows[:2]+rows[3:]+[rows[-1]], [{**rows[0],'state_root':digest('other',1)},*rows[1:]]):
            with self.assertRaises(ValueError):
                receipt.verify({**packet,'rows':changed},**pins)
        with self.assertRaises(ValueError):
            receipt.verify(packet,**{**pins,'segment':2})


class IndexedOperatingRights(unittest.TestCase):
    def test_revoked_dependency_and_incomplete_or_old_native_proofs(self):
        import sys
        from importlib.util import find_spec
        if sys.platform != 'linux' or not find_spec('wasmtime'):
            self.skipTest('strict native worker required')
        from sovereign_compute import omega_assets as assets
        from tests.test_omega_assets import OmegaAssetsTest
        OmegaAssetsTest.setUpClass()
        fixture = OmegaAssetsTest()
        fixture.setUp()
        fixture.register()
        fixture.licence()
        chain = fixture.chain
        dependency = assets.asset_id(chain.chain_id,1)
        target = assets.asset_id(chain.chain_id,2)
        child = {**fixture.document, 'version':'composite-v1','dependencies':[dependency]}
        fixture.certify(assets.prepare(chain,'worker','register',2,{'description':child})['proposal'])
        def context():
            current = fixture.chain
            pins = {'height':current.height, 'root':current.state_commitment(),'chain_id':current.chain_id,'tip':current.tip}
            proofs = [assets.prove(current,1,fixture.document),assets.prove(current,2,child)]
            return pins, proofs
        principal = assets._actor(chain,'worker')
        pins, proofs = context()
        def selected(anchors, collection):
            return index.dependency_rights(chain.genesis,anchors,target=target,principal=principal,proofs=collection)
        self.assertEqual(selected(pins,proofs)['operating_rights'],sorted([target,dependency]))
        with self.assertRaisesRegex(ValueError,'unprovided'):
            selected(pins,proofs[1:])
        fixture.send('member','revoke-licence', recipient='worker')
        revoked, updated = context()
        with self.assertRaises(ValueError):
            selected(revoked,proofs)
        with self.assertRaisesRegex(ValueError,'operating rights'):
            selected(revoked,updated)
