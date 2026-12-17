"""Quiescent TEST fixture checks for the private/public boundary."""
from pathlib import Path
import json
import sys
import unittest
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'restart'))
from service import Exchange, raw, write


class Spool(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.spool=Path(tmp.name)/'spool'
        self.private=Path(tmp.name)/'private'
        self.private.mkdir()
        (self.spool/'in').mkdir(parents=True)
        (self.spool/'out').mkdir()
        self.bridge=Exchange(self.spool,self.private,write)

    def test_disjoint(self):
        for path in (self.private,self.private/'subdirectory',self.private.parent):
            with self.assertRaises(ValueError):
                Exchange(path,self.private,write)

    def test_no_overwrite(self):
        self.bridge.inbox.write_bytes(b'one')
        self.assertTrue(self.bridge.take())
        self.bridge.inbox.write_bytes(b'two')
        with self.assertRaises(ValueError):
            self.bridge.take()
        self.assertEqual((self.private/'inbox').read_bytes(),b'one')

    def test_file_scope(self):
        target=self.private/'control'
        target.write_text('unrelated')
        self.bridge.inbox.symlink_to(target)
        with self.assertRaises(OSError):
            self.bridge.take()
        self.assertFalse((self.private/'inbox').exists())

    def test_pause_hides_pending_and_preserves_history(self):
        self.bridge.pulse=dict(online=3,closed=False,entries=[{'height':1}])
        self.bridge.respond(raw(dict(status='pending',tx='a'*64)))
        read=lambda: json.loads((self.spool/'out/feed').read_bytes())
        self.assertEqual(read()['pending'],'a'*64)
        self.bridge.close()
        self.assertEqual(read(),dict(online=0,closed=True,pending=None,entries=[{'height':1}]))

    def test_new_proof_survives_missing_next_heartbeat(self):
        from exercise import cid
        manifest=dict(seals=['a','b'],receipts=['c','d'],checkpoints=['e','f'])
        data=raw(manifest)
        root=cid(data)
        projection=dict(root=root,pins={'chain':'T'},blocks={root:data.decode()})
        tx=dict(body={'kind':'transfer'})
        seal=dict(native_block=dict(body=dict(transactions=[tx])))
        saved=dict(root=root,pins=projection['pins'],manifest=manifest,
                   doc=dict(chain='T',seals=[seal,seal]))
        (self.private/'reader.json').write_bytes(raw(projection))
        self.bridge.pulse=dict(entries=[{'height':1}],online=3,closed=False)
        self.bridge.certified(saved)
        self.bridge.close()
        after=json.loads((self.spool/'out/feed').read_bytes())
        self.assertEqual(after['entries'][-1]['cid'],root)
        self.assertEqual((self.spool/'out'/root).read_bytes(),data)
        self.assertTrue(after['closed'])
        self.assertIsNone(after['renewal'])
        self.assertEqual(after['until'],0)

    def test_only_current_process_can_publish(self):
        from gateway import publisher_present
        first=self.bridge.bind()
        self.addCleanup(self.bridge.close)
        other=Exchange(self.spool,self.private,write)
        self.addCleanup(other.close)
        self.assertTrue(publisher_present(self.bridge.out,first))
        with self.assertRaises(BlockingIOError):
            other.bind()
        self.bridge.close()
        self.assertFalse(publisher_present(self.bridge.out,first))
        second=other.bind()
        self.assertNotEqual(first,second)
        self.assertFalse(publisher_present(self.bridge.out,first))
        self.assertTrue(publisher_present(self.bridge.out,second))
