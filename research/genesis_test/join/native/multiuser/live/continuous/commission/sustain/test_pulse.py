"""Exercise the emitted TEST pulse against controlled asynchronous responses."""
import ast
import asyncio
import os
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from pulse import candidate


class TestPulse(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        with self.assertRaises(ValueError):
            candidate(DATA+b' ')
        module=ast.parse(candidate(DATA))
        selected=[f for f in module.body if getattr(f,'name',None) in ('require','quorum_pulse')]
        self.assertEqual(len(selected),2)
        scope=dict(asyncio=asyncio,os=os)
        exec(compile(ast.Module(body=selected,type_ignores=[]),'pulse','exec'),scope)
        self.pulse=scope['quorum_pulse']
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder=Path(folder.name)
        self.closed=asyncio.Event()
        self.exchange=SimpleNamespace(close=Mock(side_effect=self.closed.set),inbox=self.folder/'offer')
        self.calls=[]

    async def run_case(self, tips, *, late=True, stuck=False):
        async def read(query):
            self.calls.append(query)
            if late:
                await self.closed.wait()
            if stuck:
                await asyncio.Event().wait()
            return tips
        try:
            return await self.pulse(SimpleNamespace(evaluate=read),self.exchange,self.folder,'certified',
                                    deadline=.01 if late else 2,grace=.02 if stuck else 2)
        finally:
            self.assertEqual(self.calls,["call(active,'ping_seat')"])
            self.assertEqual(self.exchange.close.call_count,int(late))

    async def test_controller_stall(self):
        import time
        async def blocked(query):
            time.sleep(.06)
            return ["certified"]*3
        self.assertFalse(await self.pulse(SimpleNamespace(evaluate=blocked),self.exchange,
                                          self.folder,"certified",deadline=.01,grace=1))
        self.exchange.close.assert_called_once()

    async def test_controller_stall_beyond_grace(self):
        import time
        async def blocked(query):
            time.sleep(.06)
            return ["certified"]*3
        with self.assertRaises(TimeoutError):
            await self.pulse(SimpleNamespace(evaluate=blocked),self.exchange,
                             self.folder,"certified",deadline=.01,grace=.01)
        self.exchange.close.assert_called_once()

    async def test_timely(self):
        self.assertTrue(await self.run_case(['certified']*3,late=False))

    async def test_late_matching_can_only_stop(self):
        self.assertFalse(await self.run_case(['certified']*3))

    async def test_late_conflict(self):
        with self.assertRaises(ValueError):
            await self.run_case(['certified']*2+['unknown'])

    async def test_missing_seat(self):
        with self.assertRaises(ValueError):
            await self.run_case(['certified']*2,late=False)

    async def test_stuck(self):
        with self.assertRaises(TimeoutError):
            await self.run_case([],stuck=True)

    async def test_offer(self):
        self.exchange.inbox.touch()
        with self.assertRaises(ValueError):
            await self.run_case(['certified']*3)
        self.assertTrue(self.exchange.inbox.exists())

    async def test_inbox(self):
        (self.folder/'inbox').touch()
        with self.assertRaises(ValueError):
            await self.run_case(['certified']*3)


if __name__=='__main__':
    DATA=Path(sys.argv.pop(1)).read_bytes()
    unittest.main()
