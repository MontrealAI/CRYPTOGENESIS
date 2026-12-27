"""Synthetic record fixtures for narrow accounting and decision checks."""
import hashlib
import json
import unittest

if __package__:
    from . import constitutional_records as records
else:
    import constitutional_records as records

A, B, C, D, E = [c * 64 for c in 'abcde']


def packet():
    previous = dict(holder='holder', generation=2, state=A, rule=B)
    state = dict(rights=A, governance=B, balances=C, fees=D, verification=E)
    annual = dict(receipts=100, costs={'staff': 40, 'operations': 30}, net=30,
                  output=7, energy=12, capital=25, seconds=3, rights=B)
    return dict(schema='sovereign.test.record-review.v1', genesis=A, build=B, issued=5, expires=12,
                records={
        '1.1': dict(adopters=['one','two'], affected=['one'], permitted=['read'], acts=['read']),
        '1.2': dict(original='first', current='second',
                    history=[dict(generation=1,holder='first',accession=A),
                             dict(generation=2,holder='second',accession=B)]),
        '1.3': dict(before=['unpaid'], after=['unpaid','new'], owners_before=['owner'], owners_after=['owner']),
        '2.1': dict(levels=[['read','review','report'], ['read','review'], ['read']], requested=['read']),
        '2.2': dict(previous=previous, reference=previous.copy(), covered=['review'], act='review'),
        '3.3': dict(original=[A,B], history=[A,B,C], remedy=C, authority=D, transfers={'one':-4,'two':4}),
        '5.3': dict(necessary=['receipt'], collected=['receipt'], public=['aggregate'], protected=['receipt'],
                    start=1, retained_until=8, lawful_end=9,
                    disclosures=[dict(at=4,purpose='correction',authorization=B)]),
        '5.4': dict(requested=['licence'], token=A, consents={'licence':B}),
        '6.4': dict(provider='one', reconciler='two', observed=A, confirmed=B, status='hold'),
        '10.1': dict(open_route='open', confidential_route='private', reporters=['alias'],
                     public_aliases=['office'], suspended=True, reason=A),
        '11.1': dict(office=['one'], reserve=['two'], institution=['three'], corporation=['four'], personal=['five']),
        '11.2': dict(collected=30, distributions={'one':9,'two':20}, entitlements={'one':10,'two':20}),
        '11.3': dict(preexisting=['source'], granted=['run'], uses=['run'], acceptance=A, effective=1,
                     start=4, termination=6, terms=A),
        '14.1': dict(available=11, obligations={'wages':5,'fees':1}, recovery_floor=5),
        '14.2': dict(opening=40, collected=15, costs={'goods':9,'fees':1}, valuation_change=-2,
                     realized=5, closing=43),
        '14.3': dict(original_team=['one'], recovery_team=['two'], required=['code','guide'], available=['code'],
                     corrections={'guide':dict(owner='two',review=8,resources=2)}, observed=5),
        '14.4': dict(chosen='contract', alternatives=['contract','hold'], mandate=['contract'],
                     impacts={'contract':A,'hold':B}),
        '15.1': dict(principal='operator', root='r', cap=10, permissions=['read','write'], start=1, end=9,
                     revoked_at=8, actions=[dict(agent='child',parent='r',at=1,charge=6,uses=['read']),
                                           dict(agent='copy',parent='child',at=7,charge=4,uses=['read'])]),
        '15.2': dict(producer='one', reviewer='two', training=['past'], held_out=['new'], frozen=1, evaluated=2,
                     trials=dict(regression=A,safety=B,shutdown=C,recovery=D), preserved=[A,B,C,D]),
        '15.4': dict(required=['publish','open'], decisions=[
           dict(action='publish',terms=A,displayed=A,receipt=C,decision='accept'),
           dict(action='open',terms=B,displayed=B,receipt=D,decision='refuse')]),
        '17.2': dict(before=state, after=state.copy(), review=A, permission=B),
        '17.5': dict(changes=['A','B','D'], proposed='D', disputed=True, disposition='hold'),
        '19.7': dict(required=['witness','journal'], available=['journal'], surviving_archives=['other'],
                     failure=A, result='hold'),
        '20.2': dict(producer='one', reviewer='two', producer_control=['a'], reviewer_control=['b'],
                     installed=A, examined=A, conflicts=[]),
        '20.3': dict(measured=['local','replay'], claimed=['replay'], adverse=['delay'], skipped=['mobile'],
                     disclosed=['mobile','delay']),
        '20.4': dict(original={'worker':11,'payee':1}, paid={'worker':7}, retained={'worker':4,'payee':1},
                     intake_closed=True, restarted=False, notified=['worker','payee'], custody=A),
        '22.1': dict(total=5,rejected=1,accepted=4,gross=10,losses=4,useful=6,expenses={'labour':5,'rework':2},cost=7),
        '22.2': dict(incident=12, captured=4, losses=1, delivered=3, fraction_numerator=1, fraction_denominator=3),
        '22.3': dict(local_powers=['test'], actions=['test'], retirement_cost=5, funded=6, delay=1, window_seconds=2,
                     review=dict(authority=A,safety=B,environment=C,affected=D)),
        '22.4': dict(services=['receipts'], qualified=['receipts'], premises=['quorum'], aspirations=['forecast']),
        'D6.4': dict(before=['review','appoint'], after=['review'], covered=['appoint'], start=1, end=4, at=2,
                     holder='one', resulting_holder='one'),
        'D7.1': dict(assets=['item'], entries={'item':dict(owner='a',custodian='b',rights=A,recovery=B,units=2)},
                     balances={'item':2}),
        'D7.2': dict(personal_before=['asset'],personal_after=['asset'],corporate_before=['share'],
                     corporate_after=['share'],office='role'),
        'D8.1': dict(required=['code'],stored=['code','loss'],accessible=['code','loss'],licensed=['code','loss'],
                     failures=['loss']),
        'D8.2': dict(periods=['year'],handoffs=['event'],reports={'year':annual,'event':annual.copy()}),
        'D8.4': dict(choices=['preserve'],review={'preserve':dict(reason=A,risks=B,reconsider=C)},
                     office_before='one',office_after='one'),
        'D10.1': dict(start=1,stop=3,observed=2,permitted=['plan'],actions=['plan'],authorized_bytes=A,actual_bytes=A),
        'A8': dict(required={'source':A},reviewed={'source':dict(source=A,review=B,issued=1,expires=3)},now=2)
    })


