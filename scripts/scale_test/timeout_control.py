"""Real installed TEST peers. Make one incoming report stale only in the collector."""
from contextlib import nullcontext
from pathlib import Path
import shutil
import sys
from time import monotonic
from unittest.mock import patch
from qualification import committee_rotation_campaign as c

sys.path.insert(0,str(Path(__file__).resolve().parent))
from subset_evidence import capture_adapter


def run(root, library, kind):
    if not sys.flags.isolated or not __debug__ or kind not in {"original","instrumented","clean"}:
        raise ValueError("isolated installed control required")
    case = dict(control=kind, roster=9, fault="none" if kind=="clean" else "stale incoming report",
                proof_allowance=shutil.disk_usage(root.parent).free*7//10)
    context = nullcontext()
    if kind != "original":
        import timeout_evidence as evidence
        context = evidence.capture(c)

    def inject(peers, item, label, **kw):
        if kind == "clean" or label != "rotate committee" or "role" in case:
            return collect(peers,item,label,**kw)
        new = sorted(set(item["body"]["payload"]["change"]["members"]) - set(peers.chain._state["validators"]))
        role = new[0]
        status = peers.status
        before = status(role)
        case.update(role=role, joining=new, reported_height=before["height"], height=peers.chain.height+1)
        started = monotonic()

        def stale(name):
            return before if name == role else status(name)

        try:
            with patch.object(peers,"status",stale):
                return collect(peers,item,label,**kw)
        finally:
            case["duration_ms"] = round(1000*(monotonic()-started))
            case["actual_height"] = status(role).get("height")

    try:
        with context, capture_adapter():
            collect = c.Peers.collect
            with patch.object(c.Peers,"collect",inject):
                c.run(root,library,operators=9,paged_contacts=9,incremental_payees=True,
                      bounded_follower_sync=True,share_runtime_code=True,shared_public_proofs=True,
                      public_proof_reservation=case["proof_allowance"],duty_epochs=6,disjoint=True,coverage_first=True)
    except c.LedgerError as error:
        if str(error) != "TEST operators did not complete rotate committee" or kind == "clean":
            raise
        case["failure"] = str(error)
        print(case,flush=True)
        c.wallet.write_json(root/"control.json",case)
        assert case["duration_ms"] >= 100000 and case["reported_height"] == 11 and case["actual_height"] == 12
        assert not (root/"seals"/"00000012").exists() and not (root/"report.json").exists()
        if kind == "original":
            assert not (root/"adverse").exists()
        else:
            data = evidence.replay(root, 12)
            assert data["certificate"] and data["phase"] == "all-role-report"
            assert data["samples"][case["role"]]["phase"] == "durable-before-report"
            assert len(data["samples"]) == 9
            assert all(sum(any(v["phase"]==p for v in j["verified"]) for j in
                           data["journals"].values()) >= 3 for p in ("prevote","precommit","application"))
    else:
        assert kind == "clean"
        c.wallet.write_json(root/"control.json",case)


if __name__ == "__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
