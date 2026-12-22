"""Four independent disposable processes plus negative control-plane checks."""
import multiprocessing as mp
import os,time,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import pending_remote as p
from pending_kernel_mount import Hold
from pending_two_phase import H,SEATS

def setup():
    scope={"run":"a"*64,"devices":{n:f"{i:064x}" for i,n in enumerate(SEATS)},
           "stop":int(time.time())+30}
    sp=H(scope)
    rows={n:{"device":scope["devices"][n],"report":{"seat":n}} for n in SEATS}
    return scope,sp,rows,{"scope":sp,"seats":rows}

class FauxBridge:
    def __init__(self,n,sp,row):
        self.name,self.scope_pin,self.row=n,sp,row
    def ro_report(self):return self.row
    def open_from_barrier(self,*args):
        assert args[0]["seats"][self.name]==self.row
    def call(self,op,*args):return {"op":op,"count":len(args)}
    def close(self):pass

def guest_child(n,scope,sp,row,digest,r,w,ignore):
    for fd in ignore:os.close(fd)
    with patch.object(p,"_claim"):
        g=p.Guest(FauxBridge(n,sp,row),scope,sp,Path("/unused"),lambda:digest,lambda:None)
        g.serve(p.Frames(r,w,max_frame=32768,stop=scope["stop"]))

class TestRemote(unittest.TestCase):
    def test_four_independent_processes_current_prepare_attach_and_narrow_stock(self):
        scope,sp,rows,doc=setup()
        processes,clients=[],{}
        try:
            for n in SEATS:
                pr,gw=os.pipe();gr,pw=os.pipe()
                t=mp.get_context("fork").Process(target=guest_child,args=(n,scope,sp,rows[n],H(doc),gr,gw,[pr,pw]))
                t.start();processes.append(t)
                os.close(gr);os.close(gw)
                def close(a=pr,b=pw):
                    os.close(a);os.close(b)
                clients[n]=p.RemoteSeat(n,scope,sp,p.Frames(pr,pw,max_frame=32768,stop=scope["stop"]),close)
            self.assertEqual({n:c.attest_now() for n,c in clients.items()},rows)
            for c in clients.values():c.prepare(doc,H(doc))
            self.assertEqual({n:c.attest_now() for n,c in clients.items()},rows)
            for n,c in clients.items():c.attach(rows[n],lambda:None)
            for c in clients.values():
                self.assertEqual(c.request("restore",{},{}),{"op":"restore","count":2})
                self.assertEqual(c.request("poll",[]),{"op":"poll","count":1})
                self.assertEqual(c.request("accept",{},[]),{"op":"accept","count":2})
                with self.assertRaises(Hold):c.request("admit",{})
        finally:
            for c in clients.values():c.close()
            for t in processes:
                t.join(3)
                if t.is_alive():t.terminate();t.join()
        self.assertEqual([t.exitcode for t in processes],[0]*4)

    def test_partial_report_or_changed_pin_never_creates_claim(self):
        scope,sp,rows,doc=setup();n=SEATS[0];op_pin=[H(doc)]
        def wire(op,q,*a):return {"scope":sp,"run":scope["run"],"seat":n,"seq":q,"op":op,"args":list(a)}
        with patch.object(p,"_claim") as c:
            g=p.Guest(FauxBridge(n,sp,rows[n]),scope,sp,Path("/unused"),lambda:op_pin[0],lambda:None)
            partial={"scope":sp,"seats":dict(rows)}
            partial["seats"].pop(SEATS[-1])
            with self.assertRaises(Hold):g.request(wire("prepare",1,partial,H(partial)))
            g.request(wire("prepare",2,doc,H(doc)))
            op_pin[0]="0"*64
            with self.assertRaises(Hold):g.request(wire("attach",3))
            c.assert_not_called()

    def test_execute_never_attachments_if_any_prepare_fails(self):
        _,_,_,doc=setup()
        cohort=Mock()
        cohort.current_reports.return_value=doc
        cohort.seats={n:Mock() for n in SEATS}
        cohort.seats[SEATS[-1]].prepare.side_effect=Hold("late seat prepare lost")
        with self.assertRaises(Hold):p.execute(cohort,{},H,Mock())
        for n in SEATS:cohort.seats[n].prepare.assert_called_once()
        cohort.attach_all.assert_not_called()
        cohort.finish.assert_not_called()
        cohort.close.assert_called_once()

    def test_seat_sequence_and_socket_uncertainty_no_blind_resend(self):
        scope,sp,rows,doc=setup();n=SEATS[0]
        channel=Mock();channel.read.side_effect=Hold("broken transport")
        c=p.RemoteSeat(n,scope,sp,channel,Mock())
        for _ in range(2):
            with self.assertRaises(Hold):c.attest_now()
        channel.send.assert_called_once()
        c.close();channel.send.assert_called_once()
        g=p.Guest(FauxBridge(n,sp,rows[n]),scope,sp,Path("/unused"),lambda:H(doc),lambda:None)
        with self.assertRaises(Hold):
            g.request({"scope":sp,"run":scope["run"],"seat":SEATS[1],"seq":1,"op":"report","args":[]})

if __name__=="__main__":unittest.main()
