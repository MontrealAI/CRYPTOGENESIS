"""Additional private TEST only. Uses the unchanged companion, fresh identities, and no live data."""
import json
import sys
from pathlib import Path
from cryptogenesis import codec, ledger as L, wallet
import aurarchy as A
import q17
from aur_run import CHARTER, R, G
from q17 import check, F


def extend(chain, root, trust, keys, refusals, founder):
    events = []

    def sign(actor, msg):
        return wallet.sign_message(chain.crypto, keys[actor], msg)

    def decide(action, data, roles):
        body = chain.proposal(action, data, chain.height+5)
        return dict(body=body, signatures={r: sign(data["seat"] if r=="accept" else r, F.message(r,body)) for r in roles})

    def seal(item):
        body = chain.prepare_block([item])
        block = dict(body=body, certificate={v:sign(v,chain.finality_message(body)) for v in ("v1","v2","v3")})
        receipt = chain.commit(block)
        status = F.status(chain.state["a27"])
        (root/str(chain.height)).write_bytes(codec.canonical(dict(block=block,receipt=receipt,status=status)))
        events.append(dict(height=chain.height, action=item["body"].get("action",item["body"]["kind"]),
                           status=status, permit=bool(chain.state["aur"]["permit"])))

    def assign(names):
        data = A.assignment(chain.state, "gov-3", names)
        seal(decide("aur-assign",data,["founder","accept"]+[r for r in G if r!="gov-3"]+R))

    def refuse(label,item,reason):
        before = chain.tip,chain.state
        try:
            chain.prepare_block([item])
        except L.LedgerError as err:
            check(reason in str(err),str(err))
            refusals[label] = str(err)
        else:
            raise ValueError(label)
        check(before==(chain.tip,chain.state),"changed after refusal")

    def sim(version):
        return decide("aur-run",dict(version=version,output=A.aur_cases.solar()),["agent"])

    def admit(version):
        data = A.charter(chain.state,chain.height+16)
        if version==3:
            refuse("stale seat count",decide("aur-charter",data,CHARTER),"Governor quorum")
        seal(decide("aur-charter",data,CHARTER+(["gov-6"] if version==3 else [])))
        check(chain.state["a27"]["remaining"]==7,"reservation")
        chain.prepare_block([sim(version)])

    def cancelled(version,reason):
        check(not chain.state["aur"]["permit"] and chain.state["a27"]["remaining"]==8,"unreleased")
        refuse(reason,sim(version),"stopped")

    assign(["veritas"])
    admit(1)
    assign(["horizon","veritas"])
    check(chain.state["aur"]["permit"],"unrelated lead should not force renewal")
    chain.prepare_block([sim(1)])
    assign([])
    cancelled(1,"relevant lead retired")
    admit(2)
    data = dict(seat="gov-6",control="fixture-six",policy=L.make_policy(keys["gov-6"].values()),
                terms=F.TERMS, eligible=True,voluntary=True,conflict=False,unlinked=True,evidence="six")
    seal(decide("appoint",data,["founder","accept"]+R))
    cancelled(2,"electorate changed")
    admit(3)
    keys["next"] = wallet.new_keys(chain.crypto,L.PQ_ONLY_ALGORITHMS)
    body = chain.transaction("rotate","human",dict(policy=dict(L.make_policy(keys["next"].values()),version=3)))
    seal(L.envelope(body,sign("human",L.tx_message(body)),sign("next",L.proof_message(body))))
    cancelled(3,"principal credentials replaced")
    return dict(height=chain.height,tip=chain.tip,events=events,refusals=refusals,origin=trust["origin"])


if __name__=="__main__":
    mode,folder=sys.argv[1:]
    out=Path(folder)
    root=out/"history"
    if mode=="run":
        out.mkdir()
        result=q17.run(root,A.commitment(A.manifest()),A.Companion,extend)
        (out/"events.json").write_text(json.dumps(result,indent=2))
    else:
        check(mode=="replay","mode")
        result=json.loads((out/"events.json").read_text())
    chain=q17.replay(root,q17.read(root/"trust"),result["height"],A.Companion)
    check(chain.tip==result["tip"] and chain.chain_id==result["origin"],"mismatched replay")
    check(sum(a["balance"] for a in chain.state["accounts"].values())==300,"supply")
    print(json.dumps(dict(tip=chain.tip,height=chain.height,status=F.status(chain.state["a27"])),indent=2))
