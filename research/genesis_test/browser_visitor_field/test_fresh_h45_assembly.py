from unittest import TestCase
from unittest.mock import Mock,patch
from fresh_h45_assembly import channels,SEATS


class Assembly(TestCase):
    def test_closed_preview_pins(self):
        plan={'gateway_build':'a'*64}
        renewed={'gateway_build':'b'*64}
        gates={s:dict(plan=plan,seat=s,transport={},known_hosts=b'',decision=b'prior',
                      decision_sha='c'*64) for s in SEATS}
        pins={s:str(i)*64 for i,s in enumerate(SEATS)}
        operator=Mock(plan=renewed,authority='d'*64)
        active=Mock(return_value=(1,2,3,4))
        with patch('fresh_h45_assembly.bind_active',return_value=({},{})),patch(
                'fresh_h45_assembly.validate_plan') as validate:
            fn=channels(plan=plan,gates=gates,preview_pins=pins,rows={},funded={},ttl=1,
                backend=None,clock=lambda:1,operator=operator,
                transport_decision=lambda p:(b'new','e'*64),active_observation=active)
            data=fn(renewed,{'x':1},operator.authority)
            self.assertEqual(validate.call_count,4)
            for s in SEATS:
                self.assertEqual(data[s]['expected_preview'],pins[s])
                self.assertEqual(data[s]['initial_transport'],(plan,b'prior','c'*64))
                self.assertEqual(data[s]['gate']['decision'],b'new')
                self.assertEqual(data[s]['observed']('nonce'),(1,2,3,4,{'x':1}))
            self.assertRaises(ValueError,fn,renewed,{},operator.authority)

    def test_missing_route_stops_before_preview(self):
        from fresh_h45_assembly import settle
        from fresh_h45_provider import digest
        timers=Mock()
        timers.s={'run':'r'}
        scope={'run':'r'}
        with patch('fresh_h45_field_run.field') as start:
            with self.assertRaises(KeyError):
                settle(route={},timers=timers,backups=[],backup_pin='',claims=None,
                       observed=None,expected={},expected_pin='',plan={'run':'r'},
                       scope=scope,scope_pin=digest(scope))
            timers.stop_and_reconcile.assert_called_once_with('r')
            start.assert_not_called()
