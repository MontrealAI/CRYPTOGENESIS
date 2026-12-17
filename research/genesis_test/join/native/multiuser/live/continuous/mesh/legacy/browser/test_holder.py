"""Keyless regression checks for the worker functions against public TEST proofs."""
from copy import deepcopy
import json
import lzma
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

import holder
from recover_browser import LEGACY, cid, raw, receipt, require
from archive import engine
from port import decode_parts, digest, policy, replay, transaction_id

PATH = Path(os.environ.get('LEGACY_PUBLIC_PROOFS', LEGACY / 'evidence'))


def inputs(doc):
    names = holder.parts_names
    profile = {k: v for k, v in doc.items() if k not in names}
    parts = dict(profile=raw(profile).decode(),
                 **{k: [raw(item).decode() for item in doc[k]] for k in names})
    manifest = dict(schema='join-native-history-1', profile=cid(raw(profile)),
                    **{k: [cid(raw(item)) for item in doc[k]] for k in names})
    return parts, cid(raw(manifest))


class HistoricalReader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine.keyless()
        for fn in (require, raw, cid, receipt, decode_parts, digest, policy, replay, transaction_id):
            setattr(holder, fn.__name__, fn)
        with lzma.open(PATH / 'history.json.xz') as file:
            data = file.read(4 << 20)
            require(len(data) < 4 << 20, 'Archive size')
        cls.doc = json.loads(data)
        cls.result = json.loads((PATH / 'result.json').read_bytes())
        cls.anchor = cls.result['anchor']
        cls.parts, root = inputs(cls.doc)
        require(root == cls.anchor['root'], 'Independent root')
        _, cls.chain, cls.rows = holder.verify_graph(cls.parts, cls.anchor)
        cls.grant = cls.doc['seals'][1]['native_block']['body']['transactions'][0]
        # Public-key descriptors only. No signing or proof of private key possession in these checks.
        cls.keys = {k: SimpleNamespace(algorithm=k, public_key=v) for k,v in
                    cls.grant['body']['payload']['policy']['keys'].items()}

    def setUp(self):
        holder.private_keys = self.keys
        holder.last_root = None

    def test_public_policy_finds_exact_claim(self):
        _, claim = holder.owner_claim(self.doc, self.chain, self.rows)
        self.assertEqual(claim, self.result['claim'])

    def test_unrelated_policy(self):
        holder.private_keys = {}
        with self.assertRaisesRegex(ValueError, 'unique grant'):
            holder.owner_claim(self.doc, self.chain, self.rows)

    def test_ambiguous_grant(self):
        malformed = dict(self.doc, seals=self.doc['seals'] + [self.doc['seals'][1]])
        with self.assertRaisesRegex(ValueError, 'unique grant'):
            holder.owner_claim(malformed, self.chain, self.rows)

    def test_changed_owner(self):
        state = deepcopy(self.chain.state)
        state['accounts'][self.grant['body']['payload']['account']]['policy'] = {}
        with self.assertRaisesRegex(ValueError, 'Current owner'):
            holder.owner_claim(self.doc, SimpleNamespace(state=state), self.rows)

    def test_rehashed_wrong_settlement(self):
        doc = deepcopy(self.doc)
        doc['receipts'][1] = doc['receipts'][0]
        parts, root = inputs(doc)
        with self.assertRaisesRegex(ValueError, 'Receipt differs'):
            holder.verify_graph(parts, dict(self.anchor, root=root))

    def test_no_rollback(self):
        holder.last_root = self.anchor['root']
        doc = dict(self.doc, **{k: self.doc[k][:3] for k in holder.parts_names})
        parts, root = inputs(doc)
        with self.assertRaisesRegex(ValueError, 'prefix'):
            holder.verify_graph(parts, dict(self.anchor, root=root, height=3))

    def test_wrong_network(self):
        pins = dict(self.anchor['pins'], chain='another')
        with self.assertRaisesRegex(ValueError, 'Unrecognized'):
            holder.verify_graph(self.parts, dict(self.anchor, pins=pins))


if __name__ == '__main__':
    unittest.main(verbosity=2)
