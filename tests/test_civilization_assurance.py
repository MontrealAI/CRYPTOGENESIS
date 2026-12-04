"""Defensive acceptance fixtures for purpose-limited campaign roles and independently pinned replay."""

from base64 import b64decode, b64encode
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from cryptogenesis import codec, ledger, wallet
from qualification import civilization_assurance as roles
from qualification.unified_network import StandardCrypto


CHAIN = codec.digest('civilization-test-genesis', 'valueless')
SPEC = codec.digest('civilization-test-acceptance', 'fixed')
TERMS = {'sponsor':'sponsor-0', 'worker':'worker-0', 'reviewer':'reviewer-0', 'arbiter':'arbiter',
         'amount':4500, 'expires':70, 'spec':SPEC, 'local_verdict_class':'technical correctness'}


def body(actor, action, data, *, nonce=0):
    return {'protocol':ledger.PROTOCOL, 'chain_id':CHAIN, 'kind':'compute', 'actor':actor, 'nonce':nonce,
            'valid_until':10, 'policy_version':1, 'payload':{'action':action, 'input':data, 'fee':5}}


def scope(root, actor):
    folder = root / actor
    folder.mkdir(mode=0o700)
    keys = wallet.new_keys(StandardCrypto(), ledger.PQ_ONLY_ALGORITHMS)
    wallet.write_json(folder/'keyring.json', {alg:{'algorithm':alg,'private_pem':k.private_pem.decode('ascii'),
                                                   'public_key':k.public_key} for alg,k in keys.items()})
    roles.install_scope(root, actor, chain_id=CHAIN, jobs={'origin':TERMS}, asset_contract=3, customer_id=9,
                        maximum_purchase_units=3250, maximum_successor_units=3200, maximum_fee=40,
                        contract_sha256='a'*64, population_commitment='b'*64, stage_populations={k:'3'*64 for k in roles.STAGES},
                        transfers=[{'to':'reviewer-0','amount':120}] if actor == 'sponsor-0' else [])
    return {name: key.public_key for name, key in keys.items()}


def evaluation(**changes):
    return {'schema':roles.DECISION, 'stage':'FC-I', 'reviewer_address':'reviewer-0', 'contract_sha256':'a'*64,
            'population_commitment':'b'*64, 'funding_checkpoint_sha256':'c'*64, 'instrument_sha256':'d'*64,
            'parent_sha256':None, 'delivery_sha256':'e'*64, 'evaluation_sha256':'f'*64,
            'stage_population_sha256':'3'*64, 'correctness':True, 'complete_resource_usage':{}, 'comparison':{},
            'matched_references':[], 'authority_scope':'simulated native reviewer', 'decision':'GO', 'eligible':True, **changes}


