"""Replay-safe framing and listener ownership. No cloud or signing."""
from unittest import TestCase
from unittest.mock import patch,Mock
from fresh_h45_handoff import owner_first,OrderedBridge
from fresh_h45_link import binding
from fresh_h45_exchange import RemoteOwner,digest
from test_fresh_h45_exchange import RUN,AUTH,STOP,reply

class TestHandoff(TestCase):
    def test_listener(self):
        listener,peer,window=Mock(),Mock(),Mock()
        listener.gettimeout.return_value=None
        window.stop=STOP
        peer.sock.get_inheritable.return_value=False
        peer.sock.getsockname.return_value=listener.getsockname.return_value=("10.0.0.4",443)
        tag=binding(RUN,"3"*64,"4"*64,STOP)
        args=(listener,"8.8.8.8",None,None,RUN,"3"*64,"4"*64,window)
        with patch("fresh_h45_handoff.receive_owner",return_value=peer) as receive:
            self.assertRaises(ValueError,owner_first,*args,"f"*64)
            receive.assert_not_called()
            self.assertIs(owner_first(*args,tag),peer)
            listener.settimeout.assert_called_once_with(None)
            listener.close.assert_not_called()
            peer.close.assert_not_called()

    def test_four(self):
        s=Mock()
        s.window.stop=STOP
        s.read.side_effect=lambda:reply(s.write.call_args.args[0],STOP)
        bridge=OrderedBridge(s,RUN,AUTH,STOP)
        client=RemoteOwner(RUN,AUTH,STOP,bridge.exchange,lambda:50)
        client.renewal(RUN,STOP)
        g=dict(body={},proof={})
        client.owner_sponsor(g,digest(g),STOP)
        for h in (4,5):
            client.owner_witness(h,{},RUN,STOP)
        self.assertRaises(ValueError,bridge.exchange,s.write.call_args.args[0],STOP)
        self.assertEqual(s.write.call_count,4)
        s.close.assert_called_once()
