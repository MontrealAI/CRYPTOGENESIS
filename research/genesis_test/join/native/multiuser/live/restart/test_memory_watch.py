"""Exercise pressure decisions without opening or copying a signer."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch, Mock

from memory_watch import MemoryWatch, configured
from service import maintain, planned_restart, publish, raw, write


class Pressure(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        (self.path/'memory.current').write_text('500')
        (self.path/'memory.events').write_text('oom 1\noom_kill 0\n')
        (self.path/'memory.stat').write_text('anon 300\nfile 200\nshmem 50\n')
        self.stop = asyncio.Event()
        self.watch = MemoryWatch(self.path, 500)
        self.cp = dict(chain_id='TEST',policy_digest='pin',policy_version=1,
                       block_id='X',height=3,state_root='state',issued_at=1)
        self.saved = dict(doc=dict(checkpoints=[dict(statement=self.cp)]))

    def test_optional_or_mandatory(self):
        self.assertTrue(self.watch.sample('ready',3))
        self.assertFalse(MemoryWatch(self.path,501).sample('ready',3))
        (self.path/'memory.current').unlink()
        self.assertFalse(MemoryWatch(self.path).sample('ready',3))
        with self.assertRaisesRegex(ValueError,'headroom'):
            self.watch.sample('ready',3)
        with patch.dict('os.environ',{'JOIN_TEST_DRAIN_BYTES':'0'}):
            with self.assertRaises(ValueError):
                configured()

    def test_large_baseline_never_loops(self):
        page = AsyncMock()
        self.assertFalse(asyncio.run(maintain(page,self.saved,self.stop,self.path,watch=self.watch)))
        page.evaluate.assert_not_awaited()

    def test_lost_measurement_drains_without_restart(self):
        (self.path/'memory.events').unlink()
        page = AsyncMock()
        self.assertFalse(asyncio.run(maintain(page,self.saved,self.stop,self.path,watch=self.watch)))
        page.evaluate.assert_not_awaited()

    def test_drain_only_after_projection(self):
        page = AsyncMock()
        page.evaluate.side_effect = [['X']*3,dict(statement=dict(valid_until=1000))]
        bridge = Mock()
        bridge.take.return_value = True
        watch = Mock()
        watch.sample.side_effect = [False,True]
        async def commit(*args):
            self.saved['doc']['checkpoints'].append(dict(statement=dict(self.cp,height=4,block_id='Y')))
            return True
        with patch('service.consume',side_effect=commit), patch('service.validate_renewal',return_value=self.cp):
            self.assertTrue(asyncio.run(maintain(page,self.saved,self.stop,self.path,
                                                 watch=watch,exchange=bridge)))
        bridge.certified.assert_called_once_with(self.saved)
        self.assertEqual(page.evaluate.await_count,2)
        self.assertEqual(watch.sample.call_args.args,('ready',4))

    def test_restart_requires_authenticated_clean_tip(self):
        identity = dict(pins=dict(chain='TEST'))
        expected = dict(cid='a',pins=identity['pins'])
        write(self.path/'local-key',b'x'*32)
        write(self.path/'identity',raw(identity))
        body = dict(phase='clean',identity=identity,saved=dict(root='a',pins=identity['pins']))
        def status():
            return planned_restart(self.path,identity,expected,self.stop)
        publish(self.path,dict(body,phase='active'))
        with self.assertRaisesRegex(ValueError,'Unclean'):
            status()
        publish(self.path,body)
        self.assertEqual(status(),75)
        expected['cid']='b'
        with self.assertRaisesRegex(ValueError,'handoff'):
            status()
        expected['cid']='a'
        (self.path/'inbox').touch()
        with self.assertRaisesRegex(ValueError,'Unresolved'):
            status()
        (self.path/'STOP').touch()
        self.assertEqual(status(),0)
        (self.path/'STOP').unlink()
        self.stop.set()
        self.assertEqual(status(),0)
