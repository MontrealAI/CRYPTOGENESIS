"""Offline clock controls. No API, host admission or signer access."""
from http.client import RemoteDisconnected
from io import BytesIO, StringIO
from contextlib import redirect_stdout
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/"scripts/scale_test"))
import attempt_clock as ac
import route_stage as stage


def response(status, *rows):
    result = BytesIO(json.dumps(dict(total_count=len(rows),jobs=rows)).encode())
    result.status = status
    return result


class Clocks(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)/"output"
        self.enterContext(patch.dict(os.environ,GITHUB_REPOSITORY=ac.REPO,GITHUB_RUN_ATTEMPT="1",
            GITHUB_RUN_ID="49029348953",GITHUB_SHA="a"*40,GITHUB_JOB="produce",GITHUB_OUTPUT=str(self.out),
            TEST_CLOCK_GRANT="dummy-for-offline-tests"))
        self.conn = self.enterContext(patch.object(ac,"HTTPSConnection"))
        self.api = self.conn.return_value
        self.pause = self.enterContext(patch.object(ac,"sleep"))
        self.alarm = self.enterContext(patch.object(ac.signal,"alarm"))
        self.enterContext(patch.object(ac.signal,"signal"))
        self.first = dict(id=17,name="produce",run_id=49029348953,run_attempt=1,head_sha="a"*40,
                          labels=["ubuntu-24.04"],started_at="2026-01-01T00:00:00Z",status="in_progress")
        self.second = dict(self.first,id=19,name="replay",started_at="2026-01-01T05:00:00Z")

    def test_separate_role_clocks_and_no_reset(self):
        for row,epoch in [(self.first,1767225600),(self.second,1767243600)]:
            name = row["name"]
            os.environ.update(GITHUB_JOB=name,TEST_CLOCK_GRANT="dummy-for-offline-tests")
            self.api.getresponse.return_value=response(200,dict(row,other="unrelated"))
            with redirect_stdout(StringIO()):
                ac.main(name)
            self.assertNotIn("TEST_CLOCK_GRANT",os.environ)
            self.conn.assert_called_with("api.github.com",timeout=8)
            args,kw=self.api.request.call_args
            self.assertEqual(args,("GET","/repos/"+ac.REPO+"/actions/runs/49029348953/attempts/1/jobs?per_page=100"))
            self.assertEqual(kw["headers"]["Authorization"],"Bearer dummy-for-offline-tests")
            self.assertNotIn("unrelated",self.out.read_text())
            self.assertNotIn("dummy",self.out.read_text())
            key,value=self.out.read_text().splitlines()[-1].split("=",1)
            self.assertEqual(key,"record")
            os.environ["TEST_ATTEMPT_CLOCK"]=value
            with patch.object(ac,"time",return_value=epoch+2000):
                self.assertEqual(stage.clock(name),epoch)
            with patch.object(ac,"time",return_value=epoch-1),self.assertRaises(ValueError):
                stage.clock(name)

    def test_refuse_403_without_output_or_anonymous_fallback(self):
        self.api.getresponse.return_value=response(403)
        with self.assertRaisesRegex(SystemExit,"HTTP 403"):
            ac.main("produce")
        self.assertEqual(self.api.request.call_count,1)
        self.assertFalse(self.out.exists())
        self.assertNotIn("TEST_CLOCK_GRANT",os.environ)

    def test_no_redirect_rate_limit_or_extended_retry(self):
        for status in (301,302,303,307,308,401,403,404,429):
            self.api.reset_mock()
            self.api.getresponse.return_value=response(status)
            with self.assertRaises(ValueError):
                ac.fetch("produce","fixture")
            self.assertEqual(self.api.request.call_count,1)
        self.api.getresponse.side_effect=[response(502),response(503)]
        self.api.reset_mock()
        with self.assertRaises(ValueError):
            ac.fetch("produce","fixture")
        self.assertEqual(self.api.request.call_count,2)

    def test_transient_and_deadline(self):
        self.api.getresponse.side_effect=[RemoteDisconnected(),response(200,self.first)]
        self.assertEqual(ac.fetch("produce","fixture"),self.first)
        self.assertEqual(self.api.request.call_count,2)
        self.api.getresponse.side_effect=ac.Deadline()
        with self.assertRaisesRegex(SystemExit,"deadline"):
            ac.main("produce")
        self.assertEqual([c.args for c in self.alarm.call_args_list],[(20,),(0,)])
        self.assertFalse(self.out.exists())

    def test_unbound(self):
        for changes in (dict(run_id=1),dict(head_sha="c"*40),dict(run_attempt=2),
                        dict(status="completed"),dict(labels=["self-hosted"]),dict(name="replay"),
                        dict(started_at="invalid"),dict(id=0)):
            os.environ["TEST_ATTEMPT_CLOCK"]=json.dumps(dict(self.first,**changes))
            with self.assertRaises(ValueError):
                stage.clock("produce")
        for rows in ([],[self.first,self.first],[self.second]):
            self.api.getresponse.return_value=response(200,*rows)
            with self.assertRaises(ValueError):
                ac.fetch("produce","fixture")
        with self.assertRaises(ValueError):
            ac.fetch("produce","")
        for env in (dict(GITHUB_RUN_ATTEMPT="2"),dict(GITHUB_REPOSITORY="foreign"),dict(GITHUB_JOB="replay")):
            with patch.dict(os.environ,**env),self.assertRaises(ValueError):
                ac.fetch("produce","fixture")

    def test_both_template_and_rendered_scope(self):
        src=stage.WORKFLOW.read_text()
        for content in (src,stage.workflow(src,14)):
            self.assertEqual(content.count("TEST_CLOCK_GRANT:"),2)
            self.assertEqual(content.count("steps.jobclock.outputs.record"),2)
            self.assertEqual(content.count("id: jobclock"),2)
            self.assertIn("permissions:\n  contents: read\n  actions: read",content)
            for role in ("produce","replay"):
                self.assertEqual(content.count("python -ISB scripts/scale_test/attempt_clock.py "+role+"\n"),1)
