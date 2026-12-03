"""Check that ZIP decoding authenticates the external anchor before admitting evidence."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from qualification.civilization_reproduce import open_public_inputs


class PublicReadbackTests(unittest.TestCase):
    def test_wrong_pin_substitution_and_budget(self):
        with tempfile.TemporaryDirectory() as name:
            archive = Path(name) / 'public.zip'
            data = b'{"generation":1}\n'
            expected = sha256(data).hexdigest()
            with ZipFile(archive, 'w') as z:
                z.writestr('pins.json', data)
                z.writestr('proofs/original', b'original')
            with open_public_inputs(archive, expected, 1024) as folder:
                self.assertEqual((folder / 'proofs/original').read_bytes(), b'original')
            for pin, budget in [('0' * 64, 1024), (expected, 5)]:
                with self.assertRaises(ValueError), open_public_inputs(archive, pin, budget):
                    self.fail('admitted altered evidence or budget')

    def test_member_path_must_remain_inside_packet(self):
        with tempfile.TemporaryDirectory() as name:
            archive = Path(name) / 'public.zip'
            with ZipFile(archive, 'w') as z:
                z.writestr('pins.json', b'original')
                z.writestr('../file', b'wrong')
            with self.assertRaises(ValueError), open_public_inputs(archive, sha256(b'original').hexdigest(), 1024):
                self.fail('path escaped the archive')