def verify(data):
    raw = json.dumps(data).encode()
    return records.verify(raw, hashlib.sha256(raw).hexdigest(), A, B, 6)


class EvidenceRecords(unittest.TestCase):
    def changed(self, section, **edits):
        original = packet()
        self.assertEqual('HOLD', verify(original)['constitutional_acceptance'])
        original['records'][section].update(edits)
        with self.assertRaisesRegex(ValueError, 'inconsistent record ' + section):
            verify(original)

    def test_1_1(self):
        self.changed('1.1', affected=['third'])

    def test_1_2(self):
        self.changed('1.2', original='second')

    def test_1_3(self):
        self.changed('1.3', after=['new'])

    def test_2_1(self):
        self.changed('2.1', levels=[['read'], ['read','spend'], ['read']])

    def test_2_2(self):
        self.changed('2.2', reference=dict(holder='holder', generation=1, state=A, rule=B))

    def test_3_3(self):
        self.changed('3.3', history=[A,D,C])
        self.changed('3.3', transfers={'one':-4,'two':5})

    def test_5_3(self):
        self.changed('5.3', public=['receipt'])
        self.changed('5.3', retained_until=10)

    def test_5_4(self):
        self.changed('5.4', consents={'licence':A})

    def test_6_4(self):
        self.changed('6.4', status='consistent')

    def test_10_1(self):
        self.changed('10.1', reason=None)
        self.changed('10.1', public_aliases=['alias'])

    def test_11_1(self):
        self.changed('11.1', personal=['two'])

    def test_11_2(self):
        self.changed('11.2', distributions={'one':11,'two':18})

    def test_11_3(self):
        self.changed('11.3', uses=['redistribute'])
        self.changed('11.3', acceptance=B)

    def test_14_1(self):
        self.changed('14.1', available=10)

    def test_14_2(self):
        self.changed('14.2', realized=3)

    def test_14_3(self):
        self.changed('14.3', corrections={})
        self.changed('14.3', recovery_team=['one'])

    def test_14_4(self):
        self.changed('14.4', mandate=['hold'])

    def test_15_1(self):
        self.changed('15.1', cap=9)
        self.changed('15.1', revoked_at=7)
        actions = packet()['records']['15.1']['actions']
        actions[-1]['uses'] = ['write']
        self.changed('15.1', actions=actions)

    def test_15_2(self):
        self.changed('15.2', reviewer='one')
        self.changed('15.2', held_out=['past'])

    def test_15_4(self):
        decisions = packet()['records']['15.4']['decisions']
        decisions[1]['receipt'] = decisions[0]['receipt']
        self.changed('15.4', decisions=decisions)

    def test_17_2(self):
        self.changed('17.2', after=dict(rights=A, governance=B, balances=C, fees=E, verification=E))

    def test_17_5(self):
        self.changed('17.5', proposed='B')
        self.changed('17.5', proposed='E', disposition='review')

    def test_19_7(self):
        self.changed('19.7', result='restored')

    def test_20_2(self):
        self.changed('20.2', reviewer_control=['a','c'])
        self.changed('20.2', examined=B)

    def test_20_3(self):
        self.changed('20.3', claimed=['live'])
        self.changed('20.3', disclosed=['delay'])

    def test_20_4(self):
        self.changed('20.4', retained={'worker':3,'payee':1})
        self.changed('20.4', restarted=True)

    def test_22_1(self):
        self.changed('22.1', cost=5)

    def test_22_2(self):
        self.changed('22.2', delivered=4)

    def test_22_3(self):
        self.changed('22.3', delay=3)

    def test_22_4(self):
        self.changed('22.4', premises=['forecast'])

    def test_D6_4(self):
        self.changed('D6.4', resulting_holder='two')
        self.changed('D6.4', at=4)

    def test_D7_1(self):
        self.changed('D7.1', balances={'item':3})

    def test_D7_2(self):
        self.changed('D7.2', personal_after=['asset','role'])

    def test_D8_1(self):
        self.changed('D8.1', accessible=['code'])

    def test_D8_2(self):
        self.changed('D8.2', handoffs=['event','next'])

    def test_D8_4(self):
        self.changed('D8.4', office_after='two')

    def test_D10_1(self):
        self.changed('D10.1', observed=3)
        self.changed('D10.1', actual_bytes=B)

    def test_A8(self):
        self.changed('A8', now=3)
        self.changed('A8', required={'source':C})

    def test_no_authority(self):
        report = verify(packet())
        self.assertEqual(len(report['consistent_records']), 38)
        self.assertEqual(report['live_qualification'], 'HOLD')
        self.assertEqual(report['authorization'], 'NONE')

    def test_binding(self):
        raw = json.dumps(packet()).encode()
        expected = hashlib.sha256(raw).hexdigest()
        for args in [(raw+b' ',expected,A,B,6), (raw,expected,C,B,6), (raw,expected,A,C,6),
                     (raw,expected,A,B,12), (raw,expected,A,B,True)]:
            with self.assertRaises(ValueError):
                records.verify(*args)

    def test_missing_duplicate_or_extra(self):
        data = packet()
        del data['records']['1.1']
        with self.assertRaises(ValueError):
            verify(data)
        data = packet()
        data['records']['1.1']['decision'] = 'PASS'
        with self.assertRaises(ValueError):
            verify(data)
        raw = b'{"x":1,"x":2}'
        with self.assertRaises(ValueError):
            records.verify(raw, hashlib.sha256(raw).hexdigest(), A, B, 6)

    def test_bool_as_money(self):
        self.changed('20.4', paid={'worker':7,'payee':True})
