import port as p
class Network:
 def __init__(self):
    self.seats=[p.Seat(n) for n in p.SEATS]
    self.lab=p.LabWallet({s.identity:p.policy(s.keys) for s in self.seats})
    self.doc=self.lab.profile()
    self.doc["receipts"]=[]
    for s in self.seats: assert s.bind(self.doc)==self.doc['chain']
 def settle(self,item):
    for s in self.seats: s.start(item)
    import time,qualification.distributed_peer as dp; time.sleep(dp.LEADER_WAIT+.005)
    frames=[]
    for step in range(20):
        rows=[s.step(frames) for s in self.seats]
        if __name__=="__main__": print(step,[(r["own"],r["decided"],r["round"]) for r in rows])
        frames=[r['frame'] for r in rows]
        seal=next((r['seal'] for r in rows if r['seal']),None)
        if seal: break
    if not seal: raise RuntimeError("quorum unavailable")
    assert len({s.finish(seal) for s in self.seats})==1
    cp=self.lab.advance(seal)
    block=seal['native_block']
    state=self.lab.current
    packet=p.submission.browser_settlement(state,cp,lambda h:block['body'],p.transaction_id(item),state.height)
    receipt=dict(packet=packet,certificate=block['certificate'])
    for k,v in zip(['seals','checkpoints','receipts'],[seal,cp,[receipt]]):self.doc[k].append(v)
    return state.height
if __name__=='__main__':
 import tempfile,os
 with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    n=Network()
    for i in range(3): print(n.settle(n.lab.pay("sponsor","recipient",1)),flush=True)
    print(p.replay(n.doc,False)['tip'])
