"""Schedule, custody and semantic refusal controls. No credentials required."""
from copy import deepcopy
from itertools import islice
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import batch
from common import c, encode, loads, placement, schedule, validate, workload
from service import Journal
from verify import replay


class Admission(unittest.TestCase):
    def test_ladder(self):
        cells = list(islice(batch.programme('lab'),19))
        self.assertEqual([x['p']['n'] for x in cells[12:]],[64,128,256,512,1024,2048,4096])
        self.assertEqual([len(x['p']['nodes']) for x in cells[:3]],[5,25,1])
        self.assertEqual(len(list(schedule(cells[12]['p'],workload('compact',1)[0]))),158)

    def test_offers(self):
        cells = list(islice(batch.programme('ubuntu'),48))
        for i in range(12,48,3):
            group = cells[i:i+3]
            self.assertEqual({len(x['p']['nodes']) for x in group},{1,5,25})
            rows = [workload(x['kind'],x['repeat']) for x in group]
            self.assertEqual(rows[0],rows[1])
            self.assertEqual(rows[1],rows[2])

    def test_companion(self):
        cells = list(islice(batch.programme('ubuntu'),73))
        self.assertEqual(cells[-1]['p']['n'],64)
        for cell in cells[48:-1]:
            p = cell['p']
            self.assertEqual(len(p['nodes']),len(p['workers']))
            self.assertIn(len(p['nodes']),(1,5))
            self.assertTrue(all(a==b for a,b in p['routes'].values()))

    def test_independent_placement(self):
        p = placement(64,5,13,7)
        p['routes']['validator-0000'] = [2,8]
        validate(p)
        p['nodes'][0]['site'] = 'remote'
        with self.assertRaises(ValueError):
            validate(p)

    def test_bad_routes(self):
        for route in ([1,25],[0,False],[-1,0],[0],[25,0]):
            with self.subTest(route=route), self.assertRaises(ValueError):
                p = placement(25,5,25)
                p['routes']['validator-0000'] = route
                validate(p)

    def test_journal(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            j = Journal(root,'r',{})
            try:
                j.bind('test')
                with self.assertRaises(FileExistsError):
                    Journal(root,'r',{})
                with self.assertRaises(ValueError):
                    j.decide(1,'precommit','A',lambda:{})
                self.assertEqual(j.decide(1,'prevote','A',lambda:{'stored':1}),{'stored':1})
                j.saved = j.inventory()
                j.open()
                self.assertEqual(j.decide(1,'prevote','A',lambda:self.fail('signed twice')),{'stored':1})
                for h,phase,tip in ((0,'prevote','A'),(1,'prevote','B'),(1,'application','A'),
                                    (2,'prevote','B')):
                    with self.subTest(h=h,phase=phase), self.assertRaises(ValueError):
                        j.decide(h,phase,tip,lambda:self.fail('invalid signing'))
            finally:
                j.db.close()
                j.guard.close()


def mutations(source):
    """Each modification gets a fresh inventory so semantic checks must reject it."""
    with TemporaryDirectory() as folder:
        path = Path(folder)
        files = {f.name:f.read_bytes() for f in source.iterdir()}
        for name,raw in files.items():
            (path/name).write_bytes(raw)
        baseline = replay(path)
        if baseline['nodes']!=5 or baseline['kind']!='fault':
            raise ValueError('use a five-node fault arm')
        def reject(name,raw,reason):
            (path/name).write_bytes(raw)
            try:
                replay(path)
            except (ValueError,KeyError,TypeError):
                print('rejected',reason)
            else:
                raise AssertionError('accepted '+reason)
            finally:
                (path/name).write_bytes(files[name])
        lines = files['blocks.jsonl'].splitlines(keepends=True)
        first = loads(lines[0])
        def mutate(index,op,reason):
            row = loads(lines[index])
            op(row)
            reject('blocks.jsonl',b''.join(lines[:index]+[encode(row)+b'\n']+lines[index+1:]),reason)
        for phase in ('prevote','precommit','application'):
            mutate(0,lambda x:x['votes'][phase].pop('validator-0024'),'missing extra '+phase)
            mutate(0,lambda x:x['votes'][phase]['validator-0000'].pop('slh-dsa-sha2-128f'),'missing family '+phase)
        mutate(0,lambda x:x['votes']['application'].update({'validator-0024':
               first['votes']['application']['validator-0001']}),'substituted non-quorum signature')
        mutate(0,lambda x:x['states'][0].__setitem__(1,0),'changed replica')
        mutate(0,lambda x:x['workers'].update({'validator-0000':0}),'changed signer')
        mutate(0,lambda x:x['included'].pop(),'short certificate')
        mutate(0,lambda x:x['anchor'].update(parent='stale'),'wrong parent')
        mutate(0,lambda x:x['body'].update(state_root='wrong'),'changed execution')
        reject('blocks.jsonl',b''.join(lines[:-1]),'missing refund')
        reject('blocks.jsonl',lines[0]+b''.join(lines),'repeated block')
        end = loads(files['finish.json'])
        for field in ('halted','rejoined','withheld','retry'):
            bad = deepcopy(end)
            bad['fault'][field] = []
            reject('finish.json',encode(bad),'missing fault '+field)
        bad = deepcopy(end)
        bad['journals'][0]['validator-0000'].pop()
        reject('finish.json',encode(bad),'missing journal record')


if __name__=='__main__':
    if len(sys.argv)==2:
        mutations(Path(sys.argv.pop()))
    unittest.main(verbosity=2)

