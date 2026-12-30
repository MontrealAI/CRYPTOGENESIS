import unittest
from research.operational_sovereignty.selection import measure_selection,check_inventory

class Inventory(unittest.TestCase):
    def test_missing_is_not_a_choice(self):
        self.assertEqual(measure_selection(None,True),'UNRESOLVED')
        self.assertEqual(measure_selection([],False),'PROPOSED_EMPTY')
        self.assertEqual(measure_selection([],True),'EXPLICIT_EMPTY')

    def test_finite_choice(self):
        one=dict(id='example',effects='named',exclusions='all other',
                 procedure='p',notice='n',consents='c')
        self.assertEqual(measure_selection([one],True),'ENUMERATED_FOR_EXAMINATION')
        self.assertEqual(measure_selection([one,one],True),'MALFORMED')
        self.assertEqual(measure_selection([dict(one,effects='*')],True),'MALFORMED')

    def test_worksheet_cannot_adopt(self):
        template={'edition':'test','office':{'choice':None}}
        row=dict(treatment='TEST_ONLY',basis='b',next_evidence='e',role='r')
        data={'edition':'test','entries':{'office.choice':row},'suggested_initial_classes':[]}
        self.assertFalse(check_inventory(template,data)['effective_authority'])
        row['treatment']='APPROVED'
        with self.assertRaisesRegex(ValueError,'UNVERIFIED_AUTHORITY'):
            check_inventory(template,data)
        data['entries']={}
        with self.assertRaisesRegex(ValueError,'SELECTION_SCOPE'):
            check_inventory(template,data)
