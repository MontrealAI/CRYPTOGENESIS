"""No authority, signing, witness simulation or HTTP in these scope checks."""
from unittest import TestCase
from fresh_h45_rebind import _same_window
from fresh_h45_provider import digest,inspect
from test_fresh_h45_transport import fixture


class BindingTest(TestCase):
    def test_change_surface(self):
        old=fixture()["plan"]
        new=dict(old,gateway_build="d"*64)
        prior="b"*64
        reports="f"*64
        decision=dict(plan=inspect(new)["plan_sha"],reports=reports)
        approval=digest(decision)
        _same_window(old,prior,reports,new,decision,approval)
        for altered in [dict(new,run="c"*64),dict(new,phone_route="5"*64),
                        dict(new,owner_channel="9"*64),dict(new,stop=dict(new["stop"],at=179)),
                        dict(new,action=dict(new["action"],grant_count=2)),old]:
            self.assertRaises(ValueError,_same_window,old,prior,reports,altered,decision,approval)
        self.assertRaises(ValueError,_same_window,old,prior,"e"*64,new,decision,approval)
