from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from test_fresh_h45_reconstruct import sample
from fresh_h45_install_page import install_page,parse,encode


class Install(TestCase):
    def test_bound(self):
        old,plan,files=sample('a'*64)
        actual=sample('b'*64)[0]
        with TemporaryDirectory() as tmp,patch('fresh_h45_install_page.protected'):
            root=Path(tmp).resolve()/('c'*64)
            folder=root/'initial'
            folder.mkdir(parents=True)
            (folder/'build.json').write_bytes(old)
            for name,value in files.items():(folder/name).write_bytes(value)
            def check(raw):
                return install_page(root,plan['gateway_build'],raw,88)
            self.assertEqual(check(actual),files)
            wrong=parse(actual)
            wrong['files']['fr.html']='0'*64
            self.assertRaises(ValueError,check,encode(wrong))
            self.assertRaises(ValueError,check,old)
            (folder/'verify.js').write_bytes(b'changed')
            self.assertRaises(ValueError,check,actual)
