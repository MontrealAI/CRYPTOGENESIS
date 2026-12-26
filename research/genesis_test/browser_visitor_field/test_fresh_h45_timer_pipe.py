import socket,threading,time,unittest
from unittest.mock import Mock
from fresh_h45_timer_pipe import Parent,RemoteTimers,digest,Stream,Window

class Pipe(unittest.TestCase):
    def setUp(self):
        self.t=Mock(s={'run':'a'*64})
        self.t.live.return_value={'active':True}
        self.t.handoff.return_value={'checked':True}
        self.t.stop_and_reconcile.return_value={'stopped':5}
        self.t.ensure_closed.return_value={'temporary':0}
        self.p=Parent(self.t,digest(self.t.s),[],digest([]))

    def test_real_socket(self):
        a,b=socket.socketpair()
        end=int(time.time())+5
        worker=threading.Thread(target=self.p.serve,args=(Stream(a,Window(end,lambda:True)),))
        worker.start()
        r=RemoteTimers(b.detach(),self.t.s,digest(self.t.s),digest([]),end)
        try:
            self.assertEqual(r.handoff([],digest([])),{'checked':True})
            self.assertEqual(r.live(),{'active':True})
            self.assertRaises(ValueError,r.stop_and_reconcile,'wrong')
            self.assertEqual(r.stop_and_reconcile(r.s['run']),{'stopped':5})
            self.assertEqual(r.ensure_closed(r.s['run']),{'temporary':0})
        finally:
            r.stream.close()
            worker.join(6)
        self.t.stop_and_reconcile.assert_called_once_with(self.t.s['run'])

    def test_eof_closes(self):
        a,b=socket.socketpair()
        b.close()
        self.p.serve(Stream(a,Window(time.time()+2,lambda:True)))
        self.t.stop_and_reconcile.assert_called_once_with(self.t.s['run'])

    def test_replay_and_arbitrary_action(self):
        packet=dict(self.p.pins,op='live',run=self.p.run,index=0,challenge='1'*64)
        self.p.dispatch(packet)
        self.assertRaises(ValueError,self.p.dispatch,packet)
        self.assertRaises(ValueError,self.p.dispatch,dict(packet,index=1,op='start'))
        self.t.stop_and_reconcile.assert_not_called()

    def test_uncertain_response_no_resend(self):
        self.t.stop_and_reconcile.side_effect=TimeoutError
        self.assertRaises(TimeoutError,self.p.close)
        self.assertRaises(ValueError,self.p.close)
        self.t.stop_and_reconcile.assert_called_once()
