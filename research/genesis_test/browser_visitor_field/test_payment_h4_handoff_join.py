"""Disposable placement → exact final-plan authority → payment boundary."""
import unittest
from unittest.mock import patch
import test_payment_h4_phase_binding as placement
import test_payment_h4_coordinator as payment
from payment_provider_gate import digest, H3


class TestJoin(unittest.TestCase):
    def setUp(self):
        t=placement.TestBinding()
        t.setUp()
        self.proposal=t.bind()
        self.assertIs(self.proposal['can_activate'],False)
        self.assertEqual(digest(self.proposal['plan']),self.proposal['plan_sha'])
        c=payment.TestCoordinator()
        c.setUp()
        c.plan=self.proposal['plan']
        c.scope=dict(run=c.plan['run'],stop=c.plan['stop']['at'],h3_tip=H3,
            decision=payment.p('separately-authorized-synthetic-decision'),
            devices={n:s['volume'] for n,s in c.plan['seats'].items()})
        c.auth=dict(run=c.scope['run'],decision=c.scope['decision'],scope=c.scope,
            scope_pin=digest(c.scope),plan=self.proposal['plan_sha'])
        c.observed.update(run=c.scope['run'],scope=digest(c.scope))
        self.c=c

    def test_readiness_proposal_is_not_payment_authority(self):
        c=self.c
        c.auth=self.proposal
        with patch('payment_h4_coordinator.finish_current_payment') as native:
            with self.assertRaisesRegex(ValueError,'no independently authorized'):
                c.call()
            native.assert_not_called()
        self.assertEqual(c.seq,['authority'])

    def test_changed_gateway_build_rejects_bound_authority(self):
        c=self.c
        c.plan=dict(c.plan,gateway_build=payment.p('other-gateway-build'))
        with patch('payment_h4_coordinator.finish_current_payment') as native:
            with self.assertRaisesRegex(ValueError,'original five-host plan'):
                c.call()
            native.assert_not_called()
        self.assertEqual(c.seq,['authority'])

    def test_exact_plan_and_separate_synthetic_authority_reaches_coordinator(self):
        c=self.c
        with patch('payment_h4_coordinator.finish_current_payment',side_effect=c.native_runner):
            out=c.call()
        self.assertEqual(out['payment_id'],c.txid)
        self.assertEqual(out['cleanup'],'five-stopped-and-baseline')
        self.assertEqual(c.seq,['authority','claim','Safari ready','Safari payment',
            'protected observation','native admit','witness','STOP/cleanup'])
