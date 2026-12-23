from unittest import TestCase
from unittest.mock import Mock
import test_fresh_h45_firewall as fixture
from fresh_h45_closeout import Closeout,digest


class Close(TestCase):
    def setUp(self):
        f=fixture.Rules()
        f.setUp()
        f.spec["hosts"]=["i-"+format(i,"017x") for i in range(5)]
        for row in f.spec["cleanup"]:row["at"]=10
        self.s=dict(controls=f.spec,controls_pin=digest(f.spec),run="1"*64,
                    baseline=[],baseline_pin=digest([]),gateway=f.g,endpoint=f.e,
                    temporary=f.rows,addresses=f.addresses)
        self.ec=Mock()
        self.ec.meta.region_name="us-east-2"
        self.sts=Mock()
        self.sts.get_caller_identity.return_value={"Account":f.spec["account"]}
        self.ec.describe_instances.return_value=dict(Reservations=[dict(OwnerId=f.spec["account"],
            Instances=[dict(InstanceId=i,State=dict(Name="stopped")) for i in f.spec["hosts"]])])
        self.ec.get_paginator.return_value.paginate.side_effect=[
            [dict(SecurityGroupRules=r)] for r in (f.rows,[],[])]
        self.guard=Closeout(self.ec,self.sts,self.s,digest(self.s))

    def test_lost_stop(self):
        self.ec.stop_instances.side_effect=TimeoutError
        receipt=self.guard.stop_and_reconcile(self.s["run"])
        self.assertEqual(receipt["unconfirmed_responses"],1)
        self.assertEqual(receipt["stopped"],5)
        self.guard.ensure_closed(self.s["run"])
        self.ec.stop_instances.assert_called_once_with(InstanceIds=self.s["controls"]["hosts"])
        self.assertEqual(self.ec.revoke_security_group_egress.call_count,1)
        self.assertEqual(self.ec.revoke_security_group_ingress.call_count,3)

    def test_no_scope_change(self):
        self.assertRaises(ValueError,self.guard.stop_and_reconcile,"2"*64)
        self.ec.stop_instances.assert_not_called()
        self.assertRaises(ValueError,self.guard.ensure_closed,self.s["run"])
