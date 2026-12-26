"""Exercise the release format with a small synthetic payload and no Git dependency."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import sha256
from qualification.frontier_resilience.desk import release


class ReleaseTests(TestCase):
    def setUp(self):
        page = b'<html>Fixture</html>'
        names = ('trial.py', 'engine.js', 'observe.cjs', 'controls.py', 'protocol.json', 'inputs/sources.json')
        hashes = {n: sha256(n.encode('ascii')) for n in ('decisions.json', 'timings.json')}
        summary = {'freeze': release.FREEZE, 'outcomes': 24, 'files': hashes,
                   'source': {n: sha256(n.encode('ascii')) for n in names}}
        browser = {'status': 'PASS', 'html_sha256': sha256(page)}
        validation = browser | {'freeze': release.FREEZE, 'matched_cases': 24,
                                'decisions_sha256': hashes['decisions.json'], 'timing_sha256': hashes['timings.json']}
        self.files = {release.DESK + n: n.encode('ascii') for n in names}
        self.files.update({release.OBS + n: n.encode('ascii') for n in hashes})
        self.files.update({release.OBS + 'summary.json': canonical(summary),
                           release.OBS + 'browser.json': canonical(browser),
                           release.OBS + 'validation.json': canonical(validation)})
        self.enterContext(patch.object(release, 'sources', side_effect=lambda: self.files.copy()))
        self.enterContext(patch.object(release.build, 'render', return_value=page))
        self.enterContext(patch.object(release.validate, 'validate', return_value=validation))
        self.enterContext(patch.object(release, 'check_browser'))
        self.parent = {'commitment': 'test-parent', 'local_test_routes': ['batch', 'priority', 'single']}
        self.enterContext(patch.object(release.successor, 'verify', return_value=self.parent))

    def test_inventory_and_native_description(self):
        files = release.assemble()
        record = loads(files.pop('OMEGA-ASSET.json'))
        self.assertFalse(record['registered'])
        doc = record['description']
        self.assertEqual(record['commitment'], release.omega_assets.metadata_commitment(doc))
        inventory = files.pop('INVENTORY.json')
        self.assertEqual(sha256(inventory), doc['extensions']['frontier.inventory'])
        self.assertEqual(loads(inventory), {k: sha256(v) for k, v in files.items()})
        self.files[release.GUIDE] = b'new guide'
        self.assertNotEqual(record['commitment'], release.release('candidate')['commitment'])

    def test_rebuild_and_reject_altered_bytes(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'example.zip'
            first = release.release('build', path)
            self.assertEqual(release.release('verify', path)['sha256'], first['sha256'])
            with self.assertRaises(FileExistsError):
                release.release('build', path)
            original = path.read_bytes()
            with ZipFile(BytesIO(original)) as bundle:
                self.assertEqual(bundle.namelist(), sorted(release.assemble()))
            path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
            with self.assertRaises(ValueError):
                release.release('verify', path)

    def test_no_candidate_on_source_or_gate_mismatch(self):
        for name in (release.OBS + 'timings.json', release.DESK + 'controls.py'):
            with patch.dict(self.files, {name: b'changed'}), self.assertRaises(ValueError):
                release.assemble()
        with patch.object(release.build, 'render', return_value=b'changed'), self.assertRaises(ValueError):
            release.assemble()
        self.parent['local_test_routes'] = []
        with self.assertRaises(ValueError):
            release.assemble()


class BrowserBindingTests(TestCase):
    def test_archived_page_and_downloads(self):
        files = {p: (release.ROOT / p).read_bytes() for p in (
            release.DESK + 'browser.cjs', release.DESK + 'engine.js',
            release.DESK + 'inputs/opsd.csv', release.DESK + 'inputs/london.csv',
            release.OBS + 'decisions.json', release.OBS + 'exhaustive.json', release.OBS + 'browser.json')}
        receipt = loads(files[release.OBS + 'browser.json'])
        self.assertEqual(receipt['html_sha256'], sha256(release.build.render()))
        release.check_browser(files, receipt)
        with self.assertRaises(ValueError):
            release.check_browser(files, receipt | {'external_requests': 1})
        receipt['observations'][-1]['decision_sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            release.check_browser(files, receipt)
