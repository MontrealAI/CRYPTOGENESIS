"""Bind kernel mounts to authenticated, measured pending-only stock channels."""
from pending_kernel_mount import need
from pending_two_phase import H,SEATS,pin

class PendingMountBridge:
    """Local bridge. Upstream SSH fingerprints/scope pin must already be authenticated.

    authorize_once validates the exact operator-selected four-report pin, not
    a transport-supplied Boolean. No function here exposes arbitrary stdin.
    """
    def __init__(self,name,scope_pin,mount,attest,open_stock):
        need(name in SEATS and pin(scope_pin),"invalid-guest-scope")
        self.name,self.scope_pin,self.mount=name,scope_pin,mount
        self.attest,self.open_stock=attest,open_stock
        self.expected=None
        self.io=None

    def ro_report(self):
        need(self.mount.observe()=={"device":self.mount.pin,"mode":"ro"},"guest-not-readonly")
        row={"device":self.mount.pin,"report":self.attest()}
        need(row["report"]["seat"]==self.name,"guest-attestation-seat-mismatch")
        self.mount.observe()
        return row

    def open_from_barrier(self,document,independent_pin,scope,check_window):
        need(self.expected is None,"guest-attach-already-claimed")
        def validate():
            check_window()
            need(pin(independent_pin) and H(document)==independent_pin
                 and H(scope)==self.scope_pin and set(document)=={"scope","seats"}
                 and document["scope"]==self.scope_pin and set(document["seats"])==set(SEATS)
                 and set(scope["devices"])==set(scope["bindings"])==set(SEATS)
                 and len(set(scope["devices"].values()))==len(set(scope["bindings"].values()))==4,
                 "authenticated-four-current-reports-required")
            for name,wrapper in document["seats"].items():
                need(set(wrapper)=={"device","report"},"invalid-four-seat-report")
                e=wrapper["report"]
                need(set(e)=={"schema","seat","id","parent","binding","queue","journal","commitment","resubmit_authorized"}
                     and e["schema"]=="community-00001-pending-round-preflight/1"
                     and e["seat"]==name and wrapper["device"]==scope["devices"][name]
                     and e["binding"]==scope["bindings"][name]
                     and e["id"]==scope["id"] and e["parent"]==scope["h2_tip"]
                     and e["queue"]=="one-exact-id" and e["journal"]=="existing-bound-predecision"
                     and pin(e["commitment"]) and e["resubmit_authorized"] is False,"invalid-four-seat-report")
        validate()
        self.expected=document["seats"][self.name]
        def immediate():
            need(self.ro_report()==self.expected,"guest-authoritative-source-changed")
            validate()
        self.io=self.mount.open_pending(consume_barrier=validate,recheck_ro=immediate,open_fixed_stock=self.open_stock)
        return self

    def call(self,op,*args):
        need(op in ("restore","measure","poll","accept") and self.io is not None,"pending-channel-operation-refused")
        need(self.mount.observe()=={"device":self.mount.pin,"mode":"rw"},"guest-not-writable")
        return self.io.call(op,*args)

    def close(self):
        # Do not unmount under an unconfirmed subprocess shutdown.
        if self.io is not None:
            self.io.close()
            self.io=None
        self.mount.close()
