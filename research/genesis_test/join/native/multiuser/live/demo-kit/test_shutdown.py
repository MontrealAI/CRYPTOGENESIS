import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from shutdown import reconcile, wait_offer


class StopTests(unittest.TestCase):
    def setUp(self):
        self.tip = dict(height=1, cid='root', pins=dict(chain='TEST'), tip='tip')
        self.seats = {name:dict(boundary=dict(member=name, height=1, chain='TEST', tip='tip'))
                      for name in ('seat-a','seat-b','seat-c')}
        self.saved = dict(authority=dict(seats=self.seats))
        self.feed = dict(closed=True, online=0, pending=None, entries=[dict(chain='TEST', cid='root')])

    def test_finished(self):
        reconcile(self.saved, self.tip, self.feed, dict(status='refused'))

    def test_incomplete(self):
        for change in [dict(online=3), dict(pending='tx'), dict(closed=False),
                       dict(entries=[dict(chain='TEST',cid='old')])]:
            with self.assertRaises(RuntimeError):
                reconcile(self.saved, self.tip, dict(self.feed,**change), None)
        with self.assertRaises(RuntimeError):
            reconcile(self.saved, self.tip, self.feed, dict(status='pending'))

    def test_stale_journal(self):
        self.seats['seat-c']['boundary']['tip']='prior'
        with self.assertRaises(RuntimeError):
            reconcile(self.saved, self.tip, self.feed, None)

    def test_last_slot(self):
        with TemporaryDirectory() as d:
            spool=Path(d)
            (spool/'in').mkdir()
            slot=spool/'in/offer'
            slot.write_bytes(b'preserve')
            with self.assertRaises(RuntimeError):
                wait_offer(spool,0)
            self.assertEqual(slot.read_bytes(),b'preserve')
            with patch('shutdown.time.sleep',side_effect=lambda _:slot.unlink()) as delay:
                wait_offer(spool)
                delay.assert_called_once()
