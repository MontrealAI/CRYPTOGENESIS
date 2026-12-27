"""Field wiring checks only. No simulated approval, witness, or live activation."""
from unittest import TestCase
from unittest.mock import Mock
from fresh_h45_session import PrivateIO,commission,canonical,digest,SEATS


class Session(TestCase):
    def make(self):
        edge=Mock()
        edge.promote.return_value=True
        io=PrivateIO(Mock(),edge,Mock(run="test",stop=30),Mock(),Mock(),{"renewed":1},
                     lambda height,*args:dict(height=height),Mock(),lambda:10)
        return edge,io

    def test_blocked(self):
        edge,io=self.make()
        self.assertRaises(ValueError,io.read_payment,30)
        edge.read_once.assert_not_called()
        io.renewal("test",30)
        self.assertRaises(ValueError,io.renewal,"test",30)
        edge.read_once.return_value=canonical(dict(body={},proof={},id="f"*64))
        self.assertRaises(ValueError,io.read_grant,30)
        edge.promote.assert_not_called()

    def test_order(self):
        edge,io=self.make()
        grant={"body":{},"proof":{}}
        ref=digest(grant)
        edge.read_once.return_value=canonical(dict(grant,id=ref))
        io.read_grant(30)
        self.assertRaises(ValueError,io.read_grant,30)
        io.registration="d"*64
        receipt=dict(id=io.registration,persisted=list(SEATS),supply=10000)
        response=dict(txid=io.registration,checkpoint={})
        self.assertRaises(ValueError,io.publish_verified,4,{},response,dict(receipt,supply=9999),30)
        self.assertRaises(ValueError,io.publish_verified,4,{},response,dict(receipt,persisted=[]),30)
        self.assertRaises(ValueError,io.publish_verified,5,{},response,receipt,30)
        edge.promote.assert_not_called()
        io.publish_verified(4,{},response,receipt,30)
        self.assertEqual(edge.promote.call_args.args[1],ref)
        self.assertRaises(ValueError,io.publish_verified,4,{},response,receipt,30)

    def test_shutdown_on_invalid_decision(self):
        cloud,edge,link=Mock(),Mock(),Mock()
        with self.assertRaises(ValueError):
            commission(prior={},prior_pin="invalid",rows={},prior_raw=b"",plan=dict(run="test",stop={"at":30}),
                       funded=None,ttl=1,backend=None,roster=None,stream=link,operator=cloud,
                       edge=edge,observe=None,inputs=None,archive=None,claims=None,output=None,clock=lambda:10)
        cloud.stop_and_reconcile.assert_called_once_with("test")
        cloud.ensure_closed.assert_called_once_with("test")
        edge.close.assert_called_once()
        link.close.assert_called_once()

    def test_lost_early_stop_response(self):
        cloud,edge,link=Mock(),Mock(),Mock()
        cloud.stop_and_reconcile.side_effect=TimeoutError
        with self.assertRaises(TimeoutError):
            commission(prior={},prior_pin="invalid",rows={},prior_raw=b"",plan=dict(run="test",stop={"at":30}),
                       funded=None,ttl=1,backend=None,roster=None,stream=link,operator=cloud,
                       edge=edge,observe=None,inputs=None,archive=None,claims=None,output=None,clock=lambda:10)
        cloud.stop_and_reconcile.assert_called_once_with("test")
        cloud.ensure_closed.assert_called_once_with("test")
