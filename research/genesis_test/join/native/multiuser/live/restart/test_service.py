"""Lifecycle checks, without opening a signer."""
import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock

from service import authenticate, maintain, publish, write, raw


class ServiceTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        write(self.root/'local-key',os.urandom(32))
        write(self.root/'identity',raw({'chain':'TEST-A'}))
        self.doc=dict(identity={'chain':'TEST-A'},phase='clean',height=3)
        publish(self.root,self.doc)

    def test_clean_then_crash(self):
        self.assertEqual(authenticate(self.root),self.doc)
        publish(self.root,dict(self.doc,phase='active'))
        with self.assertRaisesRegex(ValueError,'Unclean'):
            authenticate(self.root)

    def test_wrong_origin(self):
        write(self.root/'identity',raw({'chain':'TEST-B'}))
        with self.assertRaisesRegex(ValueError,'genesis'):
            authenticate(self.root)

    def test_missing_checkpoint_no_enrollment(self):
        (self.root/'checkpoint').unlink()
        with self.assertRaises(FileNotFoundError):
            authenticate(self.root)

    def test_modified_record(self):
        p=self.root/'checkpoint'
        data=json.loads(p.read_bytes())
        data['body']['height']=1
        write(p,raw(data))
        with self.assertRaisesRegex(ValueError,'authentication'):
            authenticate(self.root)

    def test_wrong_local_key(self):
        write(self.root/'local-key',os.urandom(32))
        with self.assertRaisesRegex(ValueError,'authentication'):
            authenticate(self.root)

    def test_below_quorum_and_diverged_tip(self):
        cp=dict(chain_id='TEST',policy_digest='pin',policy_version=1,
                block_id='X',height=3,state_root='state',issued_at=1)
        saved={'doc':{'checkpoints':[{'statement':cp}]}}
        for tips in [['X','X'],['X','X','Y']]:
            page=AsyncMock()
            page.evaluate.return_value=tips
            with self.assertRaisesRegex(ValueError,'Quorum'):
                asyncio.run(maintain(page,saved,asyncio.Event(),self.root))
            self.assertEqual(page.evaluate.await_count,1)
            self.assertFalse((self.root/'freshness').exists())
