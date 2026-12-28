"""Native service sample for study35.md. No network or retained chain."""
from itertools import product
import json
from pathlib import Path
import platform
import resource
import sys
from time import perf_counter, process_time

from cryptogenesis import codec, opening_restoration as restoration
from qualification.chartered_controller import installed_host
from bind32 import need
if sys.argv[1:2] == ["--review36"]:
    from bind36 import PIN
    del sys.argv[1]
    EDITION = "36"
else:
    from bind35 import PIN
    EDITION = "35"
from ordering34 import workload, admission, order, audit


def cells():
    policies = ("fifo", "fee", "batch")
    for index, seed in enumerate((17, 43, 99)):
        for demand, loss in product((16, 32, 48), range(3)):
            offers = workload(seed, demand, loss)[:demand]
            need([r._replace(seen=()) for r in offers] ==
                 [r._replace(seen=()) for r in workload(seed, demand, 0)[:demand]], "matching")
            visible = [r for r in offers if admission(r) <= 4]
            for policy in policies[index:] + policies[:index]:
                winner = order(visible, policy, seed)[0]
                batch = order(visible, "batch", seed)
                audit(visible, batch[:1], 1, seed)
                need(winner.urgent == any(r.urgent for r in visible), "priority")
                yield dict(seed=seed, demand=demand, lost=loss, policy=policy,
                           unseen=demand-len(visible), pending=len(visible)-1,
                           targeted=sum(r.targeted for r in offers), selected=winner.serial,
                           urgent=winner.urgent, batch_rank=batch.index(winner)+1,
                           observation_tick=admission(winner), wait_ticks=4-winner.sent,
                           payee=("worker", "reviewer", "arbiter")[winner.tenant % 3], amount=winner.serial+1)


def run(root):
    from trial import Simultaneous
    root.mkdir()
    fixture = Simultaneous()
    fixture.setUp()
    t, f = fixture.t, fixture.f
    chain = f.chain
    (root/"origin").write_bytes(codec.canonical(f.genesis))
    results = []
    archive = (root/"origin").stat().st_size
    for row in cells():
        before = chain.state["accounts"]
        start, cpu = perf_counter(), process_time()
        body = f.payment("founder", row["payee"], row["amount"])
        block = t.seal(f.spending_envelope(body, committee=False))
        elapsed, used = perf_counter()-start, process_time()-cpu
        after = chain.state["accounts"]
        fee = before["founder"]["balance"]-after["founder"]["balance"]-row["amount"]
        who = row["payee"]
        need(fee == 9 and after[who]["balance"]-before[who]["balance"] == row["amount"], "effects")
        need(sum(a["balance"] for a in after.values()) == 10**18, "supply")
        raw = codec.canonical(block)
        (root/str(chain.height)).write_bytes(raw)
        archive += len(raw)
        results.append(dict(row, height=chain.height, service_s=elapsed, cpu_s=used,
                            fee_atoms=fee, block_bytes=len(raw), archive_bytes=archive,
                            state_bytes=len(codec.canonical(chain.state)),
                            certificate_bytes=len(codec.canonical(block["certificate"]))))
        print(chain.height, elapsed, flush=True)
    (root/"results.json").write_text(json.dumps(dict(
        rows=results, host=installed_host(), origin=chain.chain_id, state=chain.state_commitment(),
        tip=chain.tip, platform=platform.platform(), python=platform.python_version(),
        peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss), indent=2))


def replay(root):
    from qualification.unified_network import StandardCrypto
    from qualification.unified_rules import StandardNativeLedger
    from cryptogenesis import ledger, crypto
    def stop(*args, **kwargs):
        raise RuntimeError("verification only")
    StandardCrypto.generate = StandardCrypto.sign = stop
    crypto.OpenSSLCrypto.generate = crypto.OpenSSLCrypto.sign = stop
    start = perf_counter()
    data = json.loads((root/"results.json").read_text())
    chain = StandardNativeLedger(codec.loads((root/"origin").read_bytes()), StandardCrypto())
    need(chain.chain_id == data["origin"] and installed_host() == data["host"], "origin or build")
    need(len(data["rows"]) == 81, "history length")
    archive = (root/"origin").stat().st_size
    for i, (row, expected) in enumerate(zip(data["rows"], cells(), strict=True), 1):
        need(all(row[k] == v for k, v in expected.items()) and row["height"] == i, "workload")
        b = codec.loads((root/str(i)).read_bytes())
        tx, = b["body"]["transactions"]
        need(tx["body"]["payload"] == dict(to=row["payee"], amount=row["amount"], fee=9)
             and tx["body"]["actor"] == "founder", "payment")
        if i == 2:
            fresh = StandardNativeLedger(codec.loads((root/"origin").read_bytes()), StandardCrypto())
            try:
                fresh.commit(b)
            except ledger.LedgerError:
                need(fresh.height == 0, "partial history")
            else:
                raise ValueError("history gap accepted")
        chain.commit(b)
        size = len(codec.canonical(b))
        archive += size
        need(row["fee_atoms"] == 9 and row["block_bytes"] == size and
             row["archive_bytes"] == archive and row["state_bytes"] == len(codec.canonical(chain.state))
             and row["certificate_bytes"] == len(codec.canonical(b["certificate"])), "resource record")
    need(chain.tip == data["tip"] and chain.state_commitment() == data["state"], "terminal")
    print(json.dumps(dict(replay_s=perf_counter()-start, height=chain.height, gap_refused=True,
                          peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))


if __name__ == "__main__":
    need(restoration.PINS["package"] == PIN and restoration.PROFILE == f"sovereign.r{EDITION}.isolated.test.1",
         "installed review profile required")
    {"run": run, "replay": replay}[sys.argv[1]](Path(sys.argv[2]))
