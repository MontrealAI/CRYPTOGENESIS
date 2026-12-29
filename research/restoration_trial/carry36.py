"""One disposable native history. Replace a local queue, never the constitution."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sys
from time import perf_counter_ns

from cryptogenesis import codec, crypto, founder_authority as fa, ledger, opening_restoration
from qualification.chartered_controller import installed_host
from qualification.live_admission import TransferQueue
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from bind32 import need
from bind36 import PIN


def run(root):
    from trial import Simultaneous
    root.mkdir()
    trial = Simultaneous()
    trial.setUp()
    f, t = trial.f, trial.t
    chain = f.chain
    (root/"origin").write_bytes(codec.canonical(f.genesis))
    first = f.spending_envelope(f.payment("founder", "worker", 1000), committee=False)
    (root/"1").write_bytes(codec.canonical(t.seal(first)))
    due = f.spending_envelope(f.payment())
    failures = {}

    def refuse(pool, name, item):
        before = pool.pending()
        try:
            pool.admit(chain, item)
        except ledger.LedgerError as e:
            failures[name] = str(e)
        else:
            raise ValueError("accepted " + name)
        need(pool.pending() == before, "changed on refusal")

    start = perf_counter_ns()
    with closing(TransferQueue(root/"original", chain, governed=True)) as pool:
        for role in ("approvals", "signatures"):
            refuse(pool, role, dict(due, **{role: {}}))
        refuse(pool, "ceiling", f.spending_envelope(f.payment(amount=999)))
        need(not pool.admit(chain, due)["duplicate"], "initial")
        refuse(pool, "overlap", f.spending_envelope(f.payment(amount=99)))
        pending, = pool.pending()
        (root/"unpaid").write_bytes(codec.canonical(pending))
    old_ns = perf_counter_ns()-start
    # Retire original path. No signer needed to recover the admitted envelope.
    (root/"original").rename(root/"retired")
    start = perf_counter_ns()
    recovered = codec.loads((root/"unpaid").read_bytes())
    with closing(TransferQueue(root/"replacement", chain, governed=True)) as pool:
        changed = deepcopy(recovered)
        changed["body"]["payload"]["amount"] = 1
        refuse(pool, "changed", changed)
        need(not pool.admit(chain, recovered)["duplicate"], "reimport")
        need(pool.admit(chain, due)["duplicate"] and pool.pending() == [due], "retry")
        recovery_ns = perf_counter_ns()-start
        (root/"2").write_bytes(codec.canonical(t.seal(recovered)))
        # Simulate lost acknowledgement before the journal was pruned.
    with closing(TransferQueue(root/"replacement", chain, governed=True)) as pool:
        need(not pool.pending(), "stale entry")
        refuse(pool, "paid", due)
    print(json.dumps(dict(origin=chain.chain_id, tip=chain.tip, failures=failures,
                          original_with_checks_ns=old_ns, recovery_with_checks_ns=recovery_ns,
                          sizes={p.name:p.stat().st_size for p in root.iterdir()}), indent=2))


def replay(root):
    def stop(*args, **kwargs):
        raise RuntimeError("signing disabled")
    crypto.OpenSSLCrypto.sign = crypto.OpenSSLCrypto.generate = stop
    StandardCrypto.sign = StandardCrypto.generate = stop
    g = codec.loads((root/"origin").read_bytes())
    need(g["opening_continuity"]["admission_host"] == installed_host(), "host")
    chain = StandardNativeLedger(g, StandardCrypto())
    chain.commit(codec.loads((root/"1").read_bytes()))
    old = deepcopy(chain.state["accounts"])
    block = codec.loads((root/"2").read_bytes())
    tx, = block["body"]["transactions"]
    need(codec.canonical(tx) == (root/"unpaid").read_bytes() and
         tx["body"]["actor"] == "treasury" and
         tx["body"]["payload"] == dict(to="payee-0", amount=100, fee=9,
             reserve_mandate=chain.state[fa.FIELD]["reserve_mandates"]["treasury"]["id"]), "terms")
    fees = chain.split_fee(deepcopy(chain.state), 9)
    chain.commit(block)
    new = chain.state["accounts"]
    delta = {k:v["balance"]-old[k]["balance"] for k,v in new.items()}
    expected = {k:fees.get(k, 0) for k in old}
    expected["treasury"] -= 109
    expected["payee-0"] += 100
    need(sum(fees.values()) == 9 and delta == expected and sum(delta.values()) == 0 and
         chain.state[fa.FIELD]["reserve_mandates"]["treasury"]["spent_atoms"] == 109, "coverage")
    print(json.dumps(dict(origin=chain.chain_id, tip=chain.tip, debit=109, principal=100, fee=9, fee_credits=fees)))


if __name__ == "__main__":
    need(opening_restoration.PINS["package"] == PIN, "edition")
    {"run":run, "replay":replay}[sys.argv[1]](Path(sys.argv[2]))
