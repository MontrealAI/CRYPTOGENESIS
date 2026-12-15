"""Disconnected native fixture creation only. Never starts a service or accepts remote transactions."""
import json, os, tempfile, time
from pathlib import Path
from port import LabWallet, Seat, SEATS, policy, replay

def produce():
    nodes = [Seat(name) for name in [*SEATS,"seat-e"]]
    policies = {n.identity:policy(n.keys) for n in nodes}
    wallet = LabWallet(policies)
    data = wallet.profile()
    live = nodes[:4]
    for node in live:
        node.bind(data)

    def height(item, missing):
        group = [n for i,n in enumerate(live) if i!=missing]
        for n in group:
            n.start(item)
        time.sleep(.75)
        frames = []
        for _ in range(40):
            result = [n.step([f for j,f in enumerate(frames) if j!=i]) for i,n in enumerate(group)]
            frames = [r["frame"] for r in result]
            seal = next((r["seal"] for r in result if r["seal"]), None)
            if seal:
                for n in group:
                    n.finish(seal)
                live[missing].catchup(seal)
                data["seals"].append(seal)
                data["checkpoints"].append(wallet.advance(seal))
                return
            time.sleep(.1)
        raise ValueError("No native consensus")

    height(wallet.pay("alice","bob",4), 3)
    pending = wallet.pay("bob","alice",2)
    tx = wallet.motion("seat-e","seat-d",policies["seat-e"])
    height(wallet.approve(tx,nodes[4].prove(tx)), 0)
    nodes[4].bind(data)
    live[3] = nodes[4]
    height(pending, 1)
    height(wallet.pay("sponsor","recipient",2),0)
    replay(data)
    for n in nodes:
        n.store.close()
        n.queue.close()
    return data

if __name__=="__main__":
    dest = Path("native.json").resolve()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        result = produce()
    dest.write_text(json.dumps(result))
