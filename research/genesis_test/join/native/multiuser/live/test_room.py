import json,unittest,hashlib
from pathlib import Path
from exercise import SHOW,PILOT
root=Path(__file__).parent
def read(file):return json.loads((root/file).read_bytes())
class Room(unittest.TestCase):
    def test_retained(self):
        for filename,height,escrow in [('field1-check',5,40),('field4-check',7,40),('field5-check',10,40),('field6-check',5,40),('native-check',12,0)]:
            r=read('evidence/'+filename+'.json')
            self.assertEqual(len(r['events']),height)
            self.assertEqual(r['escrow'],escrow)
            self.assertEqual(sum(b for b,n in r['accounts'].values())+escrow,10000)
            self.assertEqual(len({e['tx'] for e in r['events']}),height)
            self.assertTrue(all(len(e['signers'])>=3 for e in r['events']))
    def test_build(self):
        files=read('evidence/hosted.json')
        operator=read('evidence/operator.json')
        for file,digest in files.items():
            if file.startswith('client/'):
                self.assertEqual(operator[file[7:]],digest)
                self.assertNotIn(file.split('/')[-1],['lab.js','lab.html','fixture.py','fixture.js'])
        for engine in ('chromium','webkit'):
            if not (root/'../inherit/journey/evidence').exists():self.skipTest('need full PR 200 checkout')
            r=read('../inherit/journey/evidence/'+engine+'-comparison.json')
            self.assertEqual(r['browserDigest'],r['nativeDigest'])
            self.assertEqual(r['differences'],[])
            self.assertTrue(r['limit']['abstained'])
            self.assertEqual(r['worker'],files['client/worker.js'])
            self.assertEqual(r['strict'],files['client/strict.py'])
            history=read('../inherit/journey/evidence/'+engine+'-history.json')
            self.assertGreaterEqual(history['cold']['height'],256)
            self.assertEqual(history['cold']['found']['height'],5)
    def test_sequence(self):
        self.assertEqual(len(SHOW),20)
        self.assertNotEqual(SHOW,PILOT)
        self.assertEqual(SHOW.count('job_settle'),1)
        self.assertLess(SHOW.index('job_submit'),SHOW.index('replace'))
        self.assertLess(SHOW.index('replace'),SHOW.index('job_settle'))
        self.assertLess(SHOW.index('job_settle'),SHOW.index('growth'))
