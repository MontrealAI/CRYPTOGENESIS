import json
import unittest
from copy import deepcopy
from unittest.mock import patch

import mirror
import portable


class Portable(unittest.TestCase):
    @patch('socket.socket.connect', side_effect=AssertionError('unexpected network'))
    def test_standing(self, _):
        r = portable.verify(mirror.standing())
        self.assertEqual((r['height'], r['through'], r['objects']), (1, 1, 5))
        self.assertEqual(r['transaction'], '03135990bc2c834c13bda42d98fee99dd15423ece89cd63c39537e30b975cc30')
        self.assertEqual(r['settlement'], 'd1eace045c989e2c7a81ea2bfb686670473d7c01e93f7a8021db1f3be2acfb52')

    def test_tampering(self):
        original = mirror.standing()
        for key in ('room', 'session', 'tx', 'block', 'missing', 'root', 'extra'):
            p = deepcopy(original)
            part = json.loads(p['blocks'][p['root']])['seals'][0]
            if key == 'block':
                p['blocks'][part] += ' '
            elif key == 'missing':
                del p['blocks'][part]
            elif key == 'extra':
                p['blocks']['other'] = 'other'
            else:
                p[key] += 'x'
            with self.subTest(key=key), self.assertRaises((ValueError, KeyError)):
                portable.verify(p)

    @patch('socket.socket.connect', side_effect=AssertionError('unexpected network'))
    def test_separate_settlement(self, _):
        p = mirror.preflight(11)
        r = portable.verify(p)
        self.assertEqual((r['height'], r['objects']), (11, 35))
        self.assertEqual(r['settlement'], '408152ce4957a1592ae8cc3e66d4689874ab5b00eb87e75b8569f0e44191a618')
        p.update({k: mirror.standing()[k] for k in ['room', 'session']})
        with self.assertRaises(ValueError):
            portable.verify(p)
