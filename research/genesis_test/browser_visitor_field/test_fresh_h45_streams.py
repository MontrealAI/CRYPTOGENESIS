"""Only private protocol checks, with no host, socket, or native transaction."""
from unittest import TestCase
from unittest.mock import Mock
from fresh_h45_streams import ROOT_PROGRAM,PrivateCohort,stage_phase,SEATS,digest


class TestPhase(TestCase):
    def test_locked(self):
        compile(ROOT_PROGRAM,"<phase>","exec")
        c=PrivateCohort({},{},"a"*64,{},lambda:None)
        for p in c.channels.values():
            self.assertRaises(ValueError,p.preflight,2)
        self.assertRaises(ValueError,c.stage_phase,"a"*64,4,{},2)
        c.close()
        self.assertRaises(ValueError,c.connect,None,dict.fromkeys(SEATS),None)

    def test_mixed(self):
        run="a"*64
        streams={n:Mock(plan={"run":run},stop=100,seat=n,next=4) for n in SEATS}
        streams[SEATS[-1]].next=5
        self.assertRaises(ValueError,stage_phase,streams,run,4,{},100)
        for s in streams.values():
            s.mark.assert_not_called()
        streams[SEATS[-1]].next=4
        for n,s in streams.items():
            s.mark.return_value=digest(dict(run=run,seat=n,height=4,record={}))
        self.assertEqual(len(set(stage_phase(streams,run,4,{},100).values())),4)
