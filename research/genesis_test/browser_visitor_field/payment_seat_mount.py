"""Fixed H3 seat handoff for the original read-only -> stock-service transition.

The outer Mac/provider controller supplies the authenticated device lease and
cohort-readback digest, and the guest consumes that exact barrier. This module
does not create devices, start AWS, authenticate an operator, or expose a
socket. Use the existing field-qualified private mount implementation.
"""
from hashlib import sha256
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from guarded_h2_round import ensure, SEATS, RUNTIME

OPS = {"restore":2,"measure":0,"admit":1,"poll":1,"accept":2}


def digest(obj):
    return sha256(canonical(obj)).hexdigest()


class PaymentMount:
    def __init__(self, seat, mount, attest, fixed_stock_opener, *, device_pin, approval_pin,
                 approved_binding, verify_window):
        ensure(seat in SEATS, "not a reviewed seat")
        self.seat,self.mount,self.attest,self.open_fixed=seat,mount,attest,fixed_stock_opener
        self.device,self.approval,self.binding=device_pin,approval_pin,approved_binding
        self.verify_window=verify_window
        self.io=None
        self.attempted=False
        self.restore_seen=False
        self.admit_seen=False
        self.accept_seen=False

    def observe(self):
        self.verify_window()
        ensure(self.mount.observe()=={"device":self.device,"mode":"ro"}, "lost original read-only volume")
        row = loads(canonical(self.attest()))
        ensure(row["seat"]==self.seat and row["runtime"]==RUNTIME
               and row["height"]==3 and row["authority"] is False
               and row["pending"]==[] and row["active_round"] is False
               and row["mount_read_only"] is True and row["runtime_inventory_verified"] is True
               and row["approval_sha256"]==self.approval and row["binding"]==self.binding,
               "the original approval, device, or H3 readback changed")
        ensure(self.mount.observe()=={"device":self.device,"mode":"ro"}, "lost original read-only volume")
        return row

    def attach(self, *, report, cohort_pin, consume_barrier, check_renewal, stock_restore,
               funded_wallet, chain, payment_id_lookup):
        ensure(not self.attempted and self.io is None, "seat transition was already attempted")
        self.verify_window()
        ensure(self.observe()==report,"read-only evidence changed before the barrier")
        check_renewal()
        self.attempted=True
        self.stock_restore=loads(canonical(list(stock_restore),max_bytes=3<<20),max_bytes=3<<20)
        self.wallet,self.chain,self.payment_id_lookup=funded_wallet,chain,payment_id_lookup

        def barrier():
            self.verify_window()
            consume_barrier(cohort_pin,self.seat,digest(report))

        def recheck():
            self.verify_window()
            ensure(self.observe()==report,"original disk changed after the four-seat barrier")
            check_renewal()

        def opener():
            self.verify_window()
            return self.open_fixed(self.approval)

        self.io=self.mount.open_pending(consume_barrier=barrier,recheck_ro=recheck,open_fixed_stock=opener)
        self._writable()

    def _writable(self):
        self.verify_window()
        ensure(self.mount.observe()=={"device":self.device,"mode":"rw"}, "lost original private writable volume")

    def call(self, op, *args, remaining):
        ensure(self.io is not None and op in OPS and len(args)==OPS[op] and remaining>0,
               "outside fixed stock operations")
        self._writable()
        if op=="restore":
            ensure(not self.restore_seen and list(args)==self.stock_restore,"not the one stock H3 restore")
            self.restore_seen=True
        else:
            ensure(self.restore_seen,"restore is required before operating")
        if op=="admit":
            envelope=args[0]
            b=envelope["body"]
            ensure(not self.admit_seen and b["kind"]=="transfer" and b["actor"]==self.wallet
                   and b["chain_id"]==self.chain and b["nonce"]==0
                   and b["payload"]=={"to":"alice","amount":7,"fee":9}
                   and transaction_id(envelope)==self.payment_id_lookup(),"not the one observed returning-wallet payment")
            self.admit_seen=True
        if op in {"poll","accept"}:
            ensure(self.admit_seen and not self.accept_seen,"no unresolved payment is available")
        if op=="accept":
            self.accept_seen=True
        return self.io.call(op,*args,remaining=remaining)

    def close(self):
        if self.io is not None:
            # Do not unmount if stock service shutdown could not be confirmed.
            self.io.close()
            self.io=None
        self.mount.close()
