from unittest import TestCase
from unittest.mock import patch,Mock
from fresh_h45_attended import attend
import time


class Locked(TestCase):
    def test_no_session(self):
        unlock=Mock()
        with patch('fresh_h45_attended.sys.stdin.isatty',return_value=False):
            with self.assertRaises(ValueError):
                attend(stage=None,ip=None,run=None,stop=None,client=None,server=None,
                       packet_pin=None,authority=None,funded=None,backend=None,ttl=None,
                       claims=None,sponsor=None,confirm=None,observe=None,local_unlock=unlock)
        unlock.assert_not_called()

    def test_unauthenticated(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        unlock,peer=Mock(),Mock()
        peer.read.return_value=b'{}'
        with TemporaryDirectory() as tmp,patch('fresh_h45_attended.isolation'),patch(
                'fresh_h45_attended.measured'),patch('fresh_h45_attended.owner_connect',return_value=peer):
            path=Path(tmp)
            for name in ('claims','sponsor'):
                (path/name).mkdir(mode=0o700)
            with self.assertRaises((KeyError,ValueError)):
                attend(stage=path,ip=None,run='a'*64,stop=int(time.time())+60,
                       client='b'*64,server='c'*64,packet_pin='d'*64,authority='e'*64,
                       funded=None,backend=None,ttl=1,claims=path/'claims',sponsor=path/'sponsor',
                       confirm=None,observe=None,local_unlock=unlock)
        peer.close.assert_called_once()
        unlock.assert_not_called()
