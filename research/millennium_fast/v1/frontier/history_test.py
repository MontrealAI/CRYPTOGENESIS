"""Offline positive and refusal cases, including a simulated immutable API read."""
from base64 import b64encode
from copy import deepcopy
from importlib.util import spec_from_file_location,module_from_spec
import json
from pathlib import Path
import unittest
from unittest.mock import patch
here=Path(__file__).resolve().parent
spec=spec_from_file_location('history',here/'history.py')
h=module_from_spec(spec);spec.loader.exec_module(h)
live=json.loads(h.LOG.read_bytes())
a,b,c=h.NAMES
def paper(identifier):return dict(source='arxiv',ref=identifier,decision='watch')
def packet(**items):return h.canonical(dict({'schema':h.SCHEMA,a:[],b:[]},**items))
def hold(*ids):return h.canonical(dict(schema=h.HOLD_SCHEMA,canonical_reference_sha256=[h.digest(('arxiv:'+x).encode()) for x in ids]))
def api_blob(path,raw):return dict(type='file',path=path,encoding='base64',content=b64encode(raw).decode(),size=len(raw),sha=h.blob(raw))
class Tests(unittest.TestCase):
    def test_snapshot(self):
        self.assertEqual(h.validate(live),h.HEAD)
        self.assertEqual([len(live[-1]['streams'][name]) for name in h.NAMES],[4,3,0])
        self.assertEqual(len(set().union(*(x['decisions'] for x in live))),9)
    def test_filter(self):
        # Synthetic disconnected references for parser tests only.
        r=packet(**{a:[paper('9901.00001v2'),paper('9901.00002v1')],b:[paper('9901.00002v3')],
                    c:[paper('9901.00003v1')],'living-atlas':[paper('9901.00004v1')]})
        streams,d=h.filtered(r,h.parse_holds(hold('9901.00001')))
        self.assertEqual(streams,{a:['9901.00002v1'],b:[],c:['9901.00003v1']})
        self.assertEqual(set(d),set(streams[a]+streams[c]))
    def test_same_feed_duplicate(self):
        with self.assertRaises(ValueError):h.parse_inbox(packet(**{a:[paper('9901.00001v2'),paper('9901.00001v1')]}))
    def test_bad_versions_and_fields(self):
        for item in (paper('9901.00001'),paper('9901.00001v0'),dict(paper('9901.00001v1'),note='no'),dict(paper('9901.00001v1'),decision='approved')):
            with self.subTest():
                with self.assertRaises(ValueError):h.parse_inbox(packet(**{a:[item]}))
    def test_duplicate_json(self):
        with self.assertRaises(ValueError):h.parse_inbox(b'{"schema":1,"schema":2}')
    def test_changed_chain(self):
        for index,field,value in [(0,'previous','a'*64),(-1,'digest','b'*64),(1,'observed','2020-01-01T00:00:00Z'),
                                  (2,'source_sha256','c'*64),(2,'sha',live[0]['sha']),(4,'extra','text')]:
            rows=deepcopy(live);rows[index][field]=value
            with self.subTest(field=field):
                with self.assertRaises(ValueError):h.validate(rows)
        with self.assertRaises(ValueError):h.validate(live[:-1])
    def test_rehashed_untrusted_tail(self):
        rows=deepcopy(live);x=rows[-1];x['source_sha256']='e'*64;del x['digest'];x['digest']=h.digest(h.canonical(x))
        with self.assertRaises(ValueError):h.validate(rows)
    def test_changed_policy(self):
        with self.assertRaises(ValueError):h.validate(live,holds=h.parse_holds(hold('2612.27619')))
    def test_bad_blob(self):
        def bad(_):return dict(api_blob(h.INBOX,b'{}'),sha='0'*40)
        with self.assertRaises(ValueError):h.content(bad,'e'*40,h.INBOX)
    def test_manual_intake(self):
        policy='e'*40;start='1'*40;new='2'*40;mock=b'parser fixture';contents={start:packet(),new:packet(**{c:[paper('9901.00002v1')]})}
        with patch.object(h,'PARSER_HASH',h.digest(mock)):
            first=h.record(h.ZERO,start,'2026-01-01T00:00:00Z',contents[start],policy,hold())
            def api(path):
                if path.startswith('branches/'):
                    branch=path.split('/')[1]
                    return dict(name=branch,commit=dict(sha=policy if branch=='main' else new))
                if path.startswith('commits?'):
                    return [dict(sha=new,commit=dict(committer=dict(date='2026-01-02T00:00:00Z'))),dict(sha=start)]
                file,rev=path[len('contents/'):].split('?ref=')
                if file==h.INBOX:return api_blob(file,contents[rev])
                return api_blob(file,mock if file==h.PARSER else hold())
            rows=h.sync([first],new,api,first['digest'])
            self.assertEqual(rows[0],first);self.assertEqual(rows[1]['streams'][c],['9901.00002v1'])
            self.assertEqual(h.sync(rows,'latest',api,rows[-1]['digest']),rows)
            with self.assertRaises(ValueError):h.sync([first],start,api,first['digest'])
            def moved(path):
                moved.n+=path=='branches/main'
                return dict(name='main',commit=dict(sha='7'*40)) if path=='branches/main' and moved.n==2 else api(path)
            moved.n=0
            with self.assertRaises(ValueError):h.sync([first],new,moved,first['digest'])
if __name__=='__main__':unittest.main()
