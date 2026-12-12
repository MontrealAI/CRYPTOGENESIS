"""Structural SQLite fixture only. No real signatures, host or qualification credit."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from vote_capture import capture, FAMILIES, PHASES


def blob(x): return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def signatures(role,kind): return {f:f'{role}/{kind}/{f}' for f in FAMILIES}
def packet(role,kind,tip):
    return dict(kind=kind,validator=role,round=0,proposal=tip,signatures=signatures(role,kind))


class Collector(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.roles=[f'v{i:02}' for i in range(25)]
        self.anchor=dict(chain_id='disposable-fixture',height=1,parent='parent',epoch=0,roster='roster')
        self.tip='proposal'
        self.seal={k:dict(round=0,proposal=self.tip,signatures={r:signatures(r,p) for r in self.roles[:17]})
                   for k,p in zip(('prevotes','precommits'),PHASES)}
        for role in self.roles:
            path=self.path(role); path.parent.mkdir()
            with closing(sqlite3.connect(path)) as db, db:
                db.executescript('CREATE TABLE anchor(id INTEGER PRIMARY KEY,data BLOB NOT NULL); CREATE TABLE peer_outbox(name TEXT PRIMARY KEY, record BLOB NOT NULL); CREATE TABLE votes(number INTEGER,phase INTEGER,proposal TEXT NOT NULL,signatures BLOB NOT NULL,PRIMARY KEY(number,phase));')
                db.execute('INSERT INTO anchor VALUES(1,?)',(blob(dict(fixture=self.anchor,validator=role)),))
                for i,p in enumerate(PHASES):
                    db.execute('INSERT INTO votes VALUES(0,?,?,?)',(i,self.tip,blob(signatures(role,p))))
                a=packet(role,'application',self.tip); del a['round']
                db.execute('INSERT INTO peer_outbox VALUES(?,?)',('application/None',blob(a)))
    def path(self,role): return self.root/role/'round-1.sqlite3'
    def edit(self,sql,args=(),role=None):
        with closing(sqlite3.connect(self.path(role or self.roles[-1]))) as db, db: db.execute(sql,args)
    def run_capture(self): return capture(self.root,self.anchor,self.roles,self.seal,self.tip,json.loads)
    def missing(self,data):
        return sum(len(set(self.roles)-set(self.seal[k]['signatures'])-{r for r,a in data.items() if any(x['kind']==p for x in a)}) for k,p in zip(('prevotes','precommits'),PHASES))
    def test_recovers_missing_without_modifying_journals(self):
        before={r:sha256(self.path(r).read_bytes()).hexdigest() for r in self.roles}
        data=self.run_capture()
        self.assertEqual(sum(len(a)-1 for a in data.values()),16)
        self.assertEqual(self.missing(data),0)
        self.assertEqual(before,{r:sha256(self.path(r).read_bytes()).hexdigest() for r in self.roles})
    def test_missing_remains_unresolved(self):
        self.edit('DELETE FROM votes WHERE phase=0')
        self.assertEqual(self.missing(self.run_capture()),1)
    def test_wrong_round_refused(self):
        self.edit('UPDATE votes SET number=1 WHERE phase=0')
        with self.assertRaises(ValueError): self.run_capture()
    def test_wrong_proposal_refused(self):
        self.edit('UPDATE votes SET proposal=? WHERE phase=0',('stale',))
        with self.assertRaises(ValueError): self.run_capture()
    def test_wrong_anchor_refused(self):
        self.anchor['parent']='other'
        with self.assertRaises(ValueError): self.run_capture()
    def test_wrong_family_refused(self):
        self.edit('UPDATE votes SET signatures=? WHERE phase=0',(blob({'ml-dsa-65':'x'}),))
        with self.assertRaises(ValueError): self.run_capture()
    def test_certificate_conflict_refused(self):
        self.seal['prevotes']['signatures'][self.roles[0]]=signatures('substituted','prevote')
        with self.assertRaises(ValueError): self.run_capture()
    def test_outbox_exact_duplicate_not_reexported(self):
        role=self.roles[-1]; self.edit('INSERT INTO peer_outbox VALUES(?,?)',('prevote/0',blob(packet(role,'prevote',self.tip))))
        self.assertEqual(sum(x['kind']=='prevote' for x in self.run_capture()[role]),1)
    def test_outbox_conflict_refused(self):
        role=self.roles[-1]; row=packet(role,'prevote',self.tip);row['signatures']=signatures('other','prevote')
        self.edit('INSERT INTO peer_outbox VALUES(?,?)',('prevote/0',blob(row)))
        with self.assertRaises(ValueError): self.run_capture()
    def test_redirected_journal_refused(self):
        path=self.path(self.roles[-1]);path.unlink();path.symlink_to(self.path(self.roles[0]))
        with self.assertRaises(ValueError): self.run_capture()

if __name__=='__main__': unittest.main()