@skipUnless(shutil.which('unshare') and shutil.which('bwrap'), 'separate Linux namespaces required')
class NativeRoleAuthority(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def test_separate_native_role_and_idempotent_restart(self):
        keys=scope(self.root, 'sponsor-0')
        terms={k:v for k,v in TERMS.items() if k not in ('sponsor','local_verdict_class')}
        action=body('sponsor-0','job_commission',{'job':'origin', **terms})
        signatures=roles.sign(self.root, 'sponsor-0', action)
        self.assertEqual(set(signatures), roles.SUITES)
        backend=StandardCrypto()
        self.assertTrue(all(backend.verify(k, keys[k], signatures[k], ledger.tx_message(action)) for k in keys))
        self.assertEqual(roles.sign(self.root, 'sponsor-0', action), signatures)
        record=wallet.read_json(self.root/'sponsor-0/journal/00000000.json')
        self.assertEqual(record['statement']['administrators'], 1)
        self.assertEqual(record['statement']['process']['network_interfaces'], ['lo'])
        self.assertTrue(all(backend.verify(k, keys[k], record['receipt_signatures'][k],
                              roles.DOMAIN + codec.canonical(record['statement'])) for k in keys))
        with self.assertRaisesRegex(ValueError, 'different instruction'):
            roles.sign(self.root, 'sponsor-0', {**action, 'valid_until':11})
        with self.assertRaisesRegex(ValueError, 'frozen escrow'):
            roles.sign(self.root, 'sponsor-0', body('sponsor-0','job_commission',{'job':'origin', **terms, 'amount':4501}))

    def test_different_role_and_frozen_recipient(self):
        scope(self.root, 'worker-0'); scope(self.root, 'sponsor-0')
        action=body('reviewer-0','job_review',{'job':'origin','spec':SPEC})
        with self.assertRaisesRegex(ValueError,'different native signer'):
            roles.sign(self.root, 'worker-0', action)
        action['actor']='worker-0'
        with self.assertRaisesRegex(ValueError,'enrolled duties'):
            roles.sign(self.root, 'worker-0', action)
        tx={**body('sponsor-0','',{}), 'kind':'transfer', 'payload':{'to':'reviewer-0','amount':120,'fee':2}}
        roles.sign(self.root, 'sponsor-0', tx)
        with self.assertRaisesRegex(ValueError,'already authorized'):
            roles.sign(self.root, 'sponsor-0', {**tx,'nonce':1})
        with self.assertRaisesRegex(ValueError,'outside the recipient'):
            roles.sign(self.root, 'sponsor-0', {**tx,'nonce':1,'payload':{**tx['payload'],'to':'collector'}})
        self.assertEqual(len(list((self.root/'sponsor-0/journal').glob('*.json'))), 1)

    def test_review_requires_matching_predeposited_native_and_complete_evaluation(self):
        scope(self.root, 'reviewer-0')
        inputs={'job':'origin','spec':SPEC,'approve':True,'verdict':SPEC,'evidence':SPEC}
        tx=body('reviewer-0','job_review',inputs); decision=evaluation()
        approval={'binding':decision,'native_input':inputs}
        with self.assertRaises(ValueError):
            roles.sign(self.root,'reviewer-0',tx,approval=approval)
        roles.approve_review(self.root, 'reviewer-0', decision, inputs)
        for replacement in (evaluation(reviewer_address='worker-0'), evaluation(stage='FC-S'), evaluation(delivery_sha256='1'*64), evaluation(eligible=False)):
            with self.assertRaises(ValueError):
                roles.sign(self.root, 'reviewer-0', tx, approval={**approval,'binding':replacement})
        roles.sign(self.root, 'reviewer-0', tx, approval=approval)
        note=wallet.read_json(self.root/'reviewer-0/journal/00000000.json')['statement']
        self.assertEqual(note['evaluation_receipt_sha256'],roles.fingerprint(decision))
        with self.assertRaisesRegex(ValueError,'previously frozen'):
            roles.approve_review(self.root,'reviewer-0',evaluation(evaluation_sha256='1'*64),inputs)

    def test_no_arbitrary_customer_or_common_role(self):
        scope(self.root,'sponsor-2')
        order={'contract':3,'buyer':9,'amount':3250}
        tx=body('sponsor-2','omega_buy_licence',order)
        with self.assertRaises(ValueError): roles.sign(self.root,'sponsor-2',tx)
        roles.approve_asset_intent(self.root,'sponsor-2',tx['payload'])
        roles.sign(self.root,'sponsor-2',tx)
        with self.assertRaisesRegex(ValueError,'price'):
            roles.sign(self.root,'sponsor-2',body('sponsor-2','omega_buy_licence',{**order,'amount':3251},nonce=1))
        with self.assertRaisesRegex(ValueError,'operating right'):
            roles.approve_asset_intent(self.root,'sponsor-2',body('sponsor-2','invoke',{'contract':3,'value':0,'call':{'operation':1,'args':[1,0,0]}})['payload'])
        bad=deepcopy(TERMS);bad['worker']=bad['reviewer']
        with self.assertRaisesRegex(ValueError,'distinct enrolled'):
            roles._job_terms(bad)

    @skipUnless(find_spec("wasmtime") is not None, "the qualified native Compute dependency is required")
    def test_register_authentic_native_template_and_reject_different_bytecode(self):
        from qualification.frontier_capture_campaign import Trial
        from sovereign_compute import omega_assets, omega_protocol
        trial = Trial(self.root / "native", sponsor_bound=True)
        actor = "worker-0"
        folder = self.root / actor
        keys = trial.keys[actor]
        wallet.write_json(folder / "keyring.json", {k: {"algorithm": k, "private_pem": v.private_pem.decode("ascii"),
                                                       "public_key": v.public_key} for k,v in keys.items()})
        document = {"schema":omega_assets.SCHEMA,"type":"integration-test","version":"v1","implementation":SPEC,"rights":SPEC}
        proposal = omega_assets.prepare(trial.chain,actor,"register",1,{"description":document})["proposal"]
        payload = proposal["payload"]; encoded = payload["input"]["module"]
        self.assertEqual(omega_protocol.descriptor(encoded), omega_assets.metadata_commitment(document))
        roles.install_scope(self.root,actor,chain_id=trial.chain.chain_id,jobs={"origin":TERMS},asset_contract=1,
            customer_id=trial.chain.state["accounts"]["sponsor-2"]["compute_id"],maximum_purchase_units=10,
            maximum_successor_units=5,maximum_fee=payload["fee"],contract_sha256="a"*64,population_commitment="b"*64)
        altered = deepcopy(payload)
        code = bytearray(b64decode(encoded)); code[40] ^= 1
        altered["input"]["module"] = b64encode(code).decode("ascii")
        with self.assertRaisesRegex(ValueError, "recognized native asset template"):
            roles.approve_asset_intent(self.root,actor,altered)
        roles.approve_asset_intent(self.root,actor,payload)
        intent = trial.chain.transaction("compute",actor,payload,valid_for=1)
        signatures = roles.sign(self.root,actor,intent)
        trial.committee.include(ledger.envelope(intent,signatures))
        self.assertEqual(trial.chain.state["compute"]["contracts"]["1"]["module"],encoded)

    def test_reserved_scientific_lead_and_eligible_native_reviewer_are_not_interchangeable(self):
        from qualification import civilization_assurance_amendment as change
        from qualification import institution_fixture
        from sovereign_compute import omega_capital
        _,_,keys,genesis=institution_fixture.material()
        chain=codec.digest('genesis',genesis); wallet.write_json(self.root/'genesis.json',genesis)
        purchase='6'*64
        original={**TERMS,'sponsor':'worker-0','worker':'worker-1','reviewer':'reviewer-1','local_verdict_class':'successor benefit','amount':3200}
        revised={**original,'reviewer':'reviewer-3'}
        amendment={'schema':change.SCHEMA,'purchase':purchase,'original_terms_sha256':roles.fingerprint(original),'revised_terms_sha256':roles.fingerprint(revised),
                   'original_refusal_sha256':'8'*64,'contract_sha256':'a'*64,'population_commitment':'b'*64,'stage_population_sha256':'3'*64,
                   'technical_reviewer':'reviewer-1','native_reviewer':'reviewer-3','reason':'Native reserve reviewer is excluded from this economic settlement.',
                   'approved_utc':'2026-12-03T22:00:00Z'}
        for name in ('reviewer-1','reviewer-3'):
            wallet.write_json(self.root/name/'keyring.json',{k:{'algorithm':k,'private_pem':v.private_pem.decode('ascii'),'public_key':v.public_key} for k,v in keys[name].items()})
            roles.install_scope(self.root,name,chain_id=chain,jobs={'origin':TERMS},asset_contract=1,customer_id=2,maximum_purchase_units=12000,
                                maximum_successor_units=3200,maximum_fee=1252,contract_sha256='a'*64,population_commitment='b'*64,
                                stage_populations={k:'3'*64 for k in roles.STAGES})
            with self.assertRaisesRegex(ValueError,'only the native reviewer'):
                roles.add_successor_amendment(self.root,name,purchase,original,{**revised,'amount':3201},amendment)
            roles.add_successor_amendment(self.root,name,purchase,original,revised,amendment)
            self.assertEqual(wallet.read_json(self.root/name/'approved/successor.json')['terms'],original)
        note=evaluation(stage='FC-S',reviewer_address='reviewer-1',parent_sha256='1'*64,decision='NO-GO',eligible=False)
        inputs={'job':omega_capital.job_id(purchase),'spec':SPEC,'evidence':SPEC,'verdict':SPEC,'approve':False};approval={'binding':note,'native_input':inputs}
        tx={**body('reviewer-3','job_review',inputs),'chain_id':chain};pin=roles.fingerprint(amendment)
        with self.assertRaises(ValueError):roles.approve_review(self.root,'reviewer-3',note,inputs)
        with self.assertRaises(ValueError):roles.sign(self.root,'reviewer-1',{**tx,'actor':'reviewer-1'},approval=approval)
        change.approve_technical(self.root,'reviewer-1',note,inputs,amendment_sha256=pin)
        signed=roles.sign_technical_decision(self.root,'reviewer-1',note,inputs,amendment_sha256=pin)
        self.assertFalse(signed['statement']['economic_authority'])
        with self.assertRaisesRegex(ValueError,'scientific authorization'):
            change.receive_scientific(self.root,'reviewer-3',{**note,'evaluation_sha256':'2'*64},inputs,signed)
        change.receive_scientific(self.root,'reviewer-3',note,inputs,signed)
        roles.approve_review(self.root,'reviewer-3',note,inputs)
        signatures=roles.sign(self.root,'reviewer-3',tx,approval=approval);backend=StandardCrypto()
        for alg in roles.SUITES:
            self.assertTrue(backend.verify(alg,keys['reviewer-3'][alg].public_key,signatures[alg],ledger.tx_message(tx)))
            self.assertFalse(backend.verify(alg,keys['reviewer-1'][alg].public_key,signed['signatures'][alg],ledger.tx_message(tx)))
