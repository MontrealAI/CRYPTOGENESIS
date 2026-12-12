"""Independent accounting for the 13-stage default TEST journey, using only public seals.

Use an external --pin. Reconstruct every certified head in order without the
workbench, its summaries, any private directory or access to the original client.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic_ns, process_time_ns

from cryptogenesis import codec, wallet
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.validation_transcendence import require
from sovereign_compute import native


# (intent, native action, signer, fee, debit source, credit destination, amount)
# The escrow and contract are internal accounts in this independent journal.
JOURNEY = (
    ("pay", "transfer", "sponsor", 2, "sponsor", "recipient", 17),
    ("fund", "job_commission", "sponsor", 3, "sponsor", "escrow", 83),
    ("deliver", "job_submit", "agent", 3, None, None, 0),
    ("review", "job_review", "reviewer", 3, None, None, 0),
    ("accept", "job_accept", "sponsor", 3, None, None, 0),
    ("settle", "job_settle", "sponsor", 3, "escrow", "agent", 83),
    ("fund", "job_commission", "sponsor", 3, "sponsor", "escrow", 83),
    ("cancel", "job_cancel", "agent", 3, "escrow", "sponsor", 83),
    ("deploy", "deploy", "sponsor", 3, None, None, 0),
    ("grant", "grant", "sponsor", 3, None, None, 0),
    ("deposit", "agent_invoke", "agent", 103, "sponsor", "contract", 5),
    ("payout", "invoke", "sponsor", 103, "contract", "recipient", 5),
    ("revoke", "revoke", "sponsor", 3, None, None, 0),
)
PHASES = ("open", "submitted", "approved", "accepted", "settled", "open", "refunded")


def audit(public, pin):
    start, cpu = monotonic_ns(), process_time_ns()
    genesis = wallet.read_json(public / "genesis.json")
    require(genesis.get("native_compute", {}).get("profile") == native.PROFILE and
            "financial_authority" not in genesis and "native_asset" not in genesis, "expected valueless TEST")
    chain = StandardNativeLedger(genesis, StandardCrypto())
    checkpoint = chain.chain_id
    balances = dict(sponsor=10000, agent=10000, reviewer=10000, arbiter=10000,
                    recipient=10000, collector=0, escrow=0, contract=0)
    require(len(list(public.glob("stage-*.json"))) == len(JOURNEY), "expected 13 public stages")
    trace, seen = [], set()
    for i, (intent, action, payer, fee, debit, credit, amount) in enumerate(JOURNEY, 1):
        entry = wallet.read_json(public / f"stage-{i:04d}.json")
        item, seal = entry["intent"], entry["seal"]
        require(item["action"] == intent and item["request_id"] not in seen, "wrong or repeated stage")
        seen.add(item["request_id"])
        before = chain.tip
        chain = verify_certified(chain, seal)
        envelope, = seal["native_block"]["body"]["transactions"]
        txid = sha256(codec.canonical(envelope)).hexdigest()
        body = envelope["body"]
        payload = body["payload"]
        require(chain.height == i and body["actor"] == payer and payload["fee"] == fee,
                "mismatched payer, height or fee")
        if amount:
            balances[debit] -= amount
            balances[credit] += amount
        balances[payer] -= fee
        balances["collector"] += fee
        state = chain.state
        app = state["compute"]
        if i == 1:
            require(body["kind"] == action, "missing payment")
        else:
            receipt = app["receipts"][txid]
            require(body["kind"] == "compute" and payload["action"] == receipt["action"] == action and
                    receipt["fee"] == fee and receipt["status"] == "committed" and receipt["height"] == i,
                    "missing or unsuccessful Compute receipt")
        if 2 <= i <= 8:
            job = app["jobs"][payload["input"]["job"]]
            require(job["status"] == PHASES[i-2] and job["amount"] == 83 and
                    (job["sponsor"], job["worker"], job["reviewer"], job["arbiter"]) ==
                    ("sponsor", "agent", "reviewer", "arbiter"), "Job settlement path mismatch")
        if i >= 10:
            grant, = app["grants"].values()
            require(grant["agent"] == "agent" and grant["owner"] == "sponsor" and
                    grant["operation"] == 0 and grant["args"] == [0, 0, 0] and
                    grant["contract"] == 1 and grant["code"] == app["contracts"]["1"]["code"] and
                    grant["per_use"] == grant["limit"] == 5 and grant["remaining"] == (5 if i == 10 else 0)
                    and grant["revoked"] is (i == 13), "incorrect mandate or remaining budget")
        observed = {k: v["balance"] for k, v in state["accounts"].items()}
        observed["contract"] = sum(v["balance"] for v in app["contracts"].values())
        observed["escrow"] = sum(v["escrow"] for v in app["jobs"].values())
        require(observed == balances and sum(observed.values()) == 50000, "ownership drift at stage " + str(i))
        review = codec.digest("useful-test-review-v1", [before, item, body])
        checkpoint = codec.digest("useful-test-checkpoint-v1", [checkpoint, review, txid, chain.tip])
        trace.append(dict(height=i, action=action, txid=txid, payer=payer, fee=fee, balances=observed))
    require(checkpoint == pin, "external checkpoint differs")
    require(sorted(job["status"] for job in app["jobs"].values()) == ["refunded", "settled"],
            "outstanding obligations")
    return dict(scope="default offline TEST journey", live_credit=0, chain_id=chain.chain_id, height=chain.height,
                tip=chain.tip, state_root=chain.state_commitment(), pin=checkpoint, stages=trace,
                fees=balances["collector"], supply=sum(balances.values()), balances=balances,
                elapsed_ns=monotonic_ns()-start, cpu_ns=process_time_ns()-cpu)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path)
    parser.add_argument("--pin", required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.public, args.pin), sort_keys=True))
