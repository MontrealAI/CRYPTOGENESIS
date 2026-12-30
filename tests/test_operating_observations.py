"""Public fictional observations. Never an independent disposition."""
import unittest
from research.operational_sovereignty.observations import METHODS,PHASES,ROLES,measure,observe


class Accounting(unittest.TestCase):
    def setUp(self):
        self.work=[dict(role=r,method=METHODS[0],matched_workload_id='test',
                        **{k+'_minutes':'1' for k in PHASES},required_routine_founder_contacts='1') for r in ROLES]
        self.result=[dict(method=METHODS[0],matched_workload_id='test',correct_timely_completions='6',
                          other_critical_errors='0',duplicate_effects='0',false_finality='0')]

    def total(self):
        return measure(self.work,self.result)[METHODS[0]]

    def test_counts_all_roles_and_no_approval(self):
        r=self.total()
        self.assertEqual((r['person_minutes'],r['minutes_per_completion'],r['status']),('72','12','HOLD'))

    def test_unobserved_cannot_be_free(self):
        self.work[-1]['setup_minutes']=''
        self.assertIsNone(self.total()['person_minutes'])

    def test_no_completion_no_denominator(self):
        self.result[0]['correct_timely_completions']='0'
        self.assertIsNone(self.total()['minutes_per_completion'])

    def test_no_double_count(self):
        self.work.append(self.work[0])
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):
            self.total()

    def test_no_false_finality(self):
        self.result[0]['false_finality']='1'
        self.assertEqual(self.total()['status'],'FAIL')

    def test_proxy_is_never_participant(self):
        r=observe([dict(trial='T01',observation='test',language='fr-CA',participant_or_proxy='proxy')])
        self.assertEqual(len(r),40)
        self.assertEqual(r[1]['counts'],{'excluded_or_proxy':1})
        self.assertTrue(all(c['status']=='HOLD' for c in r))

    def test_negative_expense_of_time(self):
        self.work[1]['routine_minutes']='-1'
        with self.assertRaisesRegex(ValueError,'INVALID_MEASUREMENT'):
            self.total()

    def test_incomplete_records_cannot_hide_reported_harm(self):
        self.result[0]['duplicate_effects']='1'
        self.work.pop()
        self.assertEqual(self.total()['status'],'FAIL')
        r=observe([dict(trial='T01',observation='test',language='fr-CA',participant_or_proxy='participant',
                        session_code='alpha',variant='test',false_success='oui')])
        self.assertEqual(r[1]['status'],'FAIL')
        self.assertEqual(r[1]['counts']['incomplete'],1)
