"""Check the public release tree, historical source exception and bilingual capacity routes."""
from hashlib import sha256
from io import BytesIO
from json import loads
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import stage_public_explorer as publication
from qualification.testnet_release_roster import JOBS
from verify_worldwide_docs import checked_input
from verify_explorer_snapshot import FEATURED_SOURCE


class StellarExplorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = publication.expected(ROOT)

    def test_retired_room_remains_read_only_and_bound_to_the_fifth_payment(self):
        for home, lang, notice in [('index.html', 'en', 'Read only'), ('fr.html', 'fr', 'Lecture seule')]:
            page = self.files[home].decode()
            self.assertEqual(page.count('id="test-room"'), 1)
            self.assertIn('href="#test-room"', page)
            card = page.split('id="test-room"', 1)[1].split('</section>', 1)[0]
            self.assertIn(notice, card)
            self.assertIn('Community TESTnet' if lang == 'en' else 'Réseau TEST communautaire', card)
            self.assertIn('Live participation is paused' if lang == 'en' else
                          'La participation en direct est suspendue', card)
            for value in ['100', '7 + 9', '84']:
                self.assertIn(f'<dd>{value}</dd>', card)
            self.assertLess(page.index('id="test-room"'), page.index('id="get-started"'))
            self.assertNotIn('wallet.html', card)
            self.assertNotIn('<script', card)
            origin = f'https://sovereign-room.montrealai.chatgpt.site/?{lang}#'
            anchor = 'de26b7c66b902a963454ce3c52a9e0f5dfd4debaa57a2829bc28e322209221a8'
            self.assertIn(origin + 'room/' + anchor + '"', card)
            self.assertIn(origin + 'receipt/' + anchor +
                          '/bafkreihbr2knjdmplkm4pp75wv7jmjweci4hshs5pob4ds66faejsgieai/'
                          'e05659c9eb12283feaf7d7e07f50d73a1016c581c62ecf67898114329e0d864c"', card)
            self.assertIn(f'href="continuity/{home}"', page)

    def test_distinct_inactive_testnet_status_and_language_routes(self):
        for home, alternate, lang, notice, warning, archive in [
                ('index.html', 'fr.html', 'fr', 'Public participation on hold',
                 'Do not submit again.', 'Archived TEST room'),
                ('fr.html', 'index.html', 'en', 'Participation publique suspendue',
                 'Ne répétez pas la demande.', 'Salle TEST archivée')]:
            page = self.files[home].decode()
            self.assertIn(f'href="#test-room">{archive}</a>', page)
            for anchor in ('light-testnet', 'constitutional-testnet'):
                self.assertEqual(page.count(f'id="{anchor}"'), 1)
                self.assertIn(f'href="#{anchor}"', page)
                card = page.split(f'id="{anchor}"', 1)[1].split('</section>', 1)[0]
                self.assertIn(f'href="{alternate}#{anchor}" lang="{lang}" hreflang="{lang}"', card)
                self.assertIn('Community TEST 00001', card)
                if anchor == 'light-testnet':
                    for value in ('LIGHT TESTNET', notice, warning):
                        self.assertIn(value, card)
                for value in ('sovereign-room.', 'wallet.html', '<script', '<form', 'button primary', 'edition-entry'):
                    self.assertNotIn(value, card)

    def test_constitutional_testnet_branding_is_separate_and_not_live(self):
        for home, status, label in [
                ('index.html', 'Private TEST-Y · Public participation closed', 'Follow qualification'),
                ('fr.html', 'TEST-Y privé · Participation publique fermée', 'Suivre la qualification')]:
            page = self.files[home].decode()
            self.assertEqual(page.count('id="constitutional-testnet"'), 1)
            self.assertIn('href="#constitutional-testnet"', page)
            card = page.split('id="constitutional-testnet"', 1)[1].split('</section>', 1)[0]
            self.assertIn('SOVEREIGN Ω v8.8.8 — CONSTITUTIONAL TESTNET', card)
            self.assertIn(status, card)
            self.assertIn(f'href="test-y/{home}"', card)
            self.assertIn(label, card)
            self.assertIn('Qualification is non-negotiable.' if home == 'index.html' else
                          'La qualification est non négociable.', card)
            self.assertIn('SOVEREIGN Ω NODE ∞', card)
            self.assertIn('SOVEREIGN Ω WALLET ∞', card)
            self.assertIn('Beyond Quantum Resistance. Toward Superintelligent Cryptographic Resilience.'
                          if home == 'index.html' else
                          'Au-delà de la résistance quantique. Vers une résilience cryptographique superintelligente.',
                          card)
            self.assertIn('One Genesis. Infinite Evolution.' if home == 'index.html' else
                          'Une Genèse. Une évolution infinie.', card)
            self.assertIn('v3.3.3', card)
            self.assertIn('Community TEST 00001', card)
            self.assertNotIn('wallet.html', card)
            self.assertNotIn('button primary', card)
            self.assertNotIn('<script', card)
            self.assertEqual(page.count('id="test-room"'), 1)

    def test_test_y_checkpoint_is_closed_exact_and_reproducible(self):
        y = publication.test_y_portal
        section = {k[7:]: v for k, v in self.files.items() if k.startswith('test-y/')}
        net = loads(section['network.json'])
        self.assertEqual(net['mode'], 'snapshot')
        self.assertEqual(net['freshness'], 'unknown')
        self.assertIs(net['public_admission'], False)
        for key in ('submission_endpoints', 'peer_endpoints', 'permissions'):
            self.assertEqual(net[key], [])
        self.assertEqual(net['supply_atoms'], str(10**18))
        self.assertEqual(net['height'], 15)
        gate = loads(section['transition.json'])
        self.assertEqual(net['transition'], {'status': 'HOLD', 'report': 'transition.json',
                         'sha256': sha256(section['transition.json']).hexdigest()})
        self.assertEqual(gate['status'], 'HOLD')
        self.assertEqual(gate['reason'], 'NO_ADMITTED_TRANSITION')
        self.assertEqual(gate['permissions'], [])
        self.assertEqual(gate['genesis_sha256'], net['genesis_sha256'])
        self.assertEqual(gate['build_sha256'], net['profile_sha256'])
        self.assertEqual(gate['head']['tip'], net['receipts'][-1]['block'])
        self.assertEqual(gate['head']['state_root'], net['receipts'][-1]['state_root'])
        self.assertEqual(gate['witness_sha256'], net['receipts'][-1]['witness_sha256'])
        self.assertEqual(gate['supply_atoms'], net['supply_atoms'])
        self.assertEqual(len(gate['rejected_kind_tags']), 37)
        self.assertEqual(gate['mandate']['budget_atoms'], 0)
        self.assertIs(gate['shape_only']['unsigned_accepted'], False)
        self.assertEqual(len(net['receipts']), 15)
        self.assertEqual(net['receipts'][-1]['id'],
                         'd43b97d82079469e4434f9414f0add0323fc5a53cf5c617be0abbbccb265899a')
        self.assertEqual([(r['amount'], r['fee']) for r in net['receipts'][12:]],
                         [(250, 9), (700, 9), (888, 9)])
        self.assertEqual(set(net['downloads']), {y.HISTORY, y.OBSERVER, y.NODE, y.WALLET, y.LOCAL})
        for name, record in net['downloads'].items():
            self.assertEqual(record['sha256'], sha256(section[name]).hexdigest())
            self.assertEqual(record['bytes'], len(section[name]))
        with ZipFile(BytesIO(section[y.HISTORY])) as z:
            self.assertEqual(z.namelist(), list(y.RECORDS))
            self.assertEqual(len(z.namelist()), 31)
            self.assertEqual(sha256(z.read('genesis.json')).hexdigest(), y.GENESIS)
        with ZipFile(BytesIO(section[y.LOCAL])) as z:
            self.assertEqual(z.namelist(), ['WALLET-TEST-Y.html', y.HISTORY, 'README.md'])
            self.assertEqual(z.read(y.HISTORY), section[y.HISTORY])
            html = z.read('WALLET-TEST-Y.html').decode()
            from test_y_wallet import csp
            for tag in ('script', 'style'):
                raw, = re.findall(f'<{tag}>(.*?)</{tag}>', html, re.S)
                self.assertIn(f'{tag}-src {csp(raw)};', html)
            self.assertIn("connect-src 'none'", html)
            self.assertIn(y.GENESIS, html)
            self.assertNotIn('<script src=', html)
        with ZipFile(BytesIO(section[y.OBSERVER])) as z:
            self.assertEqual(z.namelist(), list(y.TOOLS))
        for route in ('index.html', 'fr.html'):
            self.assertIn(('href="test-y/' + route + '"').encode(), self.files[route])
            self.assertIn(y.GENESIS.encode(), section[route])
            self.assertIn(b'href="transition.json"', section[route])
            self.assertIn(b'id="recovery"', section[route])
            self.assertNotIn(b'<form', section[route])
            for receipt in net['receipts']:
                self.assertIn(receipt['id'].encode(), section[route])
        def changed(root, path):
            raw = publication.read_file(root, path)
            return raw + b' ' if path == y.SOURCE + 'ledger/witness-14' else raw
        with self.assertRaisesRegex(ValueError, 'changed TEST-Y history'):
            y.publish(ROOT, changed)

    def test_bilingual_routes_match_the_registered_source_and_freeze(self):
        publication.verify_links(self.files)
        edition = publication.public_edition
        record = loads(self.files[f'ecosystem/{edition.REGISTRY}'])
        projected_files = {f'ecosystem/{name}' for name in edition.assets(record)}
        self.assertEqual(set(self.files), publication.STATIC_PUBLIC_FILES | projected_files)
        for name, lang in publication.PORTALS.items():
            self.assertIn(f'href="stellar/model-{lang}.html"'.encode(), self.files[name])
        for lang in ('en', 'fr'):
            page = self.files[f'stellar/model-{lang}.html']
            for target in ['scenarios.json', '#prospective-criteria', f'criteria-{lang}.md']:
                self.assertIn(f'href="{target}"'.encode(), page)
            self.assertNotIn(b'../../qualification/', page)
        self.assertEqual(self.files['worldwide-operator-kit.zip'], (ROOT/'explorer/worldwide-operator-kit.zip').read_bytes())

    def test_film_collection_is_exact_and_discoverable(self):
        f = publication.film_editions
        pins = loads(self.files['film/manifest.json'])['files']
        self.assertEqual(len(pins), 19)
        web = loads(self.files['film/web-manifest.json'])
        self.assertEqual(set(web['files']), set(f.MEDIA))
        for name, record in web['files'].items():
            data = self.files['film/' + name]
            self.assertEqual((len(data), sha256(data).hexdigest()), (record['bytes'], record['sha256']))
        for lang in ('en', 'fr'):
            page = self.files['film/' + f.route(lang)].decode()
            for name in pins:
                self.assertIn(f'href="{f.ASSET}{name}"', page)
            self.assertIn(f'../film/{f.route(lang)}'.encode(), self.files['constitution/' + f.route(lang)])
        def changed(root,path):
            raw = publication.read_file(root,path)
            return raw + b" " if path.endswith('.part-00') else raw
        with self.assertRaisesRegex(ValueError, 'Playback part differs'):
            f.publish(ROOT, changed)

    def test_encyclopedia_review_edition_is_exact_and_discoverable(self):
        edition = publication.encyclopedia_editions
        prefix = "encyclopedia/"
        raw = self.files[prefix + edition.READER]
        self.assertEqual((len(raw), sha256(raw).hexdigest()), edition.PINS[edition.READER])
        manifest = loads(self.files[prefix + edition.MANIFEST])
        self.assertEqual({r["name"]:(r["bytes"],r["sha256"]) for r in manifest["assets"]}, edition.PINS)
        for lang in ("en", "fr"):
            page = self.files[prefix + "audited-" + lang + ".html"].decode()
            self.assertIn(f'href="{edition.READER}#{lang}/home"', page)
            self.assertIn(f'lang="{lang}"', page)
            self.assertIn(f'src="cover-{lang}.jpg"', page)
            self.assertIn(f'href="{edition.RELEASE}"', page)
            for name in edition.PINS:
                self.assertIn(f'href="{edition.DOWNLOAD}{name}"', page)
            library = publication.public_gateway.ROUTES[lang]["library"]
            self.assertIn(f'href="../encyclopedia/{edition.route(lang)}"'.encode(), self.files["ecosystem/" + library])
        def changed(root, path):
            raw = publication.read_file(root, path)
            return raw + b" " if path.endswith("reader-part-00") else raw
        with self.assertRaisesRegex(ValueError, "Encyclopedia bytes differ"):
            edition.publish(ROOT, changed)

    def test_committee_public_milestone_is_exact_bilingual_and_bounded(self):
        m = publication.committee_milestone
        d = loads(self.files['governance/committee-evidence.json'])
        self.assertEqual(d, m.AGGREGATE)
        self.assertEqual(d['synthetic_registry']['records'], 1000000)
        self.assertEqual(d['synthetic_registry']['operator_labels'], 100000)
        self.assertFalse(d['synthetic_registry']['real_enrolled_population'])
        self.assertEqual(d['proof_encoding']['dictionary_bytes'], [123987,362496,703007])
        self.assertEqual(d['peer_fixture']['local_processes'], 20)
        self.assertEqual(d['peer_fixture']['quorum'], 14)
        self.assertEqual(d['peer_fixture']['stopped_processes'], 6)
        self.assertEqual(d['threshold_fixture']['temporarily_responsive'], 13)
        self.assertEqual(d['threshold_fixture']['restored_responsive'], 14)
        self.assertTrue(d['threshold_fixture']['same_process_resumed'])
        self.assertTrue(d['threshold_fixture']['original_payment_settled_exactly_once'])
        self.assertEqual(d['threshold_fixture']['all_signature_components_checked'], 990)
        self.assertEqual(d['threshold_fixture']['altered_signatures_refused'], 990)
        self.assertTrue(d['view_change_fixture']['initial_proposer_stopped'])
        self.assertEqual(d['view_change_fixture']['signed_timeout_quorum'], 14)
        self.assertEqual(d['view_change_fixture']['native_round'], 1)
        self.assertEqual(d['view_change_fixture']['all_signature_components_checked'], 902)
        self.assertEqual(d['view_change_fixture']['altered_signatures_refused'], 902)
        self.assertEqual(d['view_change_fixture']['lossless_carrier_bytes'], 1188702)
        f = d['framed_view_change_fixture']
        self.assertEqual((f['local_processes'], f['quorum'], f['stopped_processes']), (32,22,10))
        self.assertEqual(f['all_signature_components_checked'], 1282)
        self.assertEqual(f['altered_signatures_refused'], 1282)
        self.assertTrue(f['legacy_native_codec_refused'])
        self.assertFalse(f['native_v1_oversized_message_admitted'])
        self.assertEqual(f['framed_components'], 8)
        self.assertTrue(f['signer_free_http_reconstruction'])
        rejoin = f['same_origin_rejoin']
        self.assertEqual(rejoin['actual_framed_peer_sync'], 10)
        self.assertEqual(rejoin['final_native_stores'], 32)
        self.assertEqual(rejoin['original_seals_unchanged'], 22)
        self.assertTrue(rejoin['duplicate_payment_refused'])
        f49 = d['fortynine_fixture']
        self.assertEqual((f49['local_processes'],f49['quorum'],f49['stopped_processes']), (49,33,16))
        self.assertEqual(f49['all_signature_components_checked'], 1808)
        self.assertEqual(f49['altered_signatures_refused'], 1808)
        self.assertEqual(f49['actual_channel_packet_count'], 101)
        r49 = f49['same_origin_rejoin']
        self.assertEqual((r49['cold_reopened_H66'],r49['cold_reopened_H65'],r49['actual_framed_peer_sync'],r49['final_native_stores'],r49['original_seals_unchanged']), (33,16,16,49,33))
        self.assertTrue(r49['duplicate_payment_refused'])
        self.assertEqual(r49['new_round_journals_controller_observed'],0)
        self.assertFalse(f49['independent_operators'])
        self.assertFalse(f49['native_v1_oversized_message_admitted'])
        self.assertFalse(d['packet_transport_research']['shared_cache_deployed'])
        cache = d['packet_transport_research']['actual_shared_cache_fixture']
        self.assertTrue(cache['distinct_origin_unmatched_comparison'])
        self.assertEqual((cache['local_processes'],cache['native_quorum'],cache['actual_final_stores']), (49,33,33))
        self.assertEqual((cache['prior_distinct_packet_response_body_bytes'],cache['candidate_packet_response_body_bytes'],cache['shared_hits']), (2931104044,152464101,101149))
        self.assertEqual(cache['all_signature_components_checked'],1810)
        self.assertEqual(cache['altered_signatures_refused'],1810)
        memory = d['packet_transport_research']['cache_retention_research']
        self.assertTrue(memory['intern_only_transfer_identical'])
        self.assertFalse(memory['total_process_memory_measured'])
        self.assertEqual(memory['baseline_peak_unique_raw_bytes'],2*memory['interned_peak_unique_raw_bytes'])
        self.assertEqual(memory['reclamation_churn_transfer_increase_percent_hundredths'],8462)
        self.assertEqual(d['restart_fixture']['certified_active_rosters'], [4,7,32])
        self.assertEqual(d['restart_fixture']['local_processes'], 32)
        self.assertEqual(d['restart_fixture']['quorum'], 22)
        self.assertEqual(d['restart_fixture']['all_signature_components_checked'], 1236)
        self.assertEqual(d['restart_fixture']['altered_signatures_refused'], 1236)
        self.assertTrue(d['restart_fixture']['all_processes_stopped_before_voting'])
        self.assertTrue(d['restart_fixture']['duplicate_intent_refused'])
        self.assertEqual(d['binary_signature_carrier']['lossless_carrier_bytes'], 1392278)
        self.assertEqual(d['binary_signature_carrier']['savings_bytes'], 462846)
        self.assertFalse(d['binary_signature_carrier']['deployed_native_wire_changed'])
        self.assertFalse(d['binary_signature_carrier']['oversized_native_seal_qualified'])
        self.assertEqual(d['full_operational_cases_hold'], 163)
        for field in ('independent_field_custody','live_network','real_SOV','production_qualified'):
            self.assertFalse(d[field])
        for lang,home,other in [('en','index.html','fr'),('fr','fr.html','en')]:
            route=m.route(lang)
            page=self.files['governance/'+route].decode()
            for evidence in (m.REGISTRY,m.PROOFS,m.PEERS,m.EVIDENCE,m.RESTART,m.CARRIER,m.VIEWCHANGE,m.FRAMED,m.REJOIN,m.FORTYNINE,m.FORTYNINE_REJOIN,m.DELTA,m.SHARED,m.SHARED_ACTUAL,m.CACHE_RETENTION):
                self.assertIn(evidence,page)
            self.assertIn('COMMITTEE Ω',page)
            self.assertIn('13 / 20',page)
            self.assertIn('14 / 20',page)
            self.assertIn('id="restart"',page)
            self.assertIn('id="framed"',page)
            self.assertIn('id="fortynine"',page)
            self.assertIn('24.95%' if lang=='en' else '24,95 %',page)
            self.assertIn(f'href="{m.route(other)}"',page)
            self.assertIn(f'lang="{lang}"',page)
            self.assertNotIn('<script',page)
            self.assertNotIn('<form',page)
            self.assertIn(f'href="{route}"'.encode(), self.files['governance/'+home])
            self.assertIn(f'governance/{route}'.encode(), self.files[home])
            self.assertIn(f'../governance/{route}'.encode(), self.files['constitution/'+home])
            library=publication.public_gateway.ROUTES[lang]['library']
            self.assertIn(f'../governance/{route}'.encode(), self.files['ecosystem/'+library])

    def test_millennium_public_milestone_is_exact_bilingual_and_bounded(self):
        m = publication.millennium_milestone
        d = loads(self.files['governance/millennium-evidence.json'])
        self.assertEqual(d, m.AGGREGATE)
        self.assertTrue(d['same_origin'])
        self.assertEqual(d['preserved_prefix'], {'first':1,'last':684})
        self.assertEqual(d['resumed_suffix'], {'first':685,'last':1953})
        self.assertEqual(d['certified_blocks'], 1953)
        self.assertEqual(d['independently_checked_balance_deltas'], 1953)
        self.assertEqual(d['modeled_annual_observations'], 1000)
        self.assertEqual(sum(r['original_checks'] for r in d['openssl_disjoint_ranges']), 27890)
        self.assertEqual(sum(r['altered_refusals'] for r in d['openssl_disjoint_ranges']), 27890)
        self.assertEqual(d['settled_claims'], {'total':83,'independent':42,'held_then_settled':41})
        self.assertEqual(d['original_receipt'], {'height':8,'amount_atoms':888,'preserved':True})
        self.assertEqual(d['conserved_TEST_tokens'], 1000000000)
        self.assertEqual(d['full_operational_cases_hold'], 163)
        self.assertFalse(d['real_SOV'])
        self.assertFalse(d['live_network'])
        for lang,home,other in [('en','index.html','fr'),('fr','fr.html','en')]:
            route=m.route(lang)
            p=self.files['governance/'+route].decode()
            self.assertIn('MILLENNIUM Ω',p)
            self.assertIn('H1–684',p)
            self.assertIn('H685–1953',p)
            self.assertIn('163',p)
            self.assertIn(m.EVIDENCE,p)
            self.assertIn('millennium-evidence.json',p)
            self.assertIn(f'href="{m.route(other)}"',p)
            self.assertIn(f'lang="{lang}"',p)
            self.assertNotIn('<form',p)
            self.assertNotIn('<script',p)
            self.assertIn(f'href="{route}"'.encode(), self.files['governance/'+home])
            self.assertIn(f'governance/{route}'.encode(), self.files[home])
            self.assertIn(f'../governance/{route}'.encode(), self.files['constitution/'+home])
            library=publication.public_gateway.ROUTES[lang]['library']
            self.assertIn(f'../governance/{route}'.encode(), self.files['ecosystem/'+library])

    def test_governance_companion_is_pinned_bilingual_and_nonoperative(self):
        g = publication.governance_companion
        published = {key.split('/',1)[1]: value for key,value in self.files.items() if key.startswith('governance/')}
        self.assertEqual(set(published), set(g.STATIC))
        self.assertEqual(sha256(published['manifest.json']).hexdigest(), g.PIN)
        roles = loads(published['roles.json'])
        self.assertEqual(len(roles['roles']), 8)
        for lang, home, other, caption, hold in [('en','index.html','fr.html','THE ART OF GOVERNANCE','163 HOLD'),
                                                 ('fr','fr.html','index.html','L’ART DE GOUVERNER','163 EN ATTENTE')]:
            text = published[home].decode()
            self.assertIn(caption, text)
            self.assertIn(hold, text)
            self.assertIn(f'href="{other}"',text)
            self.assertIn('3 318',text)
            self.assertIn('CENTURY Ω',text)
            self.assertIn('2127',text)
            self.assertNotIn('<form',text)
            self.assertNotIn('<script',text)
            for role in roles['roles']:
                self.assertIn(f'id="{role["id"]}"',text)
                self.assertIn(f'href="#{role["id"]}"',text)
            self.assertIn(f'governance/{home}'.encode(),self.files[home])
            library = publication.public_gateway.ROUTES[lang]['library']
            self.assertIn(f'../governance/{home}'.encode(),self.files['ecosystem/'+library])
        original_read = publication.read_file
        def altered(root,path):
            data=original_read(root,path)
            return data+b' ' if path.endswith('roles.json') else data
        with self.assertRaises(ValueError):
            g.publish(ROOT, altered)

    def test_encyclopedia_reconstruction_is_exact_and_discoverable(self):
        edition = publication.encyclopedia_reconstruction
        prefix = "encyclopedia/"
        raw = self.files[prefix + edition.READER]
        self.assertEqual((len(raw), sha256(raw).hexdigest()), edition.PINS[edition.READER])
        manifest = loads(self.files[prefix + edition.MANIFEST])
        self.assertEqual(manifest["w28"], {"pass": 5, "hold": 6})
        self.assertEqual(manifest["operational_cases_hold"], 163)
        self.assertEqual({r["name"]:(r["bytes"],r["sha256"]) for r in manifest["assets"]}, edition.PINS)
        for lang in ("en", "fr"):
            page = self.files[prefix + edition.route(lang)].decode()
            self.assertIn(f'href="{edition.READER}#{lang}/home"', page)
            self.assertIn(f'href="audited-{lang}.html"', page)
            for name in edition.PINS:
                self.assertIn(f'href="{edition.DOWNLOAD}{name}"', page)
        def changed(root, path):
            raw = publication.read_file(root, path)
            return raw + b" " if path.endswith("reader-part-00") else raw
        with self.assertRaisesRegex(ValueError, "Reconstruction bytes differ"):
            edition.publish(ROOT, changed)

    def test_illustrated_edition10_and_preserved_editions(self):
        edition = publication.encyclopedia_edition10
        prior = publication.encyclopedia_reconstruction
        prefix = 'encyclopedia/'
        files = {n[len(prefix):]: raw for n, raw in self.files.items() if n.startswith(prefix)}
        self.assertEqual(set(files), set(edition.roster()))
        self.assertEqual(sha256(files[edition.MANIFEST]).hexdigest(), edition.MANIFEST_PIN)
        manifest = loads(files[edition.MANIFEST])
        self.assertEqual(manifest['pages'], {'en': 422, 'fr': 447})
        self.assertEqual(len(manifest['assets']), 11)
        self.assertEqual(len(manifest['reader_parts']), 20)
        self.assertEqual(sha256(files[edition.READER]).hexdigest(), edition.READER_PIN)
        self.assertEqual(sha256(files[edition.COVER]).hexdigest(), edition.COVER_PIN)
        self.assertEqual(manifest['w28'], {'pass': 5, 'hold': 6})
        self.assertEqual(manifest['operational_cases_hold'], 163)
        self.assertEqual(manifest['controls'], 471)
        self.assertEqual(manifest['illustrations'], 42)
        for lang, other in (('en', 'fr'), ('fr', 'en')):
            page = files[prior.route(lang)].decode()
            self.assertIn(f'href="{prior.route(other)}"', page)
            self.assertIn(f'<html lang="{lang}">', page)
            self.assertIn(f'src="{edition.COVER}"', page)
            self.assertIn(f'href="{edition.READER}#{lang}/start"', page)
            self.assertIn(f'href="{edition.RELEASE}"', page)
            self.assertIn(f'href="{edition.MANIFEST}"', page)
            self.assertIn(f'href="{edition.SUMS}"', page)
            for item in manifest['assets']:
                self.assertIn(f'href="{edition.DOWNLOAD}{item["name"]}"', page)
            current, archive = page.split('id="archive"')
            self.assertNotIn(prior.DOWNLOAD, current)
            for label in ('reconstruction', 'audited'):
                self.assertIn(f'href="{label}-{lang}.html"', archive)
                self.assertIn(f'href="{label}-{other}.html"'.encode(), files[f'{label}-{lang}.html'])
            for item in prior.PINS:
                self.assertIn(f'href="{prior.DOWNLOAD}{item}"', archive)
        for item in (edition.MANIFEST, 'reader-part-00', 'reader-part-19', edition.COVER,
                     edition.SCENE, edition.CSS, 'Body.ttf', edition.SUMS):
            def changed(root, path):
                data = publication.read_file(root, path)
                return data + b' ' if path == edition.SOURCE + item else data
            with self.subTest(item=item), self.assertRaisesRegex(ValueError, 'Edition 10'):
                edition.publish(ROOT, changed)

    def test_constitution_review_editions_are_exact_and_discoverable(self):
        edition = publication.constitution_editions
        manifest = loads(self.files["constitution/manifest.json"])
        self.assertEqual(manifest["status"], "unsigned-review-no-operative-effect")
        self.assertEqual({row["name"] for row in manifest["files"]}, set(edition.PINS))
        for name, (_, size, digest) in edition.PINS.items():
            data = self.files["constitution/" + name]
            self.assertEqual(len(data), size)
            self.assertEqual(sha256(data).hexdigest(), digest)
            self.assertIn(f"{digest}  {name}".encode(), self.files["constitution/SHA256SUMS"])
        current = loads(self.files["constitution/" + edition.CURRENT_MANIFEST])
        self.assertEqual(current["revision"], "R3.18")
        self.assertEqual(current["status"], "unsigned-review-no-operative-effect")
        self.assertEqual({row["name"] for row in current["files"]}, set(edition.CURRENT_PINS))
        for name, (_, size, digest) in edition.CURRENT_PINS.items():
            data = self.files["constitution/" + name]
            self.assertEqual(len(data), size)
            self.assertEqual(sha256(data).hexdigest(), digest)
            self.assertIn(f"{digest}  {name}".encode(), self.files["constitution/SHA256SUMS"])
        collection = loads(self.files["constitution/" + edition.COLLECTION_MANIFEST])
        self.assertEqual(len(collection["files"]), 10)
        self.assertEqual({r["name"] for r in collection["files"]}, set(edition.COLLECTION_ROSTER))
        for r in collection["files"]:
            self.assertEqual((r["bytes"], r["sha256"]), edition.COLLECTION_PINS[r["name"]])
            self.assertIn(f'{r["sha256"]}  {r["name"]}'.encode(), self.files["constitution/" + edition.COLLECTION_SUMS])
            if r["name"] in edition.COLLECTION_LOCAL:
                raw = self.files["constitution/" + r["name"]]
                self.assertEqual((len(raw), sha256(raw).hexdigest()), edition.COLLECTION_PINS[r["name"]])
        for lang in ("en", "fr"):
            page = self.files["constitution/" + edition.route(lang)].decode()
            self.assertIn(f'href="{edition.COLLECTION_READER}#{lang}/home"', page)
            for r in collection["files"]:
                self.assertIn(f'href="{r["url"]}"', page)
            for name in (*edition.PINS, *edition.CURRENT_PINS):
                self.assertIn(f'href="{name}"', page)
            self.assertIn("R3.11", page)
            self.assertIn("R3.18", page)
            self.assertIn("NO OPERATIVE EFFECT" if lang == "en" else "SANS EFFET JURIDIQUE", page)
            self.assertNotIn("<script", page)
            library = publication.public_gateway.ROUTES[lang]["library"]
            self.assertIn(f'href="../constitution/{edition.route(lang)}"'.encode(), self.files["ecosystem/" + library])
        def altered(root, path):
            data = publication.read_file(root, path)
            if path == edition.SOURCE + "illustrated-html/part-00":
                return bytes([data[0] ^ 1]) + data[1:]
            return data
        with self.assertRaisesRegex(ValueError, "part differs"):
            edition.originals(ROOT, altered)

    def test_bilingual_build_routes_are_pinned_and_have_scope(self):
        repo = 'https://github.com/MontrealAI/CRYPTOGENESIS'
        release = f'{repo}/blob/{FEATURED_SOURCE}/docs/'
        for name, lang in (('index.html', 'EN'), ('fr.html', 'FR')):
            page = self.files[name].decode('utf-8')
            self.assertIn('id="build-on-sovereign"', page)
            self.assertIn('id="ecosystem-roadmap"', page)
            self.assertIn('href="#build-on-sovereign"', page)
            for i in range(1, 9):
                self.assertEqual(page.count(f'id="build-path-{i}"'), 1)
            for family, anchor in (('START-HERE', 'quick-start'), ('START-HERE', 'assets'),
                                   ('BUILD-AND-AGENTS', 'developers'), ('BUILD-AND-AGENTS', 'agents')):
                self.assertIn(f'href="{release}{family}-{lang}.md#{anchor}"', page)
            self.assertIn(f'href="{repo}/issues/80"', page)
            self.assertIn(f'href="{release}agent-interfaces.v1.json"', page)

    def test_genesis_premier_public_library_and_release_boundary(self):
        record = loads(self.files['genesis/release.json'])
        self.assertEqual(record['release'], 'sovereign-testnet-v0.1.0-rc.14')
        self.assertEqual(record['source'], '47779d44fd86deda5e456d3c4e70a79bc44a1bb2')
        self.assertEqual(record['asset_count'], 38)
        self.assertTrue(record['prerelease'] and record['immutable'])
        self.assertEqual(record['consumer_installation_status'], 'three_platform_clean_installation_not_established_in_dated_record')
        enrolled = record['authorized_test_commissioning']
        self.assertEqual(enrolled['release'], 'sovereign-testnet-v0.1.0-rc.13')
        self.assertEqual(enrolled['source'], '8aa36391db8cadd0fc80e74527261f6de66e31f9')
        self.assertEqual(enrolled['authorization'], 'https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7486633542')
        self.assertEqual(enrolled['consumer_verification'], 'https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47760299686')
        manifest = self.files['genesis/manifesto-en.txt'].decode()
        for term in ('OUT-EXECUTE', 'OUT-SCALE', 'OUT-DEFEND', 'OUT-OPERATE', 'OUT-EVOLVE',
                     'CIVILIZATION TRANSCENDENCE Ω', 'CRYPTOGENESIS Ω', 'AUTOGENESIS Ω'):
            self.assertIn(term, manifest)
        for home, other, lang in (('index.html', 'fr.html', 'en'), ('fr.html', 'index.html', 'fr')):
            page = self.files['genesis/' + home].decode()
            self.assertIn(f'<html lang="{lang}">', page)
            self.assertIn(f'href="{other}"', page)
            self.assertIn('href="manifesto-en.txt"', page)
            self.assertIn(record['release_url'], page)
            self.assertIn('sovereign-testnet-v0.1.0-rc.13', page)
            self.assertNotIn('<script', page)
            self.assertIn('genesis/' + home, self.files[home].decode())
            self.assertIn(record['release_url'], self.files[home].decode())
            self.assertIn('TOKENOGENESIS Ω', self.files[home].decode())
            notice = ("RC.13 is the authorized controlled TEST commissioning baseline." if lang == 'en' else "La RC.13 est la version de référence autorisée pour la mise en service TEST contrôlée.")
            consumer_notice = ("RC.14 clean-machine installation verification on all three platforms is not established by this dated record." if lang == 'en' else "Cet état daté n’établit pas la vérification des installations RC.14 sur machines propres pour les trois plateformes.")
            guide = 'docs.html' if lang == 'en' else 'docs-fr.html'
            self.assertIn(consumer_notice, page)  # preserve the original dated observation
            for rendered in (page, self.files[home].decode(), self.files[guide].decode()):
                self.assertIn(notice, rendered)
                self.assertIn('48375476503', rendered)
                self.assertIn(enrolled['authorization'], rendered)
                self.assertIn(enrolled['consumer_verification'], rendered)
        self.assertEqual(set(n for n in self.files if n.startswith('genesis/')),
                         {'genesis/' + n for n in publication.GENESIS})

    def test_public_registry_connects_both_languages_and_distinct_founding_states(self):
        registry = loads(self.files['ecosystem/public-state.json'])
        test_release = registry['latest_test_release']
        self.assertEqual(test_release, loads(self.files['genesis/release.json']))
        self.assertEqual(len(test_release['assets']), test_release['asset_count'])
        for key in ('constitutional_adoption', 'financial_genesis', 'production_commissioning', 'public_opening'):
            self.assertEqual(registry[key], {'status': 'pending', 'public_receipt': None})
        founding = registry['founding_software']
        self.assertEqual(founding['status'], 'published')
        self.assertEqual(founding['release_id'], 476059085)
        release_url = f'https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/{founding["tag"]}'
        for lang, other, home in (('en', 'fr', 'index.html'), ('fr', 'en', 'fr.html')):
            for key, path in registry['routes'][lang].items():
                page = self.files['ecosystem/' + path]
                alternate = registry['routes'][other][key]
                self.assertIn(f'<html lang="{lang}">'.encode(), page)
                self.assertIn(f'href="{alternate}"'.encode(), page)
                self.assertIn(f'ecosystem/{path}'.encode(), self.files[home])
                self.assertIn(b'href="public-state.json"', page)
            status = self.files['ecosystem/' + registry['routes'][lang]['status']]
            self.assertIn(release_url.encode(), status)
            self.assertIn(founding['evidence_url'].encode(), status)
            self.assertIn(release_url.encode(), self.files[home])
        self.assertTrue(self.files['genesis/Founding_Overview.pdf'].startswith(b'%PDF-'))

    def test_stable_release_primary_navigation_and_inventory(self):
        gateway = publication.public_gateway
        software = loads(self.files['ecosystem/public-state.json'])['founding_software']
        gateway.validate_stable_inventory(software)
        self.assertEqual(len(software['assets']), 16)
        self.assertEqual({row['name'] for row in software['assets']}, gateway.stable_asset_names(software))
        self.assertEqual(sum(row['status'] == 'success' for row in software['consumer_verification']['platforms']), 4)
        url = f'{gateway.REPO}/releases/tag/{software["tag"]}'
        for lang, route in gateway.ROUTES.items():
            home = gateway.COPY[lang]['home']
            guide = 'docs.html' if lang == 'en' else 'docs-fr.html'
            status = 'ecosystem/' + route['status']
            download = 'ecosystem/' + route['downloads']
            for name in (home, guide, status, download, 'genesis/' + home, 'ecosystem/' + route['library'],
                         'ecosystem/' + route['atlas']):
                page = self.files[name].decode()
                self.assertEqual(page.count('id="stable-release"'), 1, name)
                self.assertIn(url, page)
                self.assertIn('gateway.css', page)
                self.assertIn(route['downloads'], page)
                card = page.split('id="stable-release"', 1)[1].split('</section>', 1)[0]
                native = 'native currency' if lang == 'en' else 'monnaie native'
                opening = 'financial Genesis' if lang == 'en' else 'Genèse financière'
                self.assertLess(card.index(native), card.index('TEST'), name)
                self.assertIn(opening, card, name)
                self.assertIn(route['status'] + '#genesis', card, name)
                self.assertIn(gateway.participation_guide(lang, '#sov'), card, name)
            self.assertIn(f'class="vision-entry-link" href="{download}"'.encode(), self.files[home])
            for path in (home, guide):
                self.assertRegex(self.files[path], rb'<meta name="description" content="[^"]*\bSOV\b')
            downloads = self.files[download].decode()
            base = f'{gateway.REPO}/releases/download/{software["tag"]}/'
            for row in software['assets']:
                self.assertEqual(downloads.count(f'href="{base}{row["name"]}"'), 1)
            self.assertIn('/job/148840734458', downloads)
            self.assertIn('href="consumer-macos-x64.zip"', downloads)
            self.assertNotIn('sovereign-testnet-v0.1.0-rc', downloads)
            self.assertIn('48375476503', self.files[status].decode())
            self.assertLess(self.files[status].find(b'id="stable-release"'), self.files[status].find(b'id="test"'))
            self.assertIn(f'href="{download}"'.encode(), self.files[home].split(b'</nav>', 1)[0])
            self.assertIn(b'class="gateway-history"', self.files[home])
        software['assets'].pop()
        with self.assertRaisesRegex(ValueError, 'founding software inventory'):
            gateway.validate_stable_inventory(software)

    def test_current_publication_receipt_help_and_founder_routes(self):
        from urllib.parse import unquote

        gateway = publication.public_gateway
        software = loads(self.files['ecosystem/public-state.json'])['founding_software']
        docs = ROOT / 'docs'
        publication_text = (docs / 'SOVEREIGN-PRODUCTION-PUBLICATION.md').read_text()
        session_text = (docs / 'FOUNDING-QUALIFICATION.md').read_text()
        controls = (ROOT / 'qualification/genesis_web/control.js').read_text()
        for lang, routes in gateway.ROUTES.items():
            downloads = self.files['ecosystem/' + routes['downloads']].decode()
            status = self.files['ecosystem/' + routes['status']].decode()
            section = ('repository-attested-software-distribution' if lang == 'en'
                       else 'diffusion-avec-attestation-du-dépôt')
            file = 'SOVEREIGN-PRODUCTION-PUBLICATION.md'
            self.assertIn(section, publication_text.lower().replace(' ', '-'))
            for page in (status, downloads):
                self.assertIn(f'/blob/main/docs/{file}#{section}"', unquote(page))
            self.assertIn(f'/blob/{software["source"]}/docs/{file}#{section}"', unquote(downloads))
            desktop = downloads.split('id="desktop"', 1)[1].split('id="verification"', 1)[0]
            wallet = f'WALLET-{lang.upper()}.md'
            self.assertIn(f'/blob/main/docs/{wallet}#receipt-help"', desktop)
            self.assertIn('id="receipt-help"', (docs / wallet).read_text())
            self.assertIn(f'/blob/main/docs/FOUNDING-QUALIFICATION.md#founder-{lang}"', status)
            steps = session_text.split(f'id="founder-{lang}"', 1)[1].split('### Operator procedure', 1)[0]
            if lang == 'en':
                steps = steps.split('id="founder-fr"', 1)[0]
            for label in (('GO · Verified', 'Ready to initiate Genesis', 'Download enrollment request')
                          if lang == 'en' else ('FEU VERT · Vérifié', 'Prêt à initier la Genèse',
                                               'Télécharger la demande d’inscription')):
                self.assertIn(label, steps)
                self.assertIn(label, controls)

    def test_wallet_routes_and_verification_fingerprints(self):
        gateway = publication.public_gateway
        software = loads(self.files['ecosystem/public-state.json'])['founding_software']
        assets = {row['name']: row['sha256'] for row in software['assets']}
        for lang, routes in gateway.ROUTES.items():
            download = 'ecosystem/' + routes['downloads']
            page = self.files[download].decode()
            home = gateway.COPY[lang]['home']
            docs = self.files['docs.html' if lang == 'en' else 'docs-fr.html'].decode()
            guide = (ROOT / f'docs/GENESIS-PARTICIPATION-{lang.upper()}.md').read_text()
            for topic, fragment in (('start', '#sov'), ('quick-start', '#first-test'), ('install', '#native'),
                                    ('wallet', '#browser'), ('verify', '#verify'), ('money', '#sov')):
                href = gateway.participation_guide(lang, fragment)
                self.assertIn(f'data-topic="{topic}"><a href="{href}"', docs)
                self.assertIn(f'id="{fragment[1:]}"', guide)
            self.assertIn(gateway.participation_guide(lang, '#first-test'), self.files[home].decode())
            self.assertIn(f'../{download}#verification', self.files['genesis/' + home].decode())
            for anchor in ('wallets', 'desktop', 'verification', 'platform-results'):
                self.assertEqual(page.count(f'id="{anchor}"'), 1)
            self.assertIn(f'{download}#platform-results', guide)
            self.assertIn(routes['downloads'] + '#platform-results', self.files['ecosystem/' + routes['status']].decode())
            browser = page.split('id="wallets"', 1)[1].split('id="desktop"', 1)[0]
            self.assertIn(gateway.participation_guide(lang, '#first-test'), browser)
            scope = 'from an authorized TEST operator' if lang == 'en' else 'auprès d’un opérateur TEST autorisé'
            self.assertIn(scope, browser)
            self.assertLess(browser.index(scope), browser.index('<ul class="stable-packages">'))
            homepage = self.files[home].decode()
            card = homepage.split('id="build-path-7"', 1)[1].split('</article>', 1)[0]
            current = f'href="{download}#verification"'
            historical = '/actions/runs/47760299686"'
            self.assertIn(current, card)
            self.assertIn(historical, card)
            self.assertLess(card.index(current), card.index(historical))
            for filename in gateway.stable_downloads(software)[3:]:
                self.assertIn(f'/{filename}"', browser)
                self.assertIn(f'verify-asset {software["tag"]} ./{filename} ', guide)
            verifier = 'verify-release.html' + ('#fr' if lang == 'fr' else '')
            self.assertIn(f'../{verifier}"', page)
            self.assertIn(gateway.SITE + verifier, guide)
            for name in ('SHA256SUMS', 'repository-software-manifest.json'):
                self.assertIn(assets[name], page)
                self.assertTrue(any(name in line and assets[name] in line for line in guide.splitlines()), name)
            self.assertIn('--manifest-sha256 ' + assets['repository-software-manifest.json'], guide)

    def test_current_deployment_and_validator_routes(self):
        registry = loads(self.files['ecosystem/public-state.json'])
        software = registry['founding_software']
        intel = next(row for row in software['consumer_verification']['platforms'] if row['target'] == 'macos-x64')
        for lang, routes in registry['routes'].items():
            suffix = '' if lang == 'en' else '-fr'
            center = self.files[f'worldwide{suffix}.html'].decode()
            download = 'ecosystem/' + routes['downloads']
            validator = self.files[f'validators{suffix}.html'].decode()
            status = self.files['ecosystem/' + routes['status']].decode()
            current, archive = center.split('id="test-archive"')
            self.assertIn(software['title'], current)
            self.assertNotIn('RC.13', current)
            for path in ('worldwide-operator-kit.zip', 'worldwide-operator-field-guide.pdf', 'RC.13'):
                self.assertIn(path, archive)
            self.assertIn(download + '#wallets', current)
            for page in (current, validator):
                self.assertIn(download + '#validator', page)
                self.assertIn(routes['status'] + '#genesis', page)
            section = self.files[download].decode().split('id="validator"')[1].split('<details>')[0]
            self.assertIn('sovereign-validator-linux-amd64', section)
            self.assertIn(f'/attestations/{software["publisher_attestation_id"]}"', status)
            self.assertIn(f'/runs/{intel["run_id"]}/attempts/{intel["attempt"]}"', status)
            for name in (publication.public_gateway.COPY[lang]['home'], f'docs{suffix}.html'):
                for topic in ('developers', 'agents'):
                    route = f'/blob/main/docs/BUILD-AND-AGENTS-{lang.upper()}.md#{topic}'
                    self.assertIn(route, self.files[name].decode())

    def test_participation_commands_match_the_distribution_and_each_other(self):
        software = loads(self.files['ecosystem/public-state.json'])['founding_software']
        blocks = []
        for lang in ('EN', 'FR'):
            guide = (ROOT / f'docs/GENESIS-PARTICIPATION-{lang}.md').read_text()
            shell = re.findall(r'^```sh\n(.*?)\n```$', guide, re.M | re.S)
            blocks.append(shell)
            commands = '\n'.join(shell)
            for row in software['assets']:
                if row['name'].endswith(('.whl', '.html')) or row['name'].startswith('SOVEREIGN-GENESIS-VERIFIER-'):
                    self.assertIn(f'verify-asset {software["tag"]} ./{row["name"]} ', commands)
            self.assertIn('--source ' + software['source'], commands)
            self.assertIn('--tree ' + software['tree'], commands)
            self.assertIn('--release-id ' + str(software['release_id']), commands)
            self.assertIn('cryptogenesis transfer ', commands)
            self.assertIn('cryptogenesis verify certified.jsonl ', commands)
        self.assertEqual(*blocks)

    def test_repository_guide_links_and_public_destinations(self):
        """Check inline Markdown paths and fragments without depending on a network connection."""
        from urllib.parse import unquote, urlsplit
        inventory = subprocess.check_output(['git', 'ls-files', '-z', '--', '*.md'], cwd=ROOT)
        files = [ROOT / name.decode() for name in inventory.split(b'\0') if name]
        self.assertIn(ROOT / 'README.md', files)
        documents = {}
        for path in files:
            documents[path] = re.sub(r'^```.*?^```[^\n]*', '', path.read_text(encoding='utf-8'), flags=re.M | re.S)
        anchors = {}
        for path, text in documents.items():
            anchors[path] = set(re.findall(r'<(?:a|h[1-6])\s+(?:id|name)="([^"]+)"', text))
            for title in re.findall(r'^#{1,6} +(.+?) *$', text, re.M):
                label = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', title).lower()
                label = re.sub(r'<[^>]*>', '', label)
                anchors[path].add(re.sub(r'[^\w -]', '', label).replace(' ', '-'))
        site = publication.public_gateway.SITE
        for path, text in documents.items():
            for href in re.findall(r'\]\(([^ )\n]+)\)', text):
                url = urlsplit(href)
                message = f'{path.relative_to(ROOT)} links to {href}'
                if href.startswith(site):
                    page = unquote(urlsplit(href[len(site):]).path) or 'index.html'
                    self.assertIn(page, self.files.keys(), message)
                    if url.fragment and page.endswith('.html'):
                        fragment = unquote(url.fragment)
                        edition = publication.constitution_editions
                        # The immutable illustrated reader uses its own language
                        # hash router; only its two known home routes are permitted.
                        if (page == 'constitution/' + edition.COLLECTION_READER
                                and fragment in {'en/home', 'fr/home'}):
                            self.assertEqual(sha256(self.files[page]).hexdigest(),
                                             edition.COLLECTION_PIN, message)
                        else:
                            self.assertIn(f'id="{fragment}"', self.files[page].decode(), message)
                elif not url.scheme and not url.netloc:
                    target = (path.parent / unquote(url.path)).resolve() if url.path else path
                    self.assertTrue(target.is_relative_to(ROOT) and target.exists(), message)
                    if url.fragment and target in anchors:
                        self.assertIn(unquote(url.fragment), anchors[target], message)

    def test_editorial_archive_and_bilingual_projections(self):
        edition = publication.public_edition
        raw = self.files['ecosystem/' + edition.REGISTRY]
        record = loads(raw)
        archive = record['archive']
        original = self.files['ecosystem/' + archive['name']]
        self.assertEqual(sha256(original).hexdigest(), archive['sha256'])
        public = loads(self.files['ecosystem/public-state.json'])
        self.assertEqual(public['editorial_edition']['edition'], record['edition'])
        self.assertNotIn(archive['name'], {row['name'] for row in public['founding_software']['assets']})
        with ZipFile(BytesIO(original)) as bundle:
            for name, member in edition.assets(record).items():
                if member is not None:
                    self.assertEqual(self.files['ecosystem/' + name], bundle.read(member))
        for lang, routes in publication.public_gateway.ROUTES.items():
            reader_path = edition.READERS[lang]
            library = self.files['ecosystem/' + routes['library']]
            self.assertIn(f'href="{reader_path}"'.encode(), library)
            self.assertLess(library.index(b'id="edition"'), library.index(b'id="stable-release"'))
            reader = self.files['ecosystem/' + reader_path].decode()
            for num in range(1, 4):
                self.assertIn(f'id="volume-{num}"', reader)
            self.assertIn('<th scope="col">', reader)
            self.assertIn(f'<html lang="{lang}">', reader)

    def test_editorial_archive_refuses_changed_bytes_and_stale_references(self):
        edition = publication.public_edition
        software = loads(self.files['ecosystem/public-state.json'])['founding_software']

        def altered_archive(root, name):
            raw = publication.read_file(root, name)
            return raw[:-1] + bytes([raw[-1] ^ 1]) if name.endswith('.zip') else raw

        with self.assertRaisesRegex(ValueError, 'registered size and digest'):
            edition.load(ROOT, altered_archive, software)
        self.assertTrue(software['assets'])
        software['tree'] = '0' * 40
        with self.assertRaisesRegex(ValueError, 'differs from the current release'):
            edition.load(ROOT, publication.read_file, software)

    def test_stable_consumer_exact_attempts_and_failure_refusal(self):
        gateway = publication.public_gateway
        software = loads(self.files['ecosystem/public-state.json'])['founding_software']
        replies = {}
        for row in software['consumer_verification']['platforms']:
            path = f'/actions/runs/{row["run_id"]}'
            original = row['verifier_source'] == software['source']
            branch = ('release/' if original else 'verification/') + software['tag']
            identity = {'full_name': 'MontrealAI/CRYPTOGENESIS'}
            replies[path] = {'id': row['run_id'], 'event': 'workflow_dispatch',
                             'head_sha': row['verifier_source'], 'repository': identity, 'head_repository': identity,
                             'path': '.github/workflows/' + ('production-repository-release.yml' if original else 'production-published-consumer.yml'),
                             'head_branch': branch}
            attempt = path + f'/attempts/{row["attempt"]}/jobs?per_page=100'
            job = {'id': row['job_id'], 'run_id': row['run_id'], 'run_attempt': row['attempt'],
                   'name': ('verify-public / ' if original else '') + f'consume ({row["runner"]}, {row["target"]})',
                   'head_sha': row['verifier_source'], 'status': 'completed', 'conclusion': 'success',
                   'steps': [{'name': 'Authenticate every public asset of the immutable software release', 'conclusion': 'success'},
                             {'name': ('Install and exercise the downloaded Linux, wheel and browser packages'
                                       if row['target'] == 'linux-amd64' else 'Install and exercise the downloaded macOS or Windows packages'),
                              'conclusion': 'success'},
                             {'name': 'Run actions/upload-artifact@pin', 'conclusion': 'success'}]}
            replies.setdefault(attempt, {'jobs': []})['jobs'].append(job)
            artifact = {'id': row['artifact_id'], 'digest': 'sha256:' + row['artifact_sha256'],
                        'expires_at': row['artifact_expires_at'],
                        'name': f'sovereign-stable-consumer-{row["target"]}-attempt-{row["attempt"]}',
                        'workflow_run': {'id': row['run_id'], 'head_sha': row['verifier_source'], 'head_branch': branch}}
            replies.setdefault(path + '/artifacts?per_page=100', {'artifacts': []})['artifacts'].append(artifact)
        with patch.object(gateway, 'api_json', side_effect=replies.__getitem__):
            gateway.check_stable_consumers(software)
            digest = artifact['digest']
            artifact['digest'] = 'sha256:' + '0' * 64
            with self.assertRaisesRegex(ValueError, 'artifact identity or digest differs'):
                gateway.check_stable_consumers(software)
            artifact['digest'] = digest
            replies[attempt]['jobs'][-1]['conclusion'] = 'failure'
            with self.assertRaisesRegex(ValueError, 'stable consumer job identity or outcome differs'):
                gateway.check_stable_consumers(software)

    def test_immutable_consumer_archives_and_financial_scope(self):
        gateway = publication.public_gateway
        state = loads((ROOT/'docs/public-state.json').read_bytes())
        software = state['founding_software']
        archives = gateway.consumer_archives(ROOT, publication.read_file, software)
        self.assertEqual(set(archives), {f'consumer-{target}.zip' for target in gateway.CONSUMER_TARGETS})
        software['consumer_verification']['platforms'][0]['public_fetch_sha256'] = '1' * 64
        with self.assertRaisesRegex(ValueError, 'consumer receipt evidence differs'):
            gateway.consumer_archives(ROOT, publication.read_file, software)
        software['financial_activation'] = True
        with self.assertRaisesRegex(ValueError, 'invalid founding software inventory'):
            gateway.validate_stable_inventory(software)

    def test_later_hosted_consumer_evidence_is_scoped_and_bilingual(self):
        gateway = publication.public_gateway
        state = loads((ROOT/'docs/public-state.json').read_bytes())
        release = loads((ROOT/'docs/genesis-premier/release.json').read_bytes())
        atlas = loads((ROOT/'docs/public-ecosystem.json').read_bytes())
        gateway.validate(state, release, atlas)
        receipt = state['hosted_test_consumer']
        for lang, route in gateway.ROUTES.items():
            page = self.files['ecosystem/' + route['status']].decode()
            library = self.files['ecosystem/' + route['library']].decode()
            for row in receipt['platforms']:
                self.assertIn(f'/actions/runs/{receipt["run_id"]}/job/{row["job_id"]}', page)
            for suffix in ('EN', 'FR'):
                name = f'Architecture_of_Possibility_{suffix}.md'
                self.assertIn('genesis/' + name, self.files)
                self.assertIn('genesis/' + name, library)
        receipt['source'] = '0' * 40
        with self.assertRaisesRegex(ValueError, 'hosted consumer evidence differs'):
            gateway.validate(state, release, atlas)
        receipt['source'] = release['source']
        receipt['platforms'][0]['conclusion'] = 'failure'
        with self.assertRaisesRegex(ValueError, 'incomplete hosted TEST consumer evidence'):
            gateway.validate(state, release, atlas)
        receipt['platforms'][0]['conclusion'] = 'success'
        ledger = next(row for row in atlas['capabilities'] if row['id'] == 'sovereign-omega')
        test_link = next(item for item in ledger['links'] if item['href'] == release['release_url'])
        test_link['href'] = release['previous_installation_reference']
        with self.assertRaisesRegex(ValueError, 'atlas must link'):
            gateway.validate(state, release, atlas)

    def test_native_sov_publication_is_distinct_from_activation(self):
        gateway = publication.public_gateway
        state, release, atlas = gateway.load(ROOT, publication.read_file)
        capabilities = {row['id']: row for row in atlas['capabilities']}
        for key in ('sovereign-omega', 'sovereign-key'):
            with patch.dict(capabilities[key], status='published-test'):
                with self.assertRaisesRegex(ValueError, 'published software'):
                    gateway.validate(state, release, atlas)
        with patch.dict(capabilities['sovereign-omega']['links'][0], href=release['release_url']):
            with self.assertRaisesRegex(ValueError, 'official software first'):
                gateway.validate(state, release, atlas)
        for key in ('constitutional_adoption', 'production_commissioning', 'financial_genesis', 'public_opening'):
            with patch.dict(state[key], status='complete'):
                with self.assertRaisesRegex(ValueError, 'reviewed public receipt'):
                    gateway.validate(state, release, atlas)
        for name, currency in (('README.md', 'native currency'), ('README.fr.md', 'monnaie native')):
            lead = (ROOT / name).read_text().split('TEST', 1)[0]
            self.assertIn(currency, lead)
            self.assertIn('#genesis', lead)

    def test_sov_participation_links_current_scope_and_both_languages(self):
        gateway = publication.public_gateway
        for lang, routes in gateway.ROUTES.items():
            page = self.files['ecosystem/' + routes['sov_info']].decode()
            status = self.files['ecosystem/' + routes['status']].decode()
            words = gateway.COPY[lang]
            self.assertIn(words['sov_access'], page)
            self.assertIn(f'<dt>{words["opening"]}</dt><dd>{words["pending"]}', status)
            self.assertIn(f'href="{routes["sov_info"]}"', status)
            self.assertIn(f'href="{routes["status"]}#genesis"', page)
            self.assertIn(gateway.participation_guide(lang, '#first-test'), page)
            for key in ('monetary-rules', 'rights', 'governance', 'payments', 'privacy', 'services'):
                self.assertIn(f'<h2 id="{key}">', page)

    def test_scheduled_monitor_does_not_change_the_enrolled_push_job_roster(self):
        workflow = (ROOT / '.github/workflows/sovereign-explorer.yml').read_text()
        header, separator, jobs = workflow.partition('\njobs:\n')
        self.assertTrue(separator)
        self.assertNotIn('  schedule:', header)
        self.assertEqual(set(re.findall(r'^  ([a-z][a-z-]+):$', jobs, re.M)), set(JOBS['sovereign-explorer']))
        monitor = (ROOT / '.github/workflows/public-release-drift.yml').read_text()
        self.assertIn('  schedule:', monitor)
        self.assertNotIn('  push:', monitor)

    def test_hosted_consumer_job_ids_must_match_and_archive_keeps_its_receipt(self):
        gateway = publication.public_gateway
        state = loads((ROOT / 'docs/public-state.json').read_bytes())
        receipt = state['hosted_test_consumer']
        run = {'head_sha': receipt['source'], 'head_branch': f'verification/{receipt["tag"]}',
               'path': '.github/workflows/testnet-published-consumer.yml', 'event': 'workflow_dispatch',
               'status': 'completed', 'conclusion': 'success', 'run_attempt': 1}
        jobs = {'jobs': [{'id': row['job_id'], 'name': f'consume ({row["platform"]})',
                         'status': 'completed', 'conclusion': 'success'} for row in receipt['platforms']]}
        with patch.object(gateway, 'api_json', side_effect=(run, jobs)):
            gateway.check_hosted_consumer(receipt)
        jobs['jobs'][0]['id'] += 1
        with patch.object(gateway, 'api_json', side_effect=(run, jobs)):
            with self.assertRaisesRegex(ValueError, 'consumer jobs differ'):
                gateway.check_hosted_consumer(receipt)
        successor = {'release': 'sovereign-testnet-v0.1.0-rc.15'}
        for lang, words in gateway.COPY.items():
            self.assertEqual(gateway.current_consumer_notice(state, successor, lang), '')
            archived = self.files['genesis/' + words['home']].decode()
            self.assertIn(f'/actions/runs/{receipt["run_id"]}', archived)

    def test_vision_kit_matches_both_readers_and_individual_downloads(self):
        kit = 'SOVEREIGN_OMEGA_Public_Vision_Kit.zip'
        documents = ('02_Manifesto.pdf', '02_Manifesto.docx', 'Strategic_Vision.pdf')
        receipts = {'00_START_HERE.txt', *documents, '04_Original_Manifesto_EN.txt', 'Genesis_Dawn.png'}
        with ZipFile(BytesIO(self.files['genesis/' + kit])) as archive:
            self.assertCountEqual(archive.namelist(), receipts | {'SHA256SUMS.txt'})
            expected = {}
            for line in archive.read('SHA256SUMS.txt').decode().splitlines():
                digest, name = line.split('  ', 1)
                expected[name] = digest
            self.assertEqual(set(expected), receipts)
            for name, digest in expected.items():
                self.assertEqual(sha256(archive.read(name)).hexdigest(), digest, name)
            for name in documents:
                self.assertEqual(self.files['genesis/' + name], archive.read(name))
            self.assertEqual(self.files['genesis/manifesto-en.txt'], archive.read('04_Original_Manifesto_EN.txt'))
        for home in ('index.html', 'fr.html'):
            homepage = self.files[home].decode()
            self.assertIn(f'href="genesis/{kit}"', homepage)
            self.assertIn('src="genesis/genesis-dawn.webp"', homepage)
            reader = self.files['genesis/' + home].decode()
            for name in (*documents, kit, 'manifesto-en.txt'):
                self.assertIn(f'href="{name}"', reader)
            self.assertIn('id="downloads"', reader)
            for variant, width in (('genesis-dawn-720.webp', 720), ('genesis-dawn-1024.webp', 1024),
                                   ('genesis-dawn.webp', 1550)):
                self.assertIn(f'{variant} {width}w', reader)
                self.assertIn(f'genesis/{variant} {width}w', homepage)
                self.assertIn('genesis/' + variant, self.files)

    def test_public_economic_tools_link_both_languages_and_exact_evidence(self):
        evidence = loads(self.files['tokenogenesis/construction.json'])
        self.assertEqual(evidence['reference']['grid'], {'cases': 2240, 'pass': 540, 'rejected': 1700})
        for lang, other, home in (('en', 'fr', 'index.html'), ('fr', 'en', 'fr.html')):
            for tool in ('studio', 'foundry'):
                view = self.files[f'tokenogenesis/{tool}-{lang}.html']
                self.assertIn(f'<html lang="{lang}">'.encode(), view)
                self.assertIn(f'href="{tool}-{other}.html"'.encode(), view)
                self.assertIn(f'href="{home}"'.encode(), view)
                self.assertIn(f'href="{tool}-{lang}.html"'.encode(), self.files[f'tokenogenesis/{home}'])
            self.assertIn(b'href="construction.json"', self.files[f'tokenogenesis/foundry-{lang}.html'])

    def test_continuity_chapter_pins_and_bilingual_routes(self):
        from gzip import decompress
        files = self.files
        bundle = files['continuity/552b04f-h41.bin']
        digest = 'cd38c3b006d2d273c05de34aeac719528845cd6c9f8bd76124f91dfa2d66a2fc'
        self.assertEqual(sha256(bundle).hexdigest(), digest)
        header, history = decompress(bundle).split(b'\n', 1)
        self.assertEqual(sha256(history).hexdigest(),
                         '805eae5f65f2e3485631533fa776f4ddacada6f4ef85c07b41213c410727f755')
        meta = loads(header)
        self.assertEqual(meta['schema'], 'sovereign.continuity.v1')
        self.assertEqual(meta['source'], '552b04f417dc5202360b0850f0b0db3ae6efc437')
        self.assertEqual(meta['initial']['statement']['height'], 7)
        self.assertEqual(meta['final']['statement']['block_id'], loads(history.splitlines()[-1])['tip'])
        self.assertEqual(meta['payment-receipt']['height'], 24)
        for verifier in ('verify-552b04f.js', 'replay-552b04f.py'):
            self.assertIn(digest.encode(), files['continuity/' + verifier])
        for home, label in [('index.html', 'Verify SOVEREIGN yourself'),
                            ('fr.html', 'Vérifiez SOVEREIGN vous-même')]:
            self.assertIn(f'href="continuity/{home}">{label}</a>'.encode(), files[home])
            page = files['continuity/' + home]
            self.assertEqual(page, files['continuity/' + publication.CONTINUITY_HOME[home]])
            self.assertIn(b'data-state="unchecked"', page)
            for name in (publication.NODE_R7, publication.NODE_R2, 'SOVEREIGN-WALLET-NODE-r2-h7-TEST.zip', 'check-h7.js'):
                self.assertIn(name.encode(), page)
                self.assertIn(sha256(files['continuity/' + name]).hexdigest().encode(), page)
            self.assertIn(b'id="sharebox" hidden', page)
            self.assertNotIn(b'<form', page)
            previous = '552b04f-h41-' + ('en' if home == 'index.html' else 'fr') + '.html'
            self.assertIn(previous.encode(), page)
            page = files['continuity/' + previous]
            self.assertIn(b'data-state="unchecked"', page)
            self.assertIn(sha256(files['continuity/replay-552b04f.py']).hexdigest().encode(), page)
            self.assertIn(meta['payment-receipt']['transaction_id'].encode(), page)

    def test_portable_archive_requires_separate_checkpoint(self):
        export = publication.portable_test
        files = self.files
        with ZipFile(BytesIO(files['continuity/' + export.PROOF])) as z:
            self.assertNotIn('1.json', z.namelist())
            self.assertTrue(all(name.endswith(('.json', '.jsonl')) for name in z.namelist()))
            manifest = loads(z.read('manifest.json'))
            self.assertEqual(manifest['schema'], 'sovereign.test.receipt.v1')
            self.assertEqual(manifest['checkpoint_sha256'], export.FIRST)
            self.assertEqual(set(manifest['sha256']), set(z.namelist()) - {'manifest.json'})
            for name, pin in manifest['sha256'].items():
                self.assertEqual(sha256(z.read(name)).hexdigest(), pin)
        for lang in ('index', 'fr'):
            page = files[f'continuity/{lang}.html']
            for name in (export.PROOF, export.CHECKPOINT, export.VERIFIER, 'replay-h7-v1.py'):
                self.assertIn(f'href="{name}"'.encode(), page)
                self.assertIn(sha256(files['continuity/'+name]).hexdigest().encode(), page)

    def test_hybrid_archive_uses_its_own_root_and_separate_verifier(self):
        m = publication.mirror
        src = ROOT/'docs/continuity/source/hybrid-h7'
        files = {m.HYBRID:(src/m.HYBRID).read_bytes()}
        cid, raw = m.export(files, hybrid=True)
        self.assertEqual(cid, 'bafybeiefzcltv3jnhpikcdqetsmww67257cognca5kcmzacvuafwk5dqoa')
        self.assertEqual(m.restore(raw,cid,hybrid=True),files)
        with self.assertRaises(ValueError):
            m.restore(raw,cid)
        with self.assertRaises(ValueError):
            m.restore(raw[:-1],cid,hybrid=True)
        with ZipFile(BytesIO(files[m.HYBRID])) as z:
            self.assertNotIn('trust.json',z.namelist())
            self.assertNotIn('verify-payment.html',z.namelist())
            for height in (4,7):
                self.assertEqual(z.read(f'payment-h{height}.jsonl').splitlines()[1],z.read('before.json'))
        for name,pin in [('trust.json','cdaad12744b85c95fcfa61eaec9d74948c0e98a4e2a1fa817cad1f60f5b0950b'),
                         ('verify-payment.html','b8c509ba0e35fb528a6efef9a9981c1059d8f0cc1dd99e65198bbe3e13728888')]:
            self.assertEqual(sha256((src/name).read_bytes()).hexdigest(),pin)

    def test_community_car_round_trip_and_refusals(self):
        mirror = publication.mirror
        # UnixFS spec §5.2.6 links-first directory fixture, with one raw hello.txt.
        self.assertEqual(mirror.pack({'hello.txt':b'hello\n'},True)[0],
                         'bafybeigdcg7pksx2zk5336vrfsktjodlr4rbfz37qr3koc5xboxe5ekv24')
        cid = 'bafybeihprdjdsgj22ygveqou3wcwcs74gx3wbeqb542j2q4spr3lbi27ym'
        car = self.files['continuity/' + mirror.CAR]
        recovered = mirror.restore(car, cid)
        self.assertEqual(recovered, {mirror.PROOF:self.files['continuity/' + mirror.PROOF]})
        self.assertEqual(mirror.export(recovered), (cid,car))
        for lang in ('index','fr'):
            page = self.files['continuity/'+lang+'.html']
            for item in (mirror.CAR, cid, sha256(car).hexdigest()):
                self.assertIn(item.encode(), page)
        for raw,root in ((car,'other'),(car[:-1],cid),(car+b'junk',cid),
                         (car[:100]+bytes([car[100]^1])+car[101:],cid)):
            with self.assertRaises(ValueError):
                mirror.restore(raw, root)
        with self.assertRaises(ValueError):
            mirror.export({**recovered,'backup.json':b'never public'})
        with self.assertRaises(ValueError):
            mirror.restore(car,cid,{})

    def test_continuity_refuses_changed_archive_verifier_or_node(self):
        original = publication.read_file
        for entry in ('source/node-r7-delta.zip', 'check-h7.js', 'SOVEREIGN-WALLET-NODE-r2-h7-TEST.zip', 'node-r2/part-02',
                      'SOVEREIGN-Verify-h7-v1.html', 'SOVEREIGN-TEST-h1.json', 'replay-h7-v1.py'):
            def changed(root, path):
                raw = original(root, path)
                return raw[:-1] if path == publication.CONTINUITY_SOURCE + entry else raw

            with self.subTest(entry=entry), patch.object(publication, 'read_file', changed):
                with self.assertRaisesRegex(ValueError, 'continuity digest mismatch'):
                    publication.continuity_pages(ROOT)

    def test_stage_refuses_missing_extra_replaced_or_linked_public_entries(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp)/'site'
            publication.stage(output, self.files)
            with self.assertRaisesRegex(ValueError, 'new public output'):
                publication.stage(output, self.files)
            proof = output/'stellar/scenario-results.csv'
            proof.write_bytes(self.files['stellar/scenario-results.csv'] + b'changed')
            with self.assertRaisesRegex(ValueError, 'staged public bytes differ'):
                publication.verify_tree(output, self.files)
            proof.unlink()
            with self.assertRaisesRegex(ValueError, 'absent stellar'):
                publication.verify_tree(output, self.files)
            proof.symlink_to(ROOT/'docs/stellar-genesis/scenario-results.csv')
            with self.assertRaisesRegex(ValueError, 'symbolic link'):
                publication.verify_tree(output, self.files)
            proof.unlink()
            proof.write_bytes(self.files['stellar/scenario-results.csv'])
            (output/'stellar/unlisted.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'stellar publication entry'):
                publication.verify_tree(output, self.files)
            (output/'stellar/unlisted.json').unlink()
            (output/'stellar').rename(Path(tmp)/'other')
            (output/'stellar').symlink_to(Path(tmp)/'other', target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'stellar publication entry'):
                publication.verify_tree(output, self.files)

    def test_evolving_guides_still_require_the_exact_immutable_blob(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(['git','init','-q',str(root)],check=True)
            old = b'original packaged documentation\n'
            guides = ('README.md', 'SECURITY.md', 'docs/SOVEREIGN-GATES.md',
                      'docs/UBUNTU-TESTNET-SERVICES-FR.md', 'docs/UNIVERSAL-PROGRAMMABILITY.md',
                      'docs/START-HERE-EN.md', 'docs/START-HERE-FR.md', 'docs/WALLET-EN.md', 'docs/WALLET-FR.md')
            names = (*guides, 'settings.json')
            (root/'docs').mkdir()
            for name in names:
                (root/name).write_bytes(old)
            subprocess.run(['git','-C',str(root),'add','.'],check=True)
            subprocess.run(['git','-C',str(root),'-c','user.name=Test','-c','user.email=check@example.invalid','commit','-qm','archive'],check=True)
            revision = subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
            for name in names:
                (root/name).write_bytes(b'changed currently\n')
            digest = sha256(old).hexdigest()
            for name in guides:
                with self.subTest(name=name):
                    self.assertEqual(checked_input(root, name, digest, revision), old)
                    with self.assertRaisesRegex(ValueError, 'generation input changed'):
                        checked_input(root, name, sha256(b'substitution').hexdigest(), revision)
            with self.assertRaisesRegex(ValueError, 'generation input changed'):
                checked_input(root,'settings.json',digest,revision)
