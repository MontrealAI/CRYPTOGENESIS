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

    def test_burden_across_roles_and_shared_cost_units(self):
        work=[dict(self.item,role=role,activity_ref=str(i),one_off_external_cost='1.50',
                   recurring_external_cost='0',required_routine_founder_contacts='0')
              for i,role in enumerate(ROLES)]
        out=dict(self.out,assigned_work_items='6',attempted_work_items='5',
                 unattempted_items='1',eligible_items='5',attempted_eligible_items='4',
                 unresolved_eligibility='1',correct_timely_completions='3',
                 fixed_person_minutes='8',variable_person_minutes='56',
                 renewal_or_step_person_minutes='8',elapsed_minutes='312')
        r=self.compare(work,[out])[0]
        self.assertEqual((r['person_minutes'],r['minutes_per_assignment'],
                          r['minutes_per_completion'],r['elapsed_minutes']),('72','12','24','312'))
        self.assertEqual(set(r['by_role']),set(ROLES))
        self.assertEqual(set(r['by_stage'].values()),{'8'})
        self.assertEqual(r['contacts']['required_routine_founder_contacts'],0)
        self.assertIsNone(r['timely_fraction'])
        self.assertEqual(r['cost_by_unit_period'][0]['one_off_external_cost'],'12.00')
        self.assertEqual(r['cost_by_unit_period'][0]['recurring_external_cost'],'0')
        with self.assertRaisesRegex(ValueError,'PERSON_TIME_DISAGREEMENT'):
            self.compare(work,[dict(out,variable_person_minutes='55')])

    def test_missing_cost_is_independent_of_elapsed_time_and_labour(self):
        r=self.compare([dict(self.item,one_off_external_cost='')],[self.out])[0]
        self.assertEqual(r['person_minutes'],'9')
        self.assertIsNone(r['elapsed_minutes'])
        self.assertIsNone(r['by_role']['Founder'])
        self.assertIsNone(r['cost_by_unit_period'][0]['total'])
        self.assertIsNone(r['cost_by_unit_period'][0]['per_completion'])
        self.assertEqual(r['incomplete_cost_rows'],1)
        r=self.compare([self.item],[dict(self.out,correct_timely_completions='0')])[0]
        self.assertIsNone(r['minutes_per_completion'])
        self.assertIsNone(r['cost_by_unit_period'][0]['per_completion'])

    def test_spend_without_person_time_and_missing_demand(self):
        r=self.compare([dict(self.item,exit_minutes='')],[dict(self.out,assigned_work_items='')])[0]
        self.assertIsNone(r['person_minutes'])
        self.assertIsNone(r['minutes_per_assignment'])
        self.assertIsNone(r['timely_fraction'])
        self.assertEqual(r['cost_by_unit_period'][0]['total'],'3')
        with self.assertRaisesRegex(ValueError,'IMPOSSIBLE_DEMAND'):
            self.compare([self.item],[dict(self.out,eligible_items='4',assigned_work_items='')])

    def test_reported_evidence_is_not_a_verified_result(self):
        a=dict(trial='T14',session_code='day1',language='en',variant='trial',method=METHODS[2],
               interface_variant='existing',participant_or_proxy='participant',observation='completed',
               first_attempt='yes',item_id='one',attempt_id='first',matched_workload_id='batch',
               first_action='held',first_answer_or_redacted_ref='coded',device='first',help_required='no',
               help_given='no',consent_scope='record',edition='test',origin='test',installed_build='app',
               reviewer='external',critical_misunderstanding='no',unassisted_completion='yes',harmful_error='no',
               false_success='no',verified_state_ref='local',independently_reported_discrepancy='none',
               first_action_correct='yes',first_action_seconds='0',eligible='yes',eligibility_basis_ref='basis',
               due_utc='2030-01-02T00:00:00Z',completion_utc='2030-01-01T19:00:00-05:00',
               independent_correctness='yes',correct_and_timely='yes',first_critical_error='no')
        b=dict(a,session_code='day2',device='new',first_attempt='no',attempt_id='next',
               prior_attempt_id='first',recovery_seconds='37')
        result=observe([a,b])[26]
        self.assertEqual(result['status'],'HOLD')
        self.assertEqual(result['counts']['reported_correct_timely_items'],1)
        self.assertEqual(result['counts']['reported_correct_first_actions'],1)
        self.assertEqual(result['reported_times']['recovery_seconds'],dict(samples=1,total='37'))
        self.assertEqual(result['reported_times']['first_action_seconds'],dict(samples=1,total='0'))
        for change in [dict(completion_utc=''),dict(independent_correctness='no'),
                       dict(completion_utc='2030-01-02T00:00:01Z')]:
            r=observe([dict(a,**change)])[26]
            self.assertEqual(r['counts']['unconfirmed_completion'],1)
            self.assertNotIn('reported_correct_timely_items',r['counts'])
        r=observe([dict(a,first_critical_error='oui'),b])[26]
        self.assertEqual(r['status'],'FAIL')
        self.assertNotIn('reported_correct_first_actions',r['counts'])
        r=observe([a,dict(b,origin='other')])[26]
        self.assertEqual(r['counts']['origin_discrepancy'],1)
        self.assertEqual(r['counts']['unconfirmed_completion'],1)

    def test_role_total_sheet_matches_its_detailed_equivalent(self):
        work=[dict(self.item,role=role,activity_ref='') for role in ROLES]
        totals=self.compare(work,[self.out])[0]
        details=self.compare([dict(row,activity_ref=str(i)) for i,row in enumerate(work)],[self.out])[0]
        self.assertEqual(totals.pop('work_basis'),'ROLE_TOTALS')
        self.assertEqual(details.pop('work_basis'),'ACTIVITIES')
        self.assertEqual(totals,details)
        self.assertEqual(totals['person_minutes'],'72')
        missed=self.compare([dict(row,renewal_minutes='') for row in work],[self.out])[0]
        self.assertIsNone(missed['person_minutes'])
        self.assertIsNone(missed['by_stage']['renewal'])
        self.assertEqual(missed['by_stage']['exit'],'8')
        unresolved=self.compare(work,[dict(self.out,eligible_items='9',unresolved_eligibility='1')])[0]
        self.assertIsNone(unresolved['timely_fraction'])
        self.assertIsNotNone(unresolved['known_eligible_fraction'])


