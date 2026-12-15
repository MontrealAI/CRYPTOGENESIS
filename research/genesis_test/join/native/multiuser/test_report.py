"""Run on certified prefixes in proofs.zip. Never opens a signer."""
import json, tempfile, zipfile, unittest
from pathlib import Path
from payment_report import report

root=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_bytes())
class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import hashlib
        pack=root/'proofs.zip'
        if hashlib.sha256(pack.read_bytes()).hexdigest()!='25f6572ffcd64641d9f6995047ae32cdb25cd461416e1f8f6b0e81b1ac80ea28':
            raise ValueError('untrusted pack')
        cls.tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        with zipfile.ZipFile(pack) as z:z.extractall(cls.tmp.name)
        cls.raw=Path(cls.tmp.name)
        cls.a=read(root/'phone2/bootstrap.json')
        cls.m=read(root/'phone2/verified.json')
    def test_every_transfer_and_account(self):
        for prefix,d in [('prior',root),('overlap',root/'phone2')]:
            v=read(d/'verified.json')
            a=read(d/'bootstrap.json')
            result=report(self.raw/prefix,v['root'],a,tip=v['tip'])
            self.assertEqual(v['height'],result['height'])
            self.assertEqual(result['liveQuorum'],'unobserved')
            self.assertEqual([x['settlement'] for x in result['activity'] if x['kind']=='transfer'],
                             [x['settlement'] for x in v['transfers']])
            addresses=set(x['recipient'] for x in result['activity'] if x['kind']=='sponsor_account')
            for name in addresses:
                q=report(self.raw/prefix,v['root'],a,account=name)
                outgoing=[tx for tx in q['activity'] if tx['sender']==name]
                received=[tx['amount'] for tx in q['activity'] if tx['recipient']==name]
                self.assertEqual(q['balanceAndNonce'],[sum(received)-sum(tx['amount']+tx['fee'] for tx in outgoing),len(outgoing)])
    def test_unknown_at_earlier_height(self):
        m=read(root/'phone2/identical.json')
        tx=self.m['transfers'][-1]
        for key,state in [(m[-1]['root'],'unknown at supplied head'),(self.m['root'],'Finalized')]:
            r=report(self.raw/'overlap',key,self.a,txid=tx['id'])
            self.assertEqual(r['observed'],state)
            if state=='Finalized':self.assertEqual(r['activity'][0]['receiptCID'],tx['receipt'])
            else:self.assertEqual(r['activity'],[])
    def test_fail_closed(self):
        p=self.raw/'overlap'
        for kw in [dict(tip='wrong'),dict(txid='bad'),dict(budget=200),dict(account='unknown')]:
            with self.assertRaises(ValueError):report(p,self.m['root'],self.a,**kw)
        for k in ['chain','pin','head','tip']:
            with self.assertRaises(ValueError):report(p,self.m['root'],{**self.a,k:'wrong'})
if __name__=='__main__':unittest.main(verbosity=2)
