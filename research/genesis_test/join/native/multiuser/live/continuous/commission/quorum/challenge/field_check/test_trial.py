"""Synthetic observation cases. No synthetic observation can set field_verified."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from inspect_trial import assess, distinct


@unittest.skipUnless(os.environ.get('TEST_MIRROR2_APP'), 'Set TEST_MIRROR2_APP for native replay')
class Native(unittest.TestCase):
    def test_integrated(self):
        app = os.environ['TEST_MIRROR2_APP']
        data = HERE.parents[2]/'integrated/evidence'
        with tempfile.TemporaryDirectory() as td:
            store = Path(td)/'objects'
            ledger = subprocess.check_output([sys.executable, '-I','-B',HERE.parent/'audit.py', app,
                data/'history.json.xz','--sha256',
                '2f5b15850bb46b122422a39411bb16823001f59f6a407d70a77aeb57436679ab','--export',store])
            self.assertEqual(ledger,(data/'ledger.json').read_bytes())
            pins = [(store/name).read_bytes() for name in ('pins.json','target.json')]
            cmd = [sys.executable,'-I','-B',HERE/'inspect_trial.py',app,store,
                   *(hashlib.sha256(buf).hexdigest() for buf in pins)]
            result = json.loads(subprocess.check_output(cmd))
            self.assertEqual(result,dict(state='verified_history', height=11, field_verified=False,
                writes=False, current_balance=None, observations='absent', witnesses=3,
                witness_threshold=2, observed_witnesses=2, observed_witness_margin=0))
            target = json.loads(pins[1])
            (store/target['root']).write_bytes(b'{}')
            damaged = subprocess.run(cmd, capture_output=True)
            self.assertNotEqual(damaged.returncode,0)
            self.assertIn(b'CID mismatch',damaged.stderr)


class Observations(unittest.TestCase):
    def setUp(self):
        # Invented labels and a synthetic clock for exercising the consistency checks only.
        names = 'abcd'
        seats, witnesses = set(names), set('xyz')
        hosts = {h:dict(operator=h, power=h, network=h, seats=[h], witnesses=list('xyz'[i:i+1]))
                 for i,h in enumerate(names)}
        self.blocks = blocks = {}
        for h in range(1,12):
            blocks[h] = dict(roster=seats, after=seats, quorum=3, chunk=str(h), receipt='r'+str(h),
                issued=h*1000, expires=h*1000+2500, approvals=witnesses, signed=seats,
                txs={str(h):('sponsor_account' if h==1 else 'transfer','wallet')})
        outages = []
        for i,host in enumerate(names):
            height = 3+2*i
            at = height*1000
            survivor = names[(i+1)%4]
            blocks[height]['signed'] = seats-{host}
            blocks[height]['approvals'] = witnesses-set(hosts[host]['witnesses'])
            outages.append(dict(host=host, off_ms=at-700, joined_ms=at-600, read_ms=at-500,
                sent_ms=at-400, final_ms=at+100, on_ms=at+200, caught_ms=at+300, resumed_ms=at+1100,
                gateway=survivor, discovery=survivor, admission=survivor, mirror=survivor,
                device='cellular-iphone-safari' if i==0 else 'external-desktop', session=f'{i:064x}',
                original_tx='2', original_receipt='r2', before=height-1, height=height, tx=str(height),
                chunk=str(height), caught_chunk=str(height), resumed_height=height+1))
        self.target = dict(height=11, chain='synthetic', root='11')
        self.notes = dict(schema='host-loss-1', target=self.target.copy(), hosts=hosts, outages=outages,
            original=dict(height=2, tx='2', receipt='r2', verified_ms=2100),
            below_quorum=dict(height=10, unavailable=['c','d'], pending_ms=10200, read_ms=10300,
                restored_ms=10700, final_ms=11200, retry_ms=11400, tx='11', retry_tx='11',
                original_receipt='r2', writes=False, current_balance=None, paused_chunk='10',
                historical_chunk='10'))
        self.case = self.notes, self.target, blocks, witnesses, 2

    def reject(self, part, **changes):
        old = part.copy()
        for name, value in changes.items():
            with self.subTest(name=name), self.assertRaises((ValueError, KeyError)):
                part[name] = value
                assess(*self.case)
            part.update(old)

    def test_consistent(self):
        result = assess(*self.case)
        self.assertEqual(result['observations'],'consistent_only')
        self.assertEqual(result['host_count'],4)
        self.assertEqual(result['recovery_ms'],500)
        self.assertEqual(result['observed_ms'][0]['finality'],500)

    def test_physical_inventory(self):
        self.reject(self.notes, outages=self.notes['outages'][:-1])
        self.reject(self.notes['hosts']['a'], operator='b', power='b', network='b',
                    seats=['a','b'], witnesses=[])
        self.reject(self.notes['outages'][1], host='a')

    def test_fresh_browser_and_routes(self):
        x, y = self.notes['outages'][:2]
        self.reject(x, device='external-desktop', session=y['session'], gateway='a', mirror='a',
                    admission='a', discovery='a', joined_ms=x['off_ms'], read_ms=False,
                    final_ms=x['on_ms'], on_ms=4000, original_receipt='r3')

    def test_chain(self):
        self.reject(self.notes['target'], height=10, chain='other')
        self.reject(self.blocks[3], signed={'a','b','c'}, approvals={'x','y'}, issued=2450,
                    expires=3001, after={'b','c','d'})
        self.reject(self.blocks[4], signed={'b','c','d'}, approvals={'y','z'})
        self.reject(self.notes['outages'][0], caught_chunk='2', tx='2', before=1)

    def test_pause(self):
        self.reject(self.notes['below_quorum'], unavailable=['d'], writes=True, current_balance=0,
                    retry_tx='other', restored_ms=11100, historical_chunk='9', pending_ms=10000)
        self.blocks[2]['txs']['11'] = ('transfer','wallet')
        with self.assertRaises(ValueError):
            assess(*self.case)

    def test_duplicate_key(self):
        with self.assertRaises(ValueError):
            json.loads('{"height":1,"height":2}', object_pairs_hook=distinct)
