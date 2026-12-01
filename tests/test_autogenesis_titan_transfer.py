import unittest
from qualification.autogenesis_rsi.temporal_probe import availability as a
from qualification.autogenesis_rsi.research import benchmark as b
class MatchedInventorTests(unittest.TestCase):
    def test_graph_matches_exhaustive_reference(self):
        r=a.run()
        for c in r['cohorts'].values():
            arms=c['arms']
            g2,exact=arms['G2_temporal_dependency'],arms['conventional_complete']
            self.assertEqual([x['verified'] for x in g2['rows']],[x['verified'] for x in exact['rows']])
            self.assertEqual(g2['unsupported_requests'],0)
    def test_unavailable_evaluator_label(self):
        t=a.Task('hold',(a.Action('hidden',(),a.OUT,0,0,'evaluation'),),3,5,1,True)
        self.assertEqual(a.g1(t),())
        self.assertEqual(a.g2(t),())
        self.assertEqual(a.exact(t),())
    def test_overflow_and_json_code_refused(self):
        for s in ['{"generators":[[[13,0,0,0,0]]]}','{"generators":[]}', '{"script":"print(9)"}']:
            with self.assertRaises(ValueError):b.parse(s)
    def test_both_source_oracles_agree_on_fresh_probes(self):
        for dom in b.DOM:
            rows=b.corpus(dom,1001,True)
            for uid,d,variant,scale,q in rows:
                x=b.test_input(uid,scale,b.base()[uid%16],0)
                self.assertEqual(b.oracle(d,x,q),b.actual(d,x,q,0))
if __name__=='__main__':unittest.main()
