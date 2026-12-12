"""Read-only diagnostics with no signers and no validator launches."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import telemetry as t
import authority as a


class Telemetry(TestCase):
    def setUp(self):
        self.a=dict(at_ns=10,affinity=[7,8],cpu=dict(cpu7=[0]*8,cpu8=[0]*8),
                    group_psi_some_us=2,host_psi_some_us=3,controller_schedstat=[10,1,2],
                    cpu_self_children_us=1,levels=[dict(inode=10,quota='max 100000',
                        usage_usec=10,nr_throttled=2,throttled_usec=3)])
        self.b=deepcopy(self.a)
        self.b['cpu']={k:[1,0,0,99,0,0,0,0] for k in self.a['cpu']}
        self.b['at_ns']+=1000000000
        self.top={str(k):dict(core_id=k,physical_package_id=0,thread_siblings_list=[k,k+8])
                  for k in (7,8)}

    def issues(self):
        return t.interval(self.a,self.b,self.top,self.top)['telemetry_issues']

    def test_valid_no_dispatch(self):
        report=t.interval(self.a,self.b,self.top,self.top)
        self.assertEqual(report['telemetry_issues'],[])
        self.assertFalse(report['dispatch'] or report['scored'])
        self.assertEqual(t.cpulist('0-1,3,5-6'),[0,1,3,5,6])

    def test_topology(self):
        self.top['8']['thread_siblings_list']=[7,8]
        self.assertTrue(self.issues())
        self.top['8']['thread_siblings_list']=None
        self.assertTrue(self.issues())

    def test_missing(self):
        for field in ('controller_schedstat','group_psi_some_us','host_psi_some_us','levels'):
            with self.subTest(field=field):
                with patch.dict(self.b,{field:[] if field=='levels' else None}):
                    self.assertTrue(self.issues())

    def test_assignment_and_clock(self):
        for bad in (dict(affinity=[7]),dict(at_ns=8),dict(cpu={}),dict(host_psi_some_us=1)):
            with patch.dict(self.b,bad):
                self.assertTrue(self.issues())

    def test_throttle(self):
        for k,v in {'throttled_usec':6,'nr_throttled':1,'quota':'1 100','inode':42}.items():
            with patch.dict(self.b['levels'][0],{k:v}):
                self.assertTrue(self.issues())

    def test_stop_before_driver(self):
        with TemporaryDirectory() as d, patch.object(t,'observe_idle',return_value={
                'measurement':{'telemetry_issues':['no telemetry']}}):
            path=Path(d)/'retained'
            with self.assertRaises(ValueError), t.watch(None,1,[],Path(d)/'trace',path):
                self.fail('driver entered')
            self.assertEqual(json.loads(path.read_bytes())['event'],'before')


class Custody(TestCase):
    def test_pair_integrity(self):
        class Reader:
            def verify(self,family,key,sig,msg):
                return sig=='valid' and msg==b'bound'
        p=dict(threshold=2,keys={k:'public' for k in a.FAMILIES})
        sig={k:'valid' for k in a.FAMILIES}
        a.seal(Reader(),p,sig,b'bound')
        for k in a.FAMILIES:
            for bad in ({k:'valid'},dict(sig,**{k:'invalid'})):
                self.assertRaises(ValueError,a.seal,Reader(),p,bad,b'bound')
        self.assertRaises(ValueError,a.seal,Reader(),p,sig,b'other')

    def test_quorum(self):
        roster={str(i):{} for i in range(5)}
        for seats in (['0','1','2'],['0','1','2','5'],list(roster)):
            self.assertRaises(ValueError,a.verify_group,None,roster,{s:{} for s in seats},b'',True)

    def test_expected_h42_is_not_evidence(self):
        report=json.loads((HERE/'authority.json').read_bytes())
        self.assertFalse(report['signer_access'] or report['full_state_reexecution'])
        self.assertEqual(report['totals']['blocks'],204)
        for result in report['results']:
            self.assertFalse(result['authorizes_restart'] or result['complete_journal_continuity'])
        chains=report['results'][1]['chains']
        for row in chains:
            self.assertFalse(row['h42_journal_evidence_available'])
            self.assertEqual(row['h42_expected_round_zero_only'],a.voters(row['roster_policy_sha256'],42))
            self.assertEqual(len(row['certified_job_journal_assignments']),14)
        self.assertEqual([(r['transit'],r['escrow']) for r in report['results']],[(23,0),(0,60),(0,0)])


if __name__=='__main__':
    main()
