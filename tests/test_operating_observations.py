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

class AssignedWork(unittest.TestCase):
    def setUp(self):
        from research.operational_sovereignty.observations import compare
        self.compare=compare
        keys=dict(method=METHODS[1],matched_workload_id='test',variant='a',interface_variant='checklist')
        self.item=dict(**keys,role='custodian',activity_ref='activity',unit='TEST',cost_period='one',
                       **{p+'_minutes':'1' for p in PHASES},one_off_external_cost='1',recurring_external_cost='2')
        self.out=dict(**keys,observation_period='period',assigned_work_items='10',attempted_work_items='8',
                      unattempted_items='2',eligible_items='10',attempted_eligible_items='8',
                      unresolved_eligibility='0',correct_timely_completions='8')

    def test_unserved_demand_and_distinct_units(self):
        second=dict(self.item,unit='CAD')
        for p in PHASES:second[p+'_minutes']=''
        r=self.compare([self.item,second],[self.out])[0]
        self.assertEqual((r['status'],r['timely_fraction'],r['person_minutes']),('HOLD','0.8','9'))
        self.assertEqual(len(r['cost_by_unit_period']),2)
        self.assertEqual(r,self.compare([second,self.item],[self.out])[0])
        with self.assertRaisesRegex(ValueError,'DUPLICATE_ACTIVITY'):
            self.compare([self.item,self.item],[self.out])

    def test_assigned_demand_not_invented(self):
        with self.assertRaisesRegex(ValueError,'IMPOSSIBLE_DEMAND'):
            self.compare([self.item],[dict(self.out,unattempted_items='1')])
        r=self.compare([self.item],[dict(self.out,eligible_items='9',unresolved_eligibility='1')])[0]
        self.assertIsNone(r['timely_fraction'])

    def test_first_result_survives_retry(self):
        a=dict(trial='T01',language='fr',participant_or_proxy='participant',method=METHODS[2],
            session_code='local',variant='a',item_id='item',first_attempt='oui',attempt_id='1',
            observation='test',false_success='oui')
        b=dict(a,first_attempt='non',attempt_id='2',prior_attempt_id='1',false_success='non')
        r=observe([a,b])[1]
        self.assertEqual((r['status'],r['counts']['assigned_items']),('FAIL',1))
        with self.assertRaisesRegex(ValueError,'FIRST_RESULT_CHANGED'):
            observe([a,dict(b,first_attempt='oui')])

    def test_period_and_contact_limits(self):
        with self.assertRaisesRegex(ValueError,'UNMATCHED'):
            self.compare([dict(self.item,observation_scope='earlier')],[self.out])
        r=self.compare([dict(self.item,required_routine_founder_contacts='0')],[self.out])[0]
        self.assertIsNone(r['contacts']['observed_assistance_contacts'])
        self.assertEqual(r['contacts']['required_routine_founder_contacts'],0)
        self.assertEqual(r['by_role']['custodian'],'9')

    def test_assisted_first_answer_is_separate(self):
        r=dict(trial='T01',session_code='group',language='en',variant='trial',method=METHODS[1],
               interface_variant='existing',participant_or_proxy='participant',observation='completed',
               first_attempt='yes',item_id='one',attempt_id='first',matched_workload_id='batch',
               first_action='held',first_answer_or_redacted_ref='coded',device='physical',help_required='yes',
               help_given='yes',consent_scope='record',edition='test',origin='test',installed_build='app',
               reviewer='external',critical_misunderstanding='no',unassisted_completion='yes',harmful_error='no',
               false_success='no',verified_state_ref='local',independently_reported_discrepancy='none')
        counts=observe([r])[0]['counts']
        self.assertEqual(counts.get('assistance_discrepancy'),1)
        self.assertNotIn('reported_unassisted',counts)
        self.assertIn('incomplete',observe([dict(r,item_id='',attempt_id='')])[0]['counts'])
        self.assertIn('reported_unassisted',observe([dict(r,help_required='no',help_given='no')])[0]['counts'])
        for name in ('critical_misunderstanding','harmful_error','false_success'):
            with self.subTest(name=name),self.assertRaisesRegex(ValueError,'INVALID_FLAG'):
                observe([dict(r,help_required='no',help_given='no',**{name:'unknown'})])

    def test_matched_return_after_session_and_device_replacement(self):
        a=dict(trial='T14',session_code='day1',language='en',variant='trial',method=METHODS[2],
               interface_variant='existing',participant_or_proxy='participant',observation='completed',
               first_attempt='yes',item_id='one',attempt_id='first',matched_workload_id='batch',
               first_action='held',first_answer_or_redacted_ref='coded',device='first',help_required='no',
               help_given='no',consent_scope='record',edition='test',origin='test',installed_build='app',
               reviewer='external',critical_misunderstanding='no',unassisted_completion='no',harmful_error='no',
               false_success='yes',verified_state_ref='local',independently_reported_discrepancy='none')
        b=dict(a,session_code='day2',device='new',first_attempt='no',attempt_id='second',
               prior_attempt_id='first',unassisted_completion='yes',false_success='no')
        result=observe([a,b])[26]
        counts=result['counts']
        self.assertEqual((counts['assigned_items'],counts['first_attempts'],counts['follow_up']),(1,1,1))
        self.assertEqual(result['status'],'FAIL')
        self.assertNotIn('reported_unassisted',counts)
        with self.assertRaisesRegex(ValueError,'BROKEN_ATTEMPT_CHAIN'):
            observe([a,dict(b,matched_workload_id='other')])
        with self.assertRaisesRegex(ValueError,'BROKEN_ATTEMPT_CHAIN'):
            observe([a,dict(b,first_attempt='yes',prior_attempt_id='')])
