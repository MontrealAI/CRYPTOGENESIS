"""Four pinned original seats. Trusted deployment supplies existing mount and barrier IO."""
from community_public_seat import verify_floor
from community_public_round import SEATS
from community_h5_policy import check, pin, TIP
from cryptogenesis import wallet


class Cohort:
    def __init__(self, rounds, head, profile, backend, window, expected, consume, phase):
        self.rounds,self.head,self.profile,self.backend=rounds,head,profile,backend
        self.window,self.consume,self.phase=window,consume,phase
        self.state="hold"
        check(set(expected)==set(SEATS) and window.stop==rounds.deadline)
        check(len(set(x.device for x in rounds.channels.values()))==4)
        self.reports={}
        for seat in SEATS:
            window.guard()
            row=rounds.channels[seat].inspect_parent(head)
            check(pin(row)==expected[seat])
            rounds.measure(seat,head,row)
            self.reports[seat]=row
        self.barrier=pin(dict(run=window.run,stop=window.stop,tip=head.tip,reports=expected))
        wallet.write_json(rounds.root/"cohort-read-only.json",dict(barrier=self.barrier,reports=expected))
        self.state="observed"

    def activate(self, roster, retained, renewed, floor_tip):
        check(self.state=="observed" and pin(floor_tip)==TIP)
        self.state="hold"
        def renewal():
            verify_floor(self.head,retained,renewed,self.profile,self.backend,self.window.guard(),self.window.stop)
        renewal()
        stock=[roster,dict(retained=retained,renewed=renewed)]
        for seat in SEATS:
            self.window.guard()
            self.rounds.channels[seat].attach(parent=self.head,floor_tip=floor_tip,
                read_phase=self.phase,report=self.reports[seat],cohort_pin=self.barrier,
                consume_barrier=self.consume,check_renewal=renewal,stock_restore=stock)
        result=self.rounds.restore_public(self.head,roster,retained,renewed,self.profile,
                                          self.backend,floor_tip=floor_tip)
        self.window.guard()
        self.state="restored"
        return result
