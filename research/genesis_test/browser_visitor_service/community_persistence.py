"""Independent Ubuntu history replay from the authenticated controller stream.
Only the pinned controller can report persistence. Do not trust browser status.
"""
from hashlib import sha256
from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from community_h5_policy import check, pin
from community_owner_pipe import parse, encode
from guarded_h2_round import SEATS, RUNTIME


def receipt(window,head,cp,rows):
    check(set(rows)==set(SEATS))
    return dict(run=window.run,stop=window.stop,height=head.height,tip=head.tip,
                state=head.state_commitment(),checkpoint=sha256(encode(cp)).hexdigest(),rows=rows)


def summaries(rounds,head):
    return {s:rounds.measure(s,head) for s in SEATS}


class Evidence:
    def __init__(self,directory,window,profile,rows,identities):
        check(len(rows)==5 and set(identities)==set(SEATS) and len(set(identities.values()))==4)
        self.directory,self.window,self.profile=directory,window,profile
        self.ids=identities
        self.rows=list(rows)
        self.last=None

    def record(self,head,cp,proof,seal=None):
        self.window.guard()
        check(proof==receipt(self.window,head,cp,proof["rows"]))
        height=head.height
        if self.last is None:
            check(height==5 and self.rows[-1][1]==cp and seal is None)
            label="initial"
        elif seal is None:
            check(height==5 and self.last[0]==5 and self.label=="initial")
            label="renewed"
        else:
            check(height==len(self.rows)+1 and self.label!="initial" and
                  seal["native_block"]["body"]["parent_hash"]==self.last[1])
            label="advanced"
        for seat,row in proof["rows"].items():
            check(row==dict(seat=seat,runtime=RUNTIME,identity=self.ids[seat],
                profile=pin(self.profile),height=height,tip=head.tip,
                state=head.state_commitment(),pending=[]))
        name="public-"+self.window.run+"-"+str(height)+"-"+label
        doc=dict(report=proof,checkpoint=cp,seal=seal)
        path=self.directory/(name+".json")
        limit=head.round_envelope_budget+(3<<20)
        wallet.write_json(path,doc,max_bytes=limit)
        check(wallet._read_regular(path,private=True,max_bytes=limit)==doc)
        self.window.guard()
        if seal is None:
            self.rows[-1]=(self.rows[-1][0],cp)
        else:
            self.rows.append((seal,cp))
        self.label=label
        self.last=(height,head.tip,head.state_commitment())

    def committed(self,height,tip,state):
        self.window.guard()
        return self.last==(height,tip,state)

    def history(self):
        return dict(policy=self.profile["policy"],seals=[s for s,c in self.rows],
                    checkpoints=[c for s,c in self.rows])
