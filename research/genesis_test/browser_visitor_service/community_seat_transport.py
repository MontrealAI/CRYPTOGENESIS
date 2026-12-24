"""H5 controller and guest on existing authenticated, separately fenced stdio."""
from community_h5_policy import check, pin, validate_head
from community_public_seat import verify_floor, SEATS, OPS
from guarded_h2_round import GuardedChannelHalt


def context(window,seat,device,seq):
    return dict(schema="community-00001-public-seat/1",run=window.run,
                stop=window.stop,seat=seat,device=device,seq=seq)


class RemoteSeat:
    def __init__(self,window,seat,device,frames,disconnect):
        check(seat in SEATS and frames.stop==window.stop)
        self.window,self.seat,self.device=window,seat,device
        self.frames,self.disconnect=frames,disconnect
        self.seq=0
        self.state="new"

    def exchange(self,op,args,after):
        check(self.state not in ("hold","closed"))
        self.state="hold"
        self.window.guard()
        self.seq+=1
        ctx=context(self.window,self.seat,self.device,self.seq)
        try:
            self.frames.send(dict(context=ctx,op=op,args=list(args)))
            reply=self.frames.read()
            check(set(reply)=={"context","value"} and pin(ctx)==pin(reply["context"]))
            self.window.guard()
            self.state=after
            return reply["value"]
        except BaseException:
            self.state="hold"
            raise GuardedChannelHalt("reply-read-unconfirmed") from None

    def inspect_parent(self,parent):
        check(self.state=="new" and parent.height==5)
        validate_head(parent)
        self.report=self.exchange("report",[],"observed")
        check(self.report["mount_read_only"] is True and self.report["authority"] is False
              and self.report["seat"]==self.seat and self.report["active_round"] is False
              and self.report["runtime_inventory_verified"] is True)
        return self.report

    def attach(self,*,parent,floor_tip,read_phase,report,cohort_pin,consume_barrier,
               check_renewal,stock_restore):
        check(self.state=="observed" and report==self.report and parent.tip==floor_tip==report["tip"])
        check_renewal()
        consume_barrier(cohort_pin,self.seat,pin(report))
        check(self.exchange("attach",[cohort_pin,stock_restore[1]["renewed"]],"attached")
              ==dict(attached=cohort_pin))

    def preflight(self,remaining):
        check(remaining>0 and self.state=="attached")
        row=self.exchange("preflight",[],"checked")
        check(row==dict(self.report,local_fence_verified=True))
        return row

    def call(self,op,*args,remaining):
        check(remaining>0 and op in OPS and len(args)==OPS[op])
        check(self.state==("checked" if op=="restore" else "active"))
        return self.exchange(op,args,"active")

    def close(self):
        if self.state=="closed":
            return
        try:
            check(self.exchange("close",[],"closed")==dict(closed=True))
        finally:
            self.state="closed"
            self.disconnect()


def serve(frames,channel,window,head,profile,backend,roster,retained,
          read_barrier,claim,read_phase):
    """read_barrier and read_phase originate outside this command stream.
    Outer guest holds the physical lease until confirmed close or provider STOP.
    """
    check(head.height==5 and frames.stop==window.stop and channel.seat in SEATS)
    validate_head(head)
    state="new"
    seq=0
    while True:
        window.guard()
        msg=frames.read()
        seq+=1
        ctx=context(window,channel.seat,channel.device,seq)
        check(set(msg)=={"context","op","args"} and pin(msg["context"])==pin(ctx))
        op,args=msg["op"],msg["args"]
        check(type(args) is list)
        remaining=window.stop-window.guard()
        if op=="close" and not args:
            channel.close()
            frames.send(dict(context=ctx,value=dict(closed=True)))
            return
        if state=="new":
            check(op=="report" and not args)
            report=channel.inspect_parent(head)
            value=report
            state="observed"
        elif state=="observed":
            check(op=="attach" and len(args)==2)
            barrier,renewed=args
            reports=read_barrier()
            check(set(reports)==set(SEATS) and reports[channel.seat]==pin(report))
            check(barrier==pin(dict(run=window.run,stop=window.stop,tip=head.tip,reports=reports)))
            def renew():
                verify_floor(head,retained,renewed,profile,backend,window.guard(),window.stop)
            channel.attach(parent=head,floor_tip=head.tip,read_phase=read_phase,
                report=report,cohort_pin=barrier,consume_barrier=claim,check_renewal=renew,
                stock_restore=[roster,dict(retained=retained,renewed=renewed)])
            value=dict(attached=barrier)
            state="attached"
        elif state=="attached":
            check(op=="preflight" and not args)
            value=channel.preflight(remaining)
            state="checked"
        else:
            check(op in OPS and len(args)==OPS[op] and (state=="checked")== (op=="restore"))
            value=channel.call(op,*args,remaining=remaining)
            state="active"
        window.guard()
        frames.send(dict(context=ctx,value=value))
