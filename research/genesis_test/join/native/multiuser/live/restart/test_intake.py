"""Request identity and full-history replay controls."""
import asyncio
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock
from audit_service import audit
from intake import consume, match, request_id
from service import raw, write, validate_renewal, history

HERE=Path(__file__).resolve().parent/'evidence/process'


class IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with lzma.open(HERE/'reader.json.xz') as f:
            reader=json.load(f)
        def get(cid):
            return json.loads(reader['blocks'][cid])
        manifest=get(reader['root'])
        doc=get(manifest['profile'])
        for k in ('seals','checkpoints','receipts'):
            doc[k]=[get(cid) for cid in manifest[k]]
        cls.saved=dict(doc=doc,pins=reader['pins'])
        cls.events=json.loads((HERE/'native.json').read_bytes())['events']

    def test_offline(self):
        self.assertEqual(audit(HERE/'reader.json.xz')['events'],self.events)

    def test_witness_renewal(self):
        bundle=json.loads((HERE/'renewal.json').read_bytes())
        prior=history.retained_anchor(self.saved['doc']['checkpoints'][-1]['statement'])
        when=bundle['statement']['issued_at']
        anchor=validate_renewal(self.saved,bundle,prior,when)
        self.assertEqual(anchor['height'],9)
        self.assertEqual(anchor['block_id'],self.events[-1]['block'])
        with self.assertRaises(ValueError):
            validate_renewal(self.saved,bundle,prior,bundle['statement']['valid_until'])
        bundle['approvals']=[]
        with self.assertRaises(ValueError):
            validate_renewal(self.saved,bundle,prior,when)

    def test_retries_never_invoke_signing(self):
        for index,kind in [(6,'request'),(7,'intent')]:
            item=self.saved['doc']['seals'][index]['native_block']['body']['transactions'][0]
            key=request_id(kind,item)
            self.assertEqual(match(self.saved['doc'],key)['tx'],self.events[index]['tx'])
            if kind=='request':
                item={'body':item['body'],'proof':item['proof'],'public':item['body']['payload']['policy']}
            with TemporaryDirectory() as tmp:
                path=Path(tmp)
                page=AsyncMock()
                write(path/'inbox',raw(dict(id=key,item=item,key=kind)))
                changed=asyncio.run(consume(page,self.saved,path,{}, {},None,write))
                self.assertFalse(changed)
                page.evaluate.assert_not_awaited()
                self.assertEqual(json.loads((path/'response').read_bytes())['tx'],self.events[index]['tx'])

    def test_out_of_scope(self):
        with self.assertRaises(ValueError):
            request_id('admin',dict(body={}))
