"""Local archive composition cannot change the settled prefix."""
import unittest
from check_earned import continuation,prefix
from check_work import cid,raw


class Composition(unittest.TestCase):
    def setUp(self):
        blocks={}
        def put(data):
            key=cid(raw(data))
            blocks[key]=raw(data).decode()
            return key
        m=dict(profile=put({'profile':'TEST'}),seals=[],checkpoints=[],receipts=[])
        for i in range(13):
            for k in ('seals','checkpoints','receipts'):
                m[k].append(put([k,i]))
            root=put(m)
        self.full=dict(pins={},blocks=blocks,root=root)
        self.base=prefix(self.full,11)
        self.tail=dict(root=root,parent=self.base['root'],
                       blocks={k:v for k,v in blocks.items() if k not in self.base['blocks']})

    def test_no_rewrite(self):
        self.assertEqual(continuation(self.base,self.tail),self.full)
        self.tail['blocks'][self.base['root']]='rewritten'
        with self.assertRaisesRegex(ValueError,'overwritten'):
            continuation(self.base,self.tail)

    def test_no_other_anchor(self):
        for bad in (dict(self.tail,parent='other'),dict(self.tail,pins={})):
            with self.assertRaisesRegex(ValueError,'Wrong parent'):
                continuation(self.base,bad)
