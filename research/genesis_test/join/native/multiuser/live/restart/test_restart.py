"""Boundary tests do not require a signing key or native ledger."""
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import seat


class BoundaryTests(unittest.TestCase):
    def test_active_and_unenrolled(self):
        for identity, db in [('seat-a', object()), ('seat-e', None)]:
            node = SimpleNamespace(identity=identity, db=db)
            with patch.multiple(seat, create=True, Seat=SimpleNamespace, actor=node):
                with self.assertRaises(ValueError):
                    seat.stop_member()

    def test_absent_round_cannot_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            node = SimpleNamespace(identity='seat-a', store=None, path_base=Path(tmp))
            with patch.multiple(seat, create=True, actor=node, Path=Path):
                with self.assertRaisesRegex(ValueError, 'Incomplete journal'):
                    seat.restart_member({}, {'height':1}, b'')

    def test_malformed_journal_never_opens(self):
        node = SimpleNamespace(identity='seat-a', store=None)
        for name in ('seat-a/../other', '/absolute', 'seat-b/round-1.db', 'seat-a/pending.db'):
            with patch.multiple(seat, create=True, actor=node, Path=Path):
                with self.assertRaisesRegex(ValueError, 'Unexpected journal'):
                    seat.restart_member({}, {}, name.encode()+b'\0'+(32).to_bytes(8,'big')+b'bad')
