"""Disposable contract checks for the H3 original-device handoff.

The mount and subprocess capabilities are fixtures here; this is not a kernel
mount, remote provider, stock signer, or live ledger test.
"""
from copy import deepcopy
from cryptogenesis.submission import transaction_id
from payment_seat_mount import PaymentMount, RUNTIME, digest

ALICE = "alice"
ROW=dict(seat="seat-a",runtime=RUNTIME,height=3,authority=False,pending=[],
         active_round=False,mount_read_only=True,runtime_inventory_verified=True,
         approval_sha256="a"*64,binding="b"*64)
ID="wallet-"+"8"*40
PAY=dict(body=dict(kind="transfer",actor=ID,chain_id="exact-chain",nonce=0,
                   payload=dict(to=ALICE,amount=7,fee=9)))

def refuses(fn):
    try: fn()
    except ValueError: return
    raise AssertionError("qualified boundary accepted invalid input")

class Mount:
    mode="ro"
    def observe(self):
        return dict(device="c"*64,mode=self.mode)
    def open_pending(self,*,consume_barrier,recheck_ro,open_fixed_stock):
        consume_barrier()
        recheck_ro()
        self.mode="rw"
        return open_fixed_stock()
    def close(self):
        self.mode="closed"

class Pipe:
    def __init__(self):
        self.events=[]
    def call(self,op,*args,remaining):
        self.events.append(op)
        return True
    def close(self):
        self.events.append("closed")

def run():
    mount,pipe=Mount(),Pipe()
    current=deepcopy(ROW)
    approvals=[]
    window=[True]
    def verify():
        if not window[0]:raise ValueError("expired")
    def opener(approved):
        assert approved==ROW["approval_sha256"] and mount.mode=="rw"
        approvals.append(approved)
        return pipe
    s=PaymentMount("seat-a",mount,lambda:current,opener,device_pin="c"*64,
        approval_pin="a"*64,approved_binding="b"*64,verify_window=verify)
    barriers=[]
    def use(cohort,seat,receipt):
        assert cohort=="d"*64 and seat=="seat-a" and receipt==digest(ROW)
        barriers.append(receipt)
    packet=({},{"retained":{},"renewed":{}})
    def attach(consume=use):
        s.attach(report=ROW,cohort_pin="d"*64,consume_barrier=consume,check_renewal=verify,
                 stock_restore=packet,funded_wallet=ID,chain="exact-chain",
                 payment_id_lookup=lambda:transaction_id(PAY))
    def op(name,*args):
        return s.call(name,*args,remaining=10)
    current["authority"]=True
    refuses(attach)
    assert not approvals and not barriers and mount.mode=="ro"
    current["authority"]=False
    attach()
    assert len(approvals)==len(barriers)==1
    refuses(attach)
    refuses(lambda:op("admit",PAY))
    refuses(lambda:op("restore",{},{"retained":{},"renewed":{"wrong":True}}))
    op("restore",*packet)
    refuses(lambda:op("poll",{}))
    refuses(lambda:op("admit",{"body":dict(PAY["body"],kind="sponsor_account")}))
    op("admit",PAY)
    refuses(lambda:op("admit",PAY))
    op("poll",{})
    op("accept",{},[])
    refuses(lambda:op("accept",{},[]))
    window[0]=False
    refuses(lambda:op("measure"))
    s.close()
    assert pipe.events==["restore","admit","poll","accept","closed"] and mount.mode=="closed"
    print("PASS: read-only match, one cohort transition, original approval, exact payment and confirmed close; nine refusals")

if __name__=="__main__":
    run()
