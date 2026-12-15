"""Read-only JOIN-1 archive. Compare this entire result against the native build."""
import json
import hashlib
import sys
from pathlib import Path

import port
from cryptogenesis import ledger
from cryptogenesis.codec import canonical, digest, loads
from sovereign_compute import native, native_sdk


def require(ok, why):
    if not ok:
        raise ValueError(why)


def historical_jobs_only():
    """Remove the eager VM constructor in the disposable archive worker only.

    All guest code is outside this reader. Preserve the pinned runtime constants
    and exception class, with no installation, validation or execution methods.
    """
    require(sys.platform == "emscripten", "browser archive only")
    path = Path(native.__file__).with_name("runtime.py")
    require(hashlib.sha256(path.read_bytes()).hexdigest() ==
            "01621ccb2b748f320b6fa59d899cde7a7e9d2e8b30422ad4274c5176af4e81f9", "runtime revision")
    require("sovereign_compute.runtime" not in sys.modules, "runtime already loaded")
    src = path.read_text().split("@lru_cache(maxsize=4)")[0]
    src = src.replace("import wasmtime\nfrom wasmtime import _ffi", "")
    path.write_text(src + """
class ExecutionFailure(Exception):
    pass

class Executor:
    def __init__(self, *, native):
        if not native:
            raise RuntimeError("Not a native Job")
    def __getattr__(self, name):
        raise RuntimeError("Guest VM unavailable in archive")
""")


def probes(chain, work, h):
    """Unsigned simulations on a copy. No branch, no voting, no new blocks."""
    initial = chain.state_commitment()
    cases = {
        3: [("alice", "job_cancel", True), ("sponsor", "job_refund", False),
            ("alice", "job_settle", False)],
        4: [("sponsor", "job_dispute", True), ("bob", "job_dispute", False)],
        8: [("alice", "job_settle", True), ("bob", "job_settle", False)],
        9: [("alice", "job_settle", False), ("sponsor", "job_refund", False)],
    }
    results = []
    for actor, action, wanted in cases.get(h, []):
        terms = {"job": work}
        if action == "job_dispute":
            terms["challenge"] = digest("join-archive-preview", [chain.tip, work])
        proposal = chain.transaction("compute", actor, {"action": action, "input": terms}, valid_for=1)
        try:
            outcome = native_sdk.simulate(chain, proposal)["execution"]
            require(outcome["status"] == "committed", "unexpected simulation status")
            accepted = True
        except ledger.LedgerError as exc:
            outcome = str(exc)
            accepted = False
        require(accepted == wanted and initial == chain.state_commitment(), "preview divergence")
        results.append([h, actor, action, outcome])
    return results


