"""Only disposable inputs, no network."""
from unittest import TestCase
from unittest.mock import Mock
from test_payment_provider_stop_readback import fixture
from payment_h4_live_readback import read_controls, check_closed, receiver, digest
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from payment_h4_controller import h


class Readback(TestCase):
    def setUp(self):
        self.spec, self.rows = fixture()
        self.aws = Mock()
        self.aws.meta.region_name = "us-east-2"
        self.args = self.aws, self.spec, digest(self.spec)

    def test_schedule_retrieval(self):
        self.aws.get_schedule.side_effect = self.rows
        self.assertTrue(read_controls(*self.args, lambda: 1799999990)["stop"]["armed"])
        self.rows[-1]["State"] = "DISABLED"
        self.aws.get_schedule.side_effect = self.rows
        with self.assertRaises(ValueError):
            read_controls(*self.args, lambda: 1799999990)

    def test_closed(self):
        instances = [dict(InstanceId=i, State=dict(Name="stopped")) for i in self.spec["hosts"]]
        self.aws.describe_instances.return_value = dict(Reservations=[
            dict(OwnerId=self.spec["account"], Instances=instances)])
        rules = [dict(SecurityGroupRuleId="sgr-"+"a"*17, GroupOwnerId=self.spec["account"],
                      GroupId=self.spec["cleanup"][0]["group"], FromPort=22)]
        self.aws.get_paginator.return_value.paginate.return_value = [dict(SecurityGroupRules=rules)]
        args = *self.args, digest(rules), lambda: 1800000100
        self.assertEqual(check_closed(*args), "five-stopped-and-baseline")
        instances[0]["State"]["Name"] = "running"
        with self.assertRaises(ValueError):
            check_closed(*args)
        instances[0]["State"]["Name"] = "stopped"
        rules[0]["FromPort"] = 443
        with self.assertRaises(ValueError):
            check_closed(*args)
        rules[0]["SecurityGroupRuleId"] = self.spec["cleanup"][0]["rule"]
        with self.assertRaises(ValueError):
            check_closed(*self.args, digest(rules), lambda: 1800000100)

    def test_payment(self):
        from test_payment_h4_observed_sideband import TestObservedSideband as _Base
        f = _Base()
        f.setUp()
        wire = canonical(f.tx)
        origin = "https://example.test"
        for change in ({}, {"challenge":"0"*64}, {"origin":"https://other.test"},
                       {"payment_id":"a"*64}, {"observed_at":154}, {"envelope":"b"*64}):
            def observe(challenge, stop):
                return dict(scope=f.scope_pin, run=f.scope["run"], challenge=challenge,
                            observed_at=155, payment_id=transaction_id(f.tx),
                            envelope=h(wire), origin=origin) | change
            read = receiver(f.funded, f.scope, f.scope_pin, origin, 150, Mock(),
                            lambda stop: wire, observe, lambda: 155)
            if change:
                with self.assertRaises(ValueError):
                    read()
            else:
                self.assertEqual(read()["wire"], wire)
            with self.assertRaises(ValueError):
                read()


