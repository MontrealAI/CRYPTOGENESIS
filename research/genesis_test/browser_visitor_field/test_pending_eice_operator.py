"""Mock provider/owner/stock; non-I/O dry-run and fail-closed operation tests."""
import contextlib,copy,unittest
from unittest.mock import Mock
import pending_eice_operator as o

NOW=1_800_000_000
h=lambda n:f"{n:064x}"
def boot_receipts(plan,window):
    window()
    return {n:dict(mode="root-only-staged",seat=n,stock_inventory=1448,
                   original_mutation=False,AWS=False,activation=False) for n in o.SEATS}

def args():
    plan=dict(purpose=o.PURPOSE,run=h(1),runtime=h(2),parent=("a"*96+":"+"b"*96),pending=h(4),gateway=h(5),
              seats={n:dict(host=h(10+i),volume=h(20+i),host_fingerprint=h(30+i),binding=h(40+i),journal=h(50+i))
                     for i,n in enumerate(o.SEATS)},
              stop_control=h(6),cleanup_control=h(7),not_before=NOW-10,latest_stop=NOW+100)
    events=[]
    owner=Mock(return_value=dict(plan_sha=o.digest(plan),approval=dict(o.ACTION),
               not_before=plan["not_before"],expires=plan["latest_stop"],decision=h(9)))
    class Provider:
        state="stopped"
        cleaned=False
        corrupt=False
        stale=False
        start_error=False
        stop_error=False
        def read_only(self,p,q):
            events.append("read-"+self.state)
            return dict(challenge=q,plan_sha=o.digest(p),observed_at=NOW-int(self.stale),budget_cents=0,
                 targets={n:{k:v for k,v in s.items() if k not in ("journal",)}|{"state":self.state}
                          for n,s in p["seats"].items() if not self.corrupt or n!="seat-d"},
                 gateway={"host":p["gateway"],"state":"stopped"},stop_control=p["stop_control"],
                 cleanup_control=p["cleanup_control"],temporary_rules_present=not self.cleaned,
                 stop_armed=True,cleanup_armed=True,stop_complete_by=NOW+50,cleanup_complete_by=NOW+60)
        def start_existing_exact(self,p):
            events.append("start")
            self.state="running"
            if self.start_error:raise RuntimeError("unknown start")
        def stop_existing_exact_and_cleanup(self,p):
            events.append("stop")
            if self.stop_error:raise RuntimeError("unknown stop")
            self.state="stopped";self.cleaned=True
    provider=Provider()
    @contextlib.contextmanager
    def ro(p,n,window):
        events.append(n+"-ro")
        try:yield type("Mount",(),{"identity":p["seats"][n]})()
        finally:events.append(n+"-closed")
    def renew(p,sessions,window):
        events.append("witness")
        return b"fresh-test-proof"
    def finalize(p,sessions,sealed,window):
        events.append("finish")
        assert set(sessions)==set(o.SEATS) and sealed==b"fresh-test-proof"
        return dict(height=3,parent=p["parent"],pending=p["pending"],checkpoint_pin=h(70),seal_pin=h(71),
                    receipt_pins={n:h(72+i) for i,n in enumerate(o.SEATS)})
    claim=Mock(side_effect=lambda *_:events.append("claim"))
    kw=dict(stage_boot_only=boot_receipts,verify_authority=owner,provider=provider,verify_provider=lambda e,q,p:e,
            open_fenced_ro=ro,renew_h2_once=renew,finish_exact=finalize,claim_once=claim,clock=lambda:NOW)
    return plan,events,kw

class TestOperator(unittest.TestCase):
    def test_malformed_native_tip_refuses_before_provider(self):
        p,e,k=args()
        for malformed in (h(3),"a"*95+":"+"b"*96,"A"*96+":"+"b"*96,"a"*192,
                          "a"*96+"::"+"b"*96,"a"*96+":"+"b"*96+"\n"):
            p["parent"]=malformed
            with self.assertRaises(o.Hold):o.preflight(p,k["provider"],k["verify_provider"],clock=k["clock"])
        self.assertEqual(e,[])

    def test_preflight_plans_without_provider_and_read_only_with_provider(self):
        p,e,k=args();self.assertFalse(o.preflight(p)["can_activate"]);self.assertFalse(e)
        self.assertTrue(o.preflight(p,k["provider"],k["verify_provider"],clock=k["clock"])["provider_checked"])
        self.assertEqual(e,["read-stopped"])
    def test_missing_scope_or_pin_never_changes_provider(self):
        for reason in ("absent","other-run","admit","number-bool","incomplete","stale"):
            p,e,k=args();proof=b"verified-by-mock"
            if reason=="absent":proof=b""
            if reason=="other-run":k["verify_authority"].return_value["plan_sha"]=h(100)
            if reason=="admit":k["verify_authority"].return_value["approval"]["admit"]=True
            if reason=="number-bool":k["verify_authority"].return_value["approval"]["admit"]=0
            if reason=="incomplete":k["provider"].corrupt=True
            if reason=="stale":k["provider"].stale=True
            with self.assertRaises(o.Hold):o.active(p,proof,**k)
            self.assertNotIn("start",e);k["claim_once"].assert_not_called()
    def test_good_path_exact_witness_then_and_shutdown(self):
        p,e,k=args()
        x=o.active(p,b"valid-mock",**k)
        self.assertEqual(x.h3["height"],3)
        self.assertEqual(e[:4],["read-stopped","claim","start","read-running"])
        self.assertEqual(e[4:8],[n+"-ro" for n in o.SEATS])
        self.assertEqual(e[8:10],["witness","finish"])
        self.assertEqual(e[-2:],["stop","read-stopped"])
        self.assertIs(x.closeout["temporary_rules_present"],False)
    def test_ambiguous_start_or_witness_failure_always_stops(self):
        for reason in ("start","witness","bad-result"):
            p,e,k=args()
            if reason=="start":k["provider"].start_error=True
            if reason=="witness":k["renew_h2_once"]=lambda *a:b""
            if reason=="bad-result":k["finish_exact"]=lambda *a:{"height":2}
            with self.assertRaises((RuntimeError,o.Hold)):o.active(p,b"valid-mock",**k)
            self.assertEqual(e[-2:],["stop","read-stopped"])
    def test_partial_readonly_access_closes_earlier_leases_before_stop(self):
        p,e,k=args()
        original=k["open_fenced_ro"]
        def open_ro(plan,n,window):
            if n=="seat-c":raise o.Hold("unverified third seat")
            return original(plan,n,window)
        k["open_fenced_ro"]=open_ro
        with self.assertRaises(o.Hold):o.active(p,b"valid-mock",**k)
        self.assertEqual(e[-4:],["seat-b-closed","seat-a-closed","stop","read-stopped"])
        self.assertNotIn("witness",e)
    def test_existing_claim_and_unknown_cleanup_no_success(self):
        p,e,k=args();k["claim_once"].side_effect=FileExistsError
        with self.assertRaises(FileExistsError):o.active(p,b"valid-mock",**k)
        self.assertNotIn("start",e)
        p,e,k=args();k["provider"].stop_error=True
        with self.assertRaises(o.Hold):o.active(p,b"valid-mock",**k)
        self.assertEqual(e[-2:],["stop","read-running"])
if __name__=="__main__":unittest.main()
