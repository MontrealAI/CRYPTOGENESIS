"""Regression checks for the viewing build. No live writer or network required."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from audit import classify, PILOT, SHOW
from session import Window, host
from unittest.mock import AsyncMock, patch


class Viewing(unittest.IsolatedAsyncioTestCase):
    async def test_pointer_only_for_view(self):
        for pilot in [False, True]:
            link=Window(None,'https://test.invalid',None)
            link.post=AsyncMock()
            link.pilot=pilot
            with patch.object(host.Link,'publish',new_callable=AsyncMock):
                await link.publish({},'bootstrap',None)
                await link.publish({},'visitor',None)
            if pilot:
                link.post.assert_not_awaited()
            else:
                link.post.assert_awaited_once_with('standby',{})

    async def test_scopes_have_distinct_digests(self):
        link=Window(None,'https://test.invalid',None)
        link.post=AsyncMock()
        with patch('time.time',return_value=1000):
            link.pilot=True
            one=await link.start({},55)
            link.pilot=False
            two=await link.start({},55)
        self.assertNotEqual(one,two)

    def test_headroom(self):
        link=SimpleNamespace(entries=[None]*20,until=2200001,checkpoint_expiry=2200001)
        self.assertEqual(len(SHOW),20)
        self.assertNotEqual(PILOT,SHOW)
        self.assertIsNone(host.start_hold(link,1000,20,20,4))
        self.assertTrue(host.start_hold(link,1000,20,20,3))
        self.assertTrue(host.start_hold(link,1000,20,21,4))
        self.assertTrue(host.start_hold(link,1001,20,20,4))

    def test_no_unrelated_jobs(self):
        with self.assertRaises(ValueError):
            classify(dict(kind='compute',payload={'action':'job_settle','input':{'job':'other'}}))

    def test_no_foreign_payment(self):
        with self.assertRaises(ValueError):
            classify(dict(kind='transfer',actor='guest-abc',payload={'amount':7,'to':'alice'}))


if __name__=='__main__':
    unittest.main()