class Recorder(unittest.TestCase):
    def setUp(self):
        from research.operational_sovereignty.observations import event_summary
        self.project=event_summary
        self.events=[]
        for item in ('a','b'):
            self.put('assign',item=item,eligible='yes')
        self.put('start',item='a',attempt='one',assisted=True)
        self.put('start',item='a',attempt='two',assisted=False)
        self.put('outcome',item='a',attempt='two',status='timely',proof='p')
        self.put('effect',item='a',effect='f',proof='v')
        self.data=dict(schema='R318-service-v1',workload='lab',method=METHODS[0],
                       complete_roles=list(ROLES),events=self.events)

    def put(self,kind,**parts):
        self.events.append(dict(kind=kind,id=str(len(self.events)),**parts))

    def test_first_attempt_and_unstarted_assignment_remain(self):
        self.events.append(self.events[-1].copy())
        result=self.project(self.data)
        self.assertEqual((result['service'],result['success_among_eligible_starts']),('0.5','1'))
        self.assertEqual((result['first_start_unassisted_timely'],result['unattempted']),(0,1))
        self.assertEqual((result['distinct_effect_refs'],result['replayed_events_ignored']),(1,1))
        self.assertNotIn('workload',result)
        self.assertIsNone(result['field_finding'])

    def test_unique_event_and_effect(self):
        self.events.append(dict(self.events[2],assisted=1))
        with self.assertRaisesRegex(ValueError,'CONFLICTING_EVENT'):
            self.project(self.data)
        self.events.pop()
        self.put('effect',item='a',effect='f',proof='v')
        with self.assertRaisesRegex(ValueError,'REPEATED_REFERENCE'):
            self.project(self.data)

    def test_partial_labour_is_unknown_and_cost_buckets_survive(self):
        self.data['complete_roles']=list(ROLES[:-1])
        self.put('work',activity='z',role=ROLES[2],stage='setup',seconds=72)
        for i,unit in enumerate(('CAD','TEST')):
            self.put('cost',unit=unit,period='sample',amount='1.20',charge=str(i),category='one_off')
        result=self.project(self.data)
        self.assertIsNone(result['person_minutes'])
        self.assertEqual(len(result['reported_costs']),2)
        self.data['complete_roles']=list(ROLES)
        self.assertEqual(self.project(self.data)['person_minutes'],'1.2')

    def test_visibility_is_not_staff_time(self):
        sample=dict(sequence=1,language='fr',role='0',section='W11',visible_ms=123)
        data=dict(schema='R318-visible-v1',observations=[sample])
        self.assertIsNone(self.project(data)['person_minutes'])
        self.assertEqual(self.project(data)['visible_ms_by_view'],{'unassigned':123})
        sample['text']='unrequested'
        with self.assertRaisesRegex(ValueError,'EVENT_FIELDS'):
            self.project(data)

    def test_invalid_order_and_wrong_assignment_fail_closed(self):
        self.events[4]['item']='b'
        with self.assertRaisesRegex(ValueError,'BAD_OUTCOME'):
            self.project(self.data)
        self.events.reverse()
        with self.assertRaisesRegex(ValueError,'MISSING_ASSIGNMENT'):
            self.project(self.data)

    def test_retry_retains_failed_first_disposition(self):
        self.events.insert(3,dict(id='error',kind='outcome',item='a',attempt='one',status='wrong',proof='a1'))
        with self.assertRaisesRegex(ValueError,'BAD_OUTCOME'):
            self.project(self.data)  # v1 has just one disposition per assignment
        self.data['schema']='R318-service-v2'
        self.events[2]['assisted']=False
        result=self.project(self.data)
        self.assertEqual(result['first_attempt_outcomes'],{'wrong':1})
        self.assertEqual(result['attempt_outcomes'],{'wrong':1,'timely':1})
        self.assertEqual((result['service'],result['first_start_unassisted_timely']),('0.5',0))
        self.assertEqual(result['outcomes'],{'timely':1})
        self.events.append(dict(self.events[3],id='other'))
        with self.assertRaisesRegex(ValueError,'BAD_OUTCOME'):
            self.project(self.data)

    def test_concurrent_attempts_and_unfinished_retry(self):
        self.data['schema']='R318-service-v2'
        self.put('outcome',item='a',attempt='one',status='blocked',proof='a1')
        self.assertEqual(self.project(self.data)['outcomes'],{'timely':1})
        self.events[-1]['status']='late'
        with self.assertRaisesRegex(ValueError,'ALREADY_COMPLETED'):
            self.project(self.data)
        self.events[-1]['status']='wrong'
        self.events.pop(4)
        r=self.project(self.data)
        self.assertEqual((r['starts_without_disposition'],r['attempts_without_disposition']),(1,1))
        self.assertEqual(r['first_attempt_outcomes'],{'wrong':1})

    def test_completion_survives_every_concurrent_noncompletion(self):
        from itertools import product
        self.data['schema']='R318-service-v2'
        self.events[2]['assisted']=False
        for first,success,status,reverse in product(
                (True,False), ('timely','late'), ('wrong','pending','blocked','abandoned','refused'), (True,False)):
            with self.subTest(first=first,success=success,status=status,reverse=reverse):
                del self.events[4:]
                self.put('outcome',item='a',attempt='one',status=success if first else status,proof='p1')
                self.put('outcome',item='a',attempt='two',status=status if first else success,proof='p2')
                if reverse:
                    self.events[4:]=reversed(self.events[4:])
                r=self.project(self.data)
                self.assertEqual(r['outcomes'],{success:1})
                self.assertEqual(r['attempt_outcomes'],{success:1,status:1})
                self.assertEqual(r['first_attempt_outcomes'],{success if first else status:1})
                self.assertEqual(r['first_start_unassisted_timely'],int(first and success=='timely'))
                self.assertEqual(r['service'],'0.5' if success=='timely' else '0')
                self.put('start',item='a',attempt='three',assisted=False)
                with self.assertRaisesRegex(ValueError,'ALREADY_COMPLETED'):
                    self.project(self.data)
