"""Mock four authenticated report boundaries; no native, disk, or SSH calls."""
import copy,unittest
from unittest.mock import Mock
from pending_kernel_mount import Hold
from pending_mount_bridge import H,SEATS,PendingMountBridge

class BridgeTests(unittest.TestCase):
    def setup_bridge(self):
        seats={}
        scope={"devices":{},"bindings":{},"id":"1"*64,"h2_tip":"2"*64}
        for i,n in enumerate(SEATS):
            d,b=f"{i+3:064x}",f"{i+8:064x}"
            scope["devices"][n]=d
            scope["bindings"][n]=b
            seats[n]={"device":d,"report":{
                "schema":"community-00001-pending-round-preflight/1","seat":n,
                "id":scope["id"],"parent":scope["h2_tip"],"binding":b,"queue":"one-exact-id",
                "journal":"existing-bound-predecision","commitment":"f"*64,"resubmit_authorized":False}}
        p=H(scope)
        doc={"scope":p,"seats":seats}
        n=SEATS[0]
        mount=Mock(pin=scope["devices"][n])
        mode=["ro"]
        mount.observe.side_effect=lambda:{"device":mount.pin,"mode":mode[0]}
        io=Mock()
        def pending(**kw):
            kw["consume_barrier"]();kw["recheck_ro"]()
            mode[0]="rw"
            return kw["open_fixed_stock"]()
        mount.open_pending.side_effect=pending
        reread=Mock(return_value=copy.deepcopy(seats[n]["report"]))
        start=Mock(return_value=io)
        return PendingMountBridge(n,p,mount,reread,start),doc,scope,start,reread,io
    def test_authentic_current_four_open_narrow_channel_once(self):
        g,d,s,o,r,io=self.setup_bridge()
        self.assertIs(g.open_from_barrier(d,H(d),s,Mock()),g)
        g.call("restore","exact")
        io.call.assert_called_once_with("restore","exact")
        for op in ("admit","submit","exec"):
            with self.assertRaises(Hold):g.call(op)
        with self.assertRaises(Hold):g.open_from_barrier(d,H(d),s,Mock())
        o.assert_called_once()
    def test_partial_unknown_or_wrong_pin_never_starts(self):
        for case in ("partial","wrongpin","changed","unobserved"):
            g,d,s,o,r,io=self.setup_bridge()
            if case=="partial":d["seats"].pop(SEATS[-1])
            if case=="changed":r.return_value["commitment"]="0"*64
            if case=="unobserved":d["seats"][SEATS[-1]]["report"]["journal"]="unobserved"
            with self.assertRaises(Hold):
                g.open_from_barrier(d,H(d) if case!="wrongpin" else "0"*64,s,Mock())
            o.assert_not_called()
    def test_shutdown_failure_withholds_unmount(self):
        g,d,s,o,r,io=self.setup_bridge()
        g.open_from_barrier(d,H(d),s,Mock())
        io.close.side_effect=RuntimeError("stop not confirmed")
        with self.assertRaises(RuntimeError):g.close()
        g.mount.close.assert_not_called()

if __name__=="__main__":unittest.main()
