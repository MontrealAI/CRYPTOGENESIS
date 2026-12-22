import copy,unittest
from types import SimpleNamespace
from unittest.mock import Mock
import trusted_sole_operator as sole

SEATS=("seat-a","seat-b","seat-c","seat-d")
def fixture():
    plan={"run":"a"*64,"seats":{n:{"binding":sole.h(n.encode())} for n in SEATS}}
    sessions={n:SimpleNamespace(identity=deepcopy_identity(plan["seats"][n])) for n in SEATS}
    return plan,sessions

def deepcopy_identity(identity):return identity.copy()

class Cases(unittest.TestCase):
    def test_proven_cohort_emits_once_before_wait(self):
        plan,sessions=fixture()
        events=[]
        w=lambda:None
        def read(courier,scope,gate):
            self.assertEqual(events,[dict(event="owner-ro-ready",run=plan["run"],plan_sha=sole.digest(plan),ro_seats=list(SEATS))])
            self.assertEqual(scope,plan);self.assertEqual(courier,"fixture")
            gate()
            return b"accepted-H2"
        context=SimpleNamespace(receive_h2=read)
        cb=sole.owner_h2_once(context,"fixture",plan,events.append)
        self.assertEqual(cb(plan,sessions,w),b"accepted-H2")
        with self.assertRaises(sole.Hold):cb(plan,sessions,w)
        self.assertEqual(len(events),1)

    def test_partial_wrong_stale_refuse_before_publication_and_h2(self):
        for mode in ("partial","wrong","wrong-plan","stale"):
            with self.subTest(mode=mode):
                plan,sessions=fixture()
                approved=copy.deepcopy(plan)
                context=SimpleNamespace(receive_h2=Mock())
                seen=[]
                w=Mock()
                if mode=="partial":sessions.pop("seat-d")
                if mode=="wrong":sessions["seat-c"].identity={}
                if mode=="wrong-plan":plan["seats"]["seat-a"]["binding"]="b"*64
                if mode=="stale":w.side_effect=[None,sole.Hold("stale")]
                with self.assertRaises(sole.Hold):
                    sole.owner_h2_once(context,"fixture",approved,seen.append)(plan,sessions,w)
                self.assertEqual(seen,[])
                context.receive_h2.assert_not_called()

    def test_scope_rechecked_after_emit_immediately_before_wait(self):
        plan,sessions=fixture()
        context=SimpleNamespace(receive_h2=Mock())
        gate=Mock(side_effect=[None,None,sole.Hold("expired")])
        event=Mock()
        with self.assertRaises(sole.Hold):
            sole.owner_h2_once(context,"fixture",plan,event)(plan,sessions,gate)
        event.assert_called_once()
        context.receive_h2.assert_not_called()

if __name__=="__main__":unittest.main(verbosity=2)
