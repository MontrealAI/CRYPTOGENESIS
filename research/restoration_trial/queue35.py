"""Same signed inputs, three counterfactual rankings and one actual settlement."""
from contextlib import closing
import json
from pathlib import Path
import sys
from time import perf_counter

from cryptogenesis import codec, opening_restoration
from qualification.live_admission import TransferQueue
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from bind32 import need
if sys.argv[1:2] == ["--review36"]:
    from bind36 import PIN
    del sys.argv[1]
    EDITION = "36"
else:
    from bind35 import PIN
    EDITION = "35"
from ordering34 import Request, order, audit
from trial import Simultaneous


def study(root):
    need(opening_restoration.PINS["package"] == PIN, "edition")
    root.mkdir()
    x = Simultaneous()
    x.setUp()
    f, t = x.f, x.t
    chain = f.chain
    actors = ["worker", "reviewer", "arbiter"]
    (root/"origin").write_bytes(codec.canonical(f.genesis))

    def pay(a, b, amount):
        return f.spending_envelope(f.payment(a, b, amount), committee=False)

    def seal(tx):
        block = t.seal(tx)
        (root/str(chain.height)).write_bytes(codec.canonical(block))

    for name in actors:
        seal(pay("founder", name, 1000))
    rows = []
    with closing(TransferQueue(root/"pool", chain, governed=True)) as pool:
        for i in range(9):
            start = perf_counter()
            k = i % 3
            arrival = actors[k:]+actors[:k]
            items = [pay(a, "founder", 1) for a in arrival]
            for item in items:
                need(not pool.admit(chain, item)["duplicate"] and pool.admit(chain, item)["duplicate"],
                     "duplicate journal")
            requests = [Request(j, 0, (0, 0, 0, 0), j == 2 and k == 2, 9, j, False)
                        for j in range(3)]
            ranked = order(requests, "batch", i)
            audit(requests, ranked, 3, i)
            ranks = dict(incumbent=[items.index(v) for v in pool.pending()],
                         fifo=[0, 1, 2], batch=[r.serial for r in ranked])
            policy = tuple(ranks)[(i//3+k) % 3]
            need(all(sorted(v) == [0, 1, 2] for v in ranks.values()), "coverage")
            if k == 2:
                need(ranks["batch"][0] == 2, "priority")
            times = []
            for j in ranks[policy]:
                seal(items[j])
                times.append(perf_counter()-start)
                pool.prune(chain)
            need(not pool.pending(), "retained work")
            rows.append(dict(round=i, arrival=arrival, ranks=ranks, applied=policy,
                             exception=k == 2, completion_s=times))
    cold = StandardNativeLedger(codec.loads((root/"origin").read_bytes()), StandardCrypto())
    for i in range(1, 31):
        cold.commit(codec.loads((root/str(i)).read_bytes()))
    need(cold.tip == chain.tip and cold.state_commitment() == chain.state_commitment(), "cold replay")
    need(all(cold.state["accounts"][n]["balance"] == 910 for n in actors), "actor debits")
    print(json.dumps(dict(height=cold.height, origin=cold.chain_id, tip=cold.tip, rows=rows), indent=2))


if __name__ == "__main__":
    study(Path(sys.argv[1]))
