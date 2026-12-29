"""Separate disposable R311-04/06 control. Q17 heights 1-15 are setup only."""
import json
from pathlib import Path
import sys

from cryptogenesis import codec, ledger as L, wallet
from aur_run import G, R
import q17
from q17 import check, F, read
import rise as X


def extend(chain, root, trust, keys, refusals, founder):
    check(chain.height == 15, "unexpected Q17 boundary")

    def sign(role, message):
        return wallet.sign_message(chain.crypto, keys[role], message)

    def decision(action, data, roles):
        body = chain.proposal("rise-" + action, data)
        return dict(body=body, signatures={r: sign(r, F.message(r, body)) for r in roles})

    def seal(item):
        body = chain.prepare_block([item])
        block = dict(body=body, certificate={v: sign(v, chain.finality_message(body))
                                             for v in ("v1", "v2", "v3")})
        receipt = chain.commit(block)
        record = dict(block=block, receipt=receipt, status=F.status(chain.state["a27"]))
        (root / str(chain.height)).write_bytes(codec.canonical(record))

    seal(decision("open", X.mandate(chain.state, chain.height + 10), sorted(X.APPROVALS) + G[1:] + R))
    check(X.reserved(chain.state["rise"]) == (19, 4), "initial coverage")
    first = dict(version=1, generation=1)
    proposal = X.work.propose(chain.chain_id, 1, {})
    seal(decision("submit", dict(**first, proposal=proposal), ["agent"]))
    seal(decision("accept", dict(**first, evidence=X.commitment(proposal)), R))
    seal(decision("settle", dict(**first, claim=X.commitment(chain.state["rise"]["claim"])), ["admitter"]))
    second = dict(version=1, generation=2)
    seal(decision("release", second, ["human"]))
    # Keep this non-certified probe for keyless verification of the stop.
    proof = X.commitment(chain.state["rise"]["rounds"][0])
    probe = decision("invest", dict(**second, amount=5, earned=proof), ["provider"])
    (root / "declined").write_bytes(codec.canonical(probe))
    return chain.tip


def replay(root):
    trust = read(root / "trust")
    chain = q17.replay(root, trust, 19, X.Ascent)
    before = chain.state["rise"]
    check(X.reserved(before) == (10, 0) and not before["invested"] and before["available"] == 5,
          "expected unused customer reservation with no automatic investment")
    record = read(root / "20")
    item, = record["block"]["body"]["transactions"]
    check(item["body"]["action"] == "rise-release" and set(item["signatures"]) == {"human"}, "withdrawal")
    check(chain.commit(record["block"]) == record["receipt"] and
          F.status(chain.state["a27"]) == record["status"], "withdrawal receipt")
    r = chain.state["rise"]
    check(r["stopped"] == "withdrawn" and not r["claim"] and not r["grant"] and not r["invested"]
          and X.reserved(r) == (0, 0) and r["available"] == 5, "release or retained earnings")
    check(r["rounds"] == before["rounds"] and len(r["rounds"]) == 1 and r["rounds"][0]["receipt"] == 19,
          "first receipt lost or repeated")
    accounts = {k: a["balance"] for k, a in chain.state["accounts"].items()}
    check(accounts == dict(human=88, agent=107, provider=17, reserve=88) and sum(accounts.values()) == 300,
          "unsettled or extra debit")
    saved = chain.tip, chain.state
    try:
        chain.prepare_block([read(root / "declined")])
    except L.LedgerError as err:
        check("no available earnings or authority" in str(err), str(err))
    else:
        raise ValueError("reinvested after withdrawal")
    check(saved == (chain.tip, chain.state), "partial effect")
    return dict(origin=chain.chain_id, tip=chain.tip, height=chain.height, setup=15, supplemental=5,
                balances=accounts, released=10, invested=r["invested"], earned=r["available"],
                receipt=19, reserved=list(X.reserved(r)), stopped=r["stopped"], reinvestment="refused")


if __name__ == "__main__":
    mode, folder = sys.argv[1:]
    root = Path(folder) / "history"
    if mode == "run":
        root.parent.mkdir()
        tip = q17.run(root, X.commitment(X.manifest()), X.Ascent, extend)
        result = replay(root)
        check(result["tip"] == tip, "run mismatch")
        (root.parent / "events.json").write_bytes(codec.canonical(result))
    else:
        check(mode == "replay", "mode")
        result = replay(root)
        check(result == read(root.parent / "events.json"), "different replay")
    print(json.dumps(result, indent=2))
