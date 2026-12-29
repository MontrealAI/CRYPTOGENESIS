"""Run with the installed TEST interpreter. No network, credentials or real signing."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch
import sys
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet import read_json
sys.path.insert(0, str(Path(__file__).resolve().parent))
from admission import Readback


class Fake:
    origin = 'http://127.0.0.1:8231'
    posts = gets = 0
    missing = 0

    def submit(self, item):
        self.posts += 1
        self.row = dict(id=transaction_id(item), state='queued', admitted_height=4,
                        included_height=None, included_block=None)
        return self.row

    def receipt(self, identity):
        self.gets += 1
        if self.gets <= self.missing:
            raise OSError()
        return self.row


class ReceiptTests(TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name)/'attempts'
        self.chain = SimpleNamespace(chain_id='A', height=4, tip='H4')
        self.env = {'body': {'actor':'sponsor-0','nonce':0},'signatures':{'omitted':True}}
        self.transport = Fake()

    def reader(self, drop=True):
        return Readback(self.transport, lambda: self.chain, self.path, drop_reply=drop)

    def test_direct(self):
        r = self.reader(False)
        self.assertEqual(r.submit(self.env)['state'], 'queued')
        self.assertEqual((self.transport.posts, self.transport.gets), (1,0))
        self.assertEqual(read_json(self.path/'0.queued.json'), r.events[0])

    def test_absent_then_queued(self):
        with patch('admission.sleep'):
            self.transport.missing = 2
            r = self.reader()
            self.assertEqual(r.submit(self.env)['id'], transaction_id(self.env))
        self.assertEqual((self.transport.posts, self.transport.gets), (1,3))
        with self.assertRaises(ValueError):
            r.submit(self.env)
        self.assertEqual(self.transport.posts, 1)
        self.assertEqual(set(read_json(self.path/'0.before.json')), {'id','chain_id','height','tip','actor','nonce'})

    def test_missing_stays_held(self):
        self.transport.missing = 10
        r = self.reader()
        with patch('admission.sleep'), self.assertRaises(ValueError):
            r.submit(self.env)
        with self.assertRaises(ValueError):
            r.submit({'body': {'actor':'sponsor-0','nonce':1}})
        with self.assertRaises(FileExistsError):
            self.reader()
        self.assertEqual((self.transport.posts, self.transport.gets), (1,6))
        self.assertEqual(r.pending, transaction_id(self.env))
        self.assertEqual([p.name for p in self.path.iterdir()], ['0.before.json'])

    def test_changed_context_or_report(self):
        for attr, value in [('id','different'), ('state','certified'), ('included_height',5),
                            ('admitted_height',3), ('admitted_height',4.0), ('context','H5')]:
            self.path = self.path.parent / attr / str(value)
            self.path.parent.mkdir(exist_ok=True)
            def reply(identity):
                if attr == 'context':
                    self.chain.tip = value
                else:
                    self.transport.row[attr] = value
                return self.transport.row
            self.transport.receipt = reply
            with self.subTest(attr=attr), self.assertRaises(ValueError):
                self.reader().submit(self.env)
            self.assertFalse((self.path/'0.queued.json').exists())

    def test_no_dispatch_after_write_error(self):
        with patch('admission.write_json', side_effect=OSError()), self.assertRaises(OSError):
            self.reader().submit(self.env)
        self.assertEqual(self.transport.posts, 0)

    def test_local_only(self):
        for self.transport.origin in ['https://example.invalid','http://127.0.0.1:8888/path','http://localhost:123']:
            with self.assertRaises(ValueError):
                self.reader()


if __name__ == '__main__':
    main()
