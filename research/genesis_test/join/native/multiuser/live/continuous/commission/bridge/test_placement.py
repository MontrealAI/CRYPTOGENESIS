import sys
import tempfile
import time
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_placement import assess, hostname, material
from trial_node_https import fixture


class Placement(unittest.TestCase):
    def test_name(self):
        self.assertEqual(hostname('https://reader.example/'),'reader.example')
        for value in ('http://reader.example/','https://reader.example:443/',
                      'https://reader.example/path','https://127.0.0.1/',
                      'https://reader.example/?x','https://name@reader.example/'):
            with self.assertRaises(ValueError):
                hostname(value)

    def test_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            fixture(root)
            cert=(root/'server.pem').read_bytes()
            with self.assertRaises(ValueError):
                material(cert+b'UNEXPECTED DATA')
            chain=material(cert)
            now=int(time.time())
            ca=root/'ca.pem'
            self.assertFalse(assess('localhost',chain,now)['chain_and_name_at_start'])
            self.assertFalse(assess('different.invalid',chain,now,ca)['chain_and_name_at_start'])
            result=assess('localhost',chain,now,ca)
            self.assertTrue(result['chain_and_name_at_end'])
            self.assertEqual(result['activation'],'HOLD')
            self.assertFalse(assess('localhost',chain,now+85500,ca)['chain_and_name_at_end'])


if __name__=='__main__':
    unittest.main()