def check(data, pin):
    require(data["chain"] == pin["chain"] and data["pin"] == pin["pin"]
            and port.digest(data["checkpoints"][0]) == pin["head"]
            and port.digest(data["genesis"]) == pin["genesis"], "wrong archive")
    double = pin["kind"] == "continuity"
    jobs = double or pin["kind"] == "jobs"
    require(len(data["seals"]) == pin["height"] == len(data["checkpoints"]), "wrong length")
    if not jobs or double:
        require(len(data["receipts"]) == pin["height"], "missing receipts")
    for seal in data["seals"]:
        tx, = seal["native_block"]["body"]["transactions"]
        body = tx["body"]
        if jobs:
            require(body["kind"] in ("transfer", "replace_validator", "advance_profile", "sponsor_account") or
                    (body["kind"] == "compute" and body["payload"]["action"] in
                     ("job_commission", "job_submit", "job_review", "job_accept", "job_settle")),
                    "unsupported Job history")
        else:
            require(body["kind"] in ("transfer", "sponsor_account"), "unsupported payment history")
    head, _, rows = port.replay(data, False, recover=True)
    require(rows[0]["receipt"]["block_hash"] == pin["tip"] and head.tip == pin["last"], "wrong tip")
    result = []
    trials = []
    work = "join-qualification"
    if jobs:
        cursor = port.StandardNativeLedger(data["genesis"], port.c)
    for h, (row, seal) in enumerate(zip(rows, data["seals"], strict=True), 1):
        block = seal["native_block"]
        tx = block["body"]["transactions"][0]["body"]
        payload = tx["payload"]
        kind = payload.get("action", payload.get("stage", tx["kind"]))
        require(len(row["certificate"]) >= 3 and all(set(v) == set(port.PREFIX)
                for v in block["certificate"].values()), "dual quorum")
        escrow = 0
        if jobs:
            cursor = port.verify_certified(cursor, seal)
            require(cursor.state_commitment() == row["receipt"]["state_root"], "state mismatch")
            compute = cursor.state.get("compute", {})
            require(not compute.get("contracts"), "guest program not supported")
            records = compute.get("jobs", {})
            job = records.get("join-followup" if double and h >= 17 else work, {})
            escrow = sum(j["escrow"] for j in records.values())
            if double:
                require(escrow == (40 if 8 <= h <= 13 else 5 if 17 <= h <= 20 else 0), "escrow")
            else:
                require(escrow == (40 if 3 <= h <= 8 else 0), "escrow")
                trials.extend(probes(cursor, work, h))
            require(sum(a[0] for a in row["accounts"].values()) + escrow == 10000, "supply")
        result.append(dict(height=h, id=row["ids"][0], settlement=row["settlements"][0],
                           state=row["receipt"]["state_root"], kind=kind, actor=tx["actor"],
                           to=payload.get("to", payload.get("account")), fee=row["fees"],
                           amount=payload.get("amount"), votes=len(row["certificate"]), escrow=escrow))
        if double:
            result[-1]["work"] = job or None
    if double:
        require(len(rows) == 21 and len(records) == 2, "unexpected history")
        sponsor = result[2]["actor"]
        require(sponsor == result[4]["actor"] == result[5]["actor"] and
                rows[4]["accounts"][sponsor] == [70,2] and rows[5]["accounts"][sponsor] == [60,3],
                "returning address")
        require([r["height"] for r in result if r["kind"]=="job_settle"] == [14,21], "payouts")
        for h in (14,21):
            paid = result[h-1]["work"]
            worker = paid["worker"]
            require(paid["sponsor"] == sponsor and paid["status"] == "settled", "same sponsor")
            require(rows[h-1]["accounts"][worker][0]-rows[h-2]["accounts"][worker][0]
                    == paid["amount"] - rows[h-1]["fees"], "payout")
        require(result[13]["work"]["worker"] != result[20]["work"]["worker"], "different workers")
        for until, end in ((6,14),(16,21)):
            prefix = result[:until]
            grants = [event["to"] for event in prefix if event["kind"]=="sponsor_account"]
            require(len(grants) == len(set(grants)) == 2, "grant count")
            report = dict(grants=len(grants), blocks=until, fees=sum(e["fee"] for e in prefix),
                          sent=sum(e["amount"] for e in prefix if e["kind"]=="transfer" and e["actor"] in grants))
            spec = dict(chain=pin["chain"], root=pin["prefixes"][until-1],
                        tip=rows[until-1]["receipt"]["block_hash"],
                        task="reconcile visitor grants, transfers and all ledger fees through the pinned tip")
            a = digest("join-check-spec-1", spec)
            b = digest("join-check-result-1", [a,report])
            paid = result[end-1]["work"]
            require(paid["spec"]==a and paid["evidence"]==b and
                    paid["verdict"]==digest("join-review-1",[a,b,True]), "Job artifact")
            result[end-1]["artifact"] = report
    elif jobs:
        require(job["status"] == "settled" and len(trials) == 9 and
                [x["height"] for x in result if x["kind"] == "job_settle"] == [9], "payout")
        require(rows[8]["accounts"]["alice"][0] - rows[7]["accounts"]["alice"][0]
                == job["amount"] - rows[8]["fees"], "worker")
    return dict(events=result, probes=trials, fees=sum(r["fees"] for r in rows),
                ledger=port.digest(rows), balances=rows[-1]["accounts"],
                limits=data["genesis"].get("native_compute"), job=job if jobs else None)


def decode(text):
    # The transport wraps canonical raw blocks as strings. Decode each block below.
    require(len(text) <= 20*1024*1024, "transport budget")
    bundle = json.loads(text)
    parts = bundle["parts"]
    data = loads(parts["profile"])
    for key in ("checkpoints", "seals", "receipts"):
        if key in parts:
            data[key] = [loads(s) for s in parts[key]]
    answer = check(data, bundle["pin"])
    require(port.digest(answer) == bundle["pin"]["expected"], "native replay mismatch")
    return canonical(answer).decode()
