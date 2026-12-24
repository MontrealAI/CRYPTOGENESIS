import copy
import hashlib
import io
import tarfile
import json
import pathlib
import tempfile
import unittest

import release_evidence as e


class PublicInventoryTests(unittest.TestCase):
    def setUp(self):
        self.a = {'schema': e.SCHEMA, 'source_revision': 'a' * 40,
                  'artifact_sha256': 'b' * 64, 'role': 'validator',
                  'files': {'runtime/main.py': {'sha256': 'c' * 64, 'bytes': 10}}}
        self.b = copy.deepcopy(self.a)
        self.b['artifact_sha256'] = 'd' * 64

    def read(self, data):
        with tempfile.TemporaryDirectory() as root:
            path = pathlib.Path(root) / 'manifest.json'
            raw = json.dumps(data).encode()
            path.write_bytes(raw)
            return e.load(path, hashlib.sha256(raw).hexdigest())

    def test_match_distinct_artifacts(self):
        result = e.compare(self.read(self.a), self.read(self.b))
        self.assertEqual(result['result'], 'MATCH')
        self.assertFalse(result['authority_granted'])
        self.assertFalse(result['live_deployment_verified'])
        self.assertNotIn('runtime/main.py', json.dumps(result))

    def test_revision_and_role_must_match(self):
        for key, value in [('source_revision', 'e' * 40), ('role', 'gateway')]:
            b = copy.deepcopy(self.b); b[key] = value
            self.assertEqual(e.compare(self.a, b)['result'], 'HOLD')

    def test_changed_missing_extra(self):
        for mutate, field in [(lambda f: f['runtime/main.py'].update(bytes=11), 'changed_count'),
                              (lambda f: f.update({'runtime/other.py': f.pop('runtime/main.py')}), 'missing_count'),
                              (lambda f: f.update({'runtime/other.py': f['runtime/main.py']}), 'extra_count')]:
            b = copy.deepcopy(self.b); mutate(b['files'])
            r = e.compare(self.a, b)
            self.assertEqual(r['result'], 'HOLD'); self.assertEqual(r[field], 1)

    def test_reject_nonpublic_paths(self):
        for p in ['/etc/private.py', '../private.py', 'runtime/../main.py', 'runtime/.env.json',
                  'owner-link/local.crt', 'operator-config.json', 'state/report.json', 'vault/one.json',
                  'runtime/a.sqlite', 'runtime\\a.py', 'runtime//main.py', 'logs/output.txt']:
            b = copy.deepcopy(self.a); b['files'] = {p: next(iter(self.a['files'].values()))}
            with self.subTest(p=p), self.assertRaises(ValueError): self.read(b)

    def test_reject_extra_fields_and_bad_values(self):
        for k, v in [('operator_config', 'not public'), ('artifact_sha256', 'x'), ('files', {}), ('role', 'admin')]:
            b = copy.deepcopy(self.a); b[k] = v
            with self.subTest(k=k), self.assertRaises(ValueError): self.read(b)
        b = copy.deepcopy(self.a); b['files']['runtime/main.py']['bytes'] = True
        with self.assertRaises(ValueError): self.read(b)

    def test_reject_wrong_digest_and_duplicate_json(self):
        with tempfile.TemporaryDirectory() as root:
            p = pathlib.Path(root) / 'report.json'
            p.write_text('{"schema":"one","schema":"two"}')
            with self.assertRaises(ValueError): e.load(p, '0' * 64)
            with self.assertRaises(ValueError): e.load(p, hashlib.sha256(p.read_bytes()).hexdigest())

    def test_reject_symlink(self):
        with tempfile.TemporaryDirectory() as root:
            p = pathlib.Path(root) / 'regular'; p.write_text('{}')
            link = p.with_name('link'); link.symlink_to(p)
            with self.assertRaises(ValueError): e.load(link, hashlib.sha256(p.read_bytes()).hexdigest())

    def archive(self, root, entries):
        p = pathlib.Path(root) / 'public.tar'
        with tarfile.open(p, 'w') as tar:
            for name, payload in entries:
                item = tarfile.TarInfo(name)
                if payload is None:
                    item.type = tarfile.SYMTYPE
                    item.linkname = 'runtime/target.py'
                    tar.addfile(item)
                else:
                    item.size = len(payload)
                    tar.addfile(item, io.BytesIO(payload))
        return p, hashlib.sha256(p.read_bytes()).hexdigest()

    def test_inventory_deterministic_and_compare(self):
        with tempfile.TemporaryDirectory() as root:
            src, pin = self.archive(root, [('runtime/main.py', b'print(1)')])
            a, b = pathlib.Path(root) / 'a.json', pathlib.Path(root) / 'b.json'
            r1 = e.inventory(src, pin, 'a' * 40, 'validator', ['runtime/main.py'], a)
            r2 = e.inventory(src, pin, 'a' * 40, 'validator', ['runtime/main.py'], b)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(r1, r2)
            self.assertEqual(e.compare(e.load(a, r1['inventory_sha256']), e.load(b, r2['inventory_sha256']))['result'], 'MATCH')
            self.assertFalse(r1['authority_granted'])
            self.assertFalse(r1['live_deployment_verified'])
            with self.assertRaises(FileExistsError):
                e.inventory(src, pin, 'a' * 40, 'validator', ['runtime/main.py'], a)

    def test_inventory_missing_duplicate_or_nonregular(self):
        for entries in ([], [('runtime/main.py', b'one'), ('runtime/main.py', b'two')], [('runtime/main.py', None)]):
            with self.subTest(entries=entries), tempfile.TemporaryDirectory() as root:
                src, pin = self.archive(root, entries)
                out = pathlib.Path(root) / 'inventory.json'
                with self.assertRaises(ValueError):
                    e.inventory(src, pin, 'a' * 40, 'validator', ['runtime/main.py'], out)
                self.assertFalse(out.exists())

    def test_inventory_refuses_wrong_digest_and_nonpublic_selection(self):
        with tempfile.TemporaryDirectory() as root:
            src, pin = self.archive(root, [('runtime/main.py', b'one'), ('vault/secret.json', b'never publish')])
            out = pathlib.Path(root) / 'inventory.json'
            for expected, selected in [('0' * 64, ['runtime/main.py']), (pin, ['vault/secret.json']), (pin, ['runtime/main.py','runtime/main.py'])]:
                with self.subTest(selected=selected), self.assertRaises(ValueError):
                    e.inventory(src, expected, 'a' * 40, 'validator', selected, out)
                self.assertFalse(out.exists())


if __name__ == '__main__':
    unittest.main()
