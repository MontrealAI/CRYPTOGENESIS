import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from qualification import stellar_release_gate as gate


class SuccessorRegisterTests(unittest.TestCase):
    source = '5'*40
    def receipt(self, case):
        pin = 'a'*96+':'+'b'*96
        result = {'schema':gate.SCHEMA,'source':self.source,'case':case,
                'native_checkpoint':dict(chain_id=pin,root=pin,tip=pin,height=37),
                'effects':gate.COUNTERS[case].copy(),'observations_sha256':['3'*64]*gate.OBSERVATIONS[case],
                'resources':{'wall_ns':12,'children_cpu_ns':13,'largest_waited_child_rss_kib':14}}

        if case=='SS-07':
            result['schema'] = gate.FRAME_SCHEMA
            result['native_checkpoint']['height'] = 2
            result['prague_checkpoint'] = dict(result['native_checkpoint'],chain_id='c'*96+':'+'d'*96,height=11)
        return result

    def test_separate_prague_history_and_cold_observations_required(self):
        for damage in ('absent','same_chain','unreviewed_extra','wasm_only','incomplete_trace'):
            receipt = self.receipt('SS-07')
            if damage=='absent':
                del receipt['prague_checkpoint']
            elif damage=='same_chain':
                receipt['prague_checkpoint']['chain_id'] = receipt['native_checkpoint']['chain_id']
            elif damage=='unreviewed_extra':
                receipt['prague_checkpoint']['unreviewed'] = 'fixture'
            elif damage=='wasm_only':
                receipt['observations_sha256'] = receipt['observations_sha256'][:2]
            else:
                receipt['effects']['prague_peak_events'] = 23
            with self.subTest(damage=damage),self.assertRaises(ValueError):
                gate.validate(receipt,self.source,'SS-07')

    def test_late_wallet_uses_exact_atomic_decimal_wire_format(self):
        head = self.receipt('SS-05')['native_checkpoint']
        replay = dict(trusted_head=head,terminal_accounts=1027,registered_with_owner_proof=323,
                      certified_blocks=324,restored_pages=65,modified_balance_rejected=True)
        shape = {'counts':{'accounts':131073,'contracts':4097}}
        with TemporaryDirectory() as tmp:
            for balance in ('2',2,'02','3'):
                campaign = Mock(root=Path(tmp))
                campaign.run.side_effect = [head,dict(replay,wallet_balance=balance),shape]
                with self.subTest(balance=balance):
                    if balance=='2':
                        self.assertEqual(gate.accounts(campaign,self.source),(head,gate.COUNTERS['SS-05']))
                    else:
                        with self.assertRaisesRegex(ValueError,'funding or ownership'):
                            gate.accounts(campaign,self.source)

    def test_missing_wrong_source_or_unverified_effects_refuse_complete_register(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            collection = root/'results'
            collection.mkdir()
            for case in gate.CASES:
                gate.dump(collection/(case+'.json'),self.receipt(case))
            gate.register(collection,self.source,root/'register.json')
            manifest = gate.read(root/'register.json')
            self.assertEqual(set(manifest['receipts_sha256']),set(gate.CASES))
            for case in gate.CASES:
                self.assertEqual(manifest['receipts_sha256'][case],gate.checksum(collection/(case+'.json')))
            bad = collection/'SS-04.json'
            bad.unlink()
            with self.assertRaisesRegex(ValueError,'seven'):
                gate.register(collection,self.source,root/'missing.json')
            for field,value in [('source','f'*40),('effects',{'licensed_uses':34}),('observations_sha256',['4'*64])]:
                modified = self.receipt('SS-04')
                modified[field] = value
                bad.write_text(json.dumps(modified))
                with self.subTest(field=field),self.assertRaises(ValueError):
                    gate.register(collection,self.source,root/'invalid.json')

    def test_private_unknown_nested_fields_noninteger_values_and_extra_files_refuse(self):
        case = 'SS-01'
        for field in ('root','native_checkpoint','effects','resources'):
            receipt = self.receipt(case)
            target = receipt if field=='root' else receipt[field]
            target['synthetic_fixture_private_text'] = 'never-package-arbitrary-text'
            with self.subTest(field=field),self.assertRaises(ValueError):
                gate.validate(receipt,self.source,case)
        for value in (True,'129',130):
            receipt = self.receipt(case)
            receipt['effects']['native_concurrent_jobs'] = value
            with self.assertRaises(ValueError):
                gate.validate(receipt,self.source,case)
        with TemporaryDirectory() as temp:
            root=Path(temp)
            for case in gate.CASES:
                gate.dump(root/(case+'.json'),self.receipt(case))
            (root/'arbitrary.txt').write_text('fixture')
            with self.assertRaises(ValueError):
                gate.register(root,self.source,root.parent/'invalid.json')

    def test_duplicate_json_and_symlinked_artifacts_refused(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            collection=root/'entries'
            collection.mkdir()
            for case in gate.CASES:
                gate.dump(collection/(case+'.json'),self.receipt(case))
            final=collection/'SS-07.json'
            final.rename(root/'other')
            final.symlink_to(root/'other')
            with self.assertRaisesRegex(ValueError,'regular'):
                gate.register(collection,self.source,root/'invalid.json')
            (root/'duplicate').write_text('{"source":"one","source":"two"}')
            with self.assertRaisesRegex(ValueError,'duplicate'):
                gate.read(root/'duplicate')
