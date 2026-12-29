"""Read signed queue evidence in a fresh process without signer fixtures."""
import json
from pathlib import Path
import sys

from cryptogenesis import codec, crypto, opening_restoration
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.chartered_controller import installed_host
from bind32 import need
if sys.argv[1:2] == ["--review36"]:
    from bind36 import PIN
    del sys.argv[1]
    EDITION = "36"
else:
    from bind35 import PIN
    EDITION = "35"
from ordering34 import Request, audit


def stop(*args, **kwargs):
    raise RuntimeError("signers disabled")


def check(root, receipt):
    StandardCrypto.sign = StandardCrypto.generate = stop
    crypto.OpenSSLCrypto.sign = crypto.OpenSSLCrypto.generate = stop
    g = codec.loads((root/"origin").read_bytes())
    chain = StandardNativeLedger(g, StandardCrypto())
    need(opening_restoration.PINS["package"] == PIN and
         g["opening_continuity"]["admission_host"] == installed_host() and
         chain.chain_id == receipt["origin"], "binding")
    names = ["worker", "reviewer", "arbiter"]
    need(len(receipt["rows"]) == 9 and receipt["height"] == 30, "coverage")
    for h in range(1, 4):
        block = codec.loads((root/str(h)).read_bytes())
        tx, = block["body"]["transactions"]
        need(tx["body"]["actor"] == "founder" and
             tx["body"]["payload"] == dict(to=names[h-1], amount=1000, fee=9), "opening")
        chain.commit(block)
    for i, row in enumerate(receipt["rows"]):
        k = i % 3
        arrival = names[k:]+names[:k]
        policy = ("incumbent", "fifo", "batch")[(i//3+k) % 3]
        need(row["round"] == i and row["arrival"] == arrival and row["applied"] == policy
             and row["exception"] is (k == 2), "schedule")
        ids, actual = {}, []
        for h in range(4+3*i, 7+3*i):
            block = codec.loads((root/str(h)).read_bytes())
            tx, = block["body"]["transactions"]
            who = arrival.index(tx["body"]["actor"])
            need(who not in ids and tx["body"]["payload"] == dict(to="founder", amount=1, fee=9), "effect")
            ids[who] = codec.digest("unified-live-transfer-v1", tx)
            actual.append(who)
            chain.commit(block)
        ranks = row["ranks"]
        need(sorted(ids, key=ids.get) == ranks["incumbent"] and ranks["fifo"] == [0, 1, 2]
             and actual == ranks[policy], "signed order")
        eligible = [Request(j, 0, (0, 0, 0, 0), k == j == 2, 9, j, False) for j in range(3)]
        need(sorted(ranks["batch"]) == [0, 1, 2], "batch coverage")
        audit(eligible, [eligible[j] for j in ranks["batch"]], 3, i)
    need(chain.tip == receipt["tip"] and all(chain.state["accounts"][n]["balance"] == 910
                                             for n in names), "terminal")
    print("PASS 30 native blocks, 9 matched sets, 27 signed queue effects")


if __name__ == "__main__":
    check(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()))
