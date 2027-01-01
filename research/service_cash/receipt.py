"""Recover one exact fixed-price TEST Job from retained public seals. Never signs or submits."""
from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from cryptogenesis import codec, contribution_pool, frontier_institution, wallet
from cryptogenesis.research_storage import read_bounded
from qualification.native_history import NativeHistory, seal_reader
from qualification.tokenogenesis.native_demo import KeylessCrypto
from sovereign_compute import job_workspace, native, native_jobs, native_sdk, omega_capital, ordinary_job_archive


def read_checkpoint(raw, expected):
    if sha256(raw).hexdigest() != expected:
        raise ValueError("checkpoint differs from the independently retained digest")
    pin = codec.loads(raw)
    if "block_id" in pin:
        # ALPHA's state_head schema. Only the archived spelling differs.
        if set(pin) != {"chain_id", "height", "block_id", "state_root"}:
            raise ValueError("ambiguous native checkpoint")
        pin["tip"] = pin.pop("block_id")
    return pin


def inspect_job(chain, pin, identity, sponsor, spec):
    """The caller supplies a verified ledger and a separately trusted checkpoint."""
    if (chain.chain_id, chain.height, chain.tip, chain.state_commitment()) != (
            pin["chain_id"], pin["height"], pin["tip"], pin["state_root"]):
        raise ValueError("chain, height, block or state differs from the retained checkpoint")
    genesis = chain.genesis
    if (genesis.get("native_asset", {}).get("symbol") != "TEST" or "financial_authority" in genesis
            or (frontier_institution.FIELD in genesis and frontier_institution.is_job(identity))
            or (contribution_pool.FIELD in genesis and sponsor == genesis[contribution_pool.FIELD]["account"])):
        raise ValueError("requires a nonfinancial TEST Job without institutional routing")
    root = pin["state_root"]
    proof = job_workspace.proof(chain, sponsor, identity, root)
    job = native_sdk.verify_record_proof(proof["proof"], root, "jobs", identity)
    if job["sponsor"] != sponsor or job["spec"] != spec:
        raise ValueError("different sponsor or work specification")
    if "meter" in job or "milestone" in job:
        raise ValueError("choose a standalone fixed-price Job")
    state = chain.state
    capital = {}
    if "capital" in job:
        omega_capital.validate_job(identity, job, state["accounts"])
        source = job["capital"]["purchase"]
        basis = omega_capital.inspect(chain, source)
        if basis["job"] != identity or basis["basis"] != job["capital"]:
            raise ValueError("different source of reinvestment")
        costs = basis["basis"]
        capital = {"purchase": source, "buyer": costs["buyer"], "sale_atoms": basis["gross_units"],
                   "reinvested_atoms": basis["successor_units"], "unallocated_atoms": basis["unallocated_units"],
                   "seller_fee_atoms": str(costs["sale_fee_units"] + costs["reinvestment_fee_units"]
                                           + sum(costs["fees"].values())),
                   "other_expenses_atoms": str(costs["expenses_units"]),
                   "buyer_refund_atoms": str(costs["refund_units"]),
                   "refund_reserve_atoms": str(costs["refund_reserve_units"])}
    jobs = ordinary_job_archive.records(state["compute"])
    actions = []
    for role in job_workspace.ROLES:
        account = job[role]
        for action in job_workspace.available(jobs, identity, account, chain.height + 1):
            # Job phase eligibility is not a payment authorization. The signer
            # pays the native fee before receiving any settlement or refund.
            fee = native.required_fee(chain.compute_config(), {"action": "job_" + action, "input": {}})
            short = max(0, fee - state["accounts"][account]["balance"])
            actions.append({"role": role, "action": action, "fee_atoms": str(fee),
                            "minimum_self_funding_gap_atoms": str(short)})
    paid = native_jobs.payable(job) if job["status"] == "settled" else 0
    refunded = job["amount"] if job["status"] == "refunded" else 0
    if paid + refunded + job["escrow"] != job["amount"]:
        raise ValueError("Job money does not reconcile")
    return {"schema": "sovereign.test-job-readback.v1", "chain_id": chain.chain_id,
            "height": chain.height, "tip": chain.tip, "state_root": root,
            "job": identity, "sponsor": sponsor, "spec": spec, "status": job["status"],
            "evidence": job["evidence"], "verdict": job["verdict"], "challenge": job["challenge"],
            "worker": job["worker"], "paid_atoms": str(paid), "refunded_atoms": str(refunded),
            "escrow_atoms": str(job["escrow"]), "expires": job["expires"],
            **capital, "phase_options_at_next_height": actions, "authority": "NONE", "retry": False}


def recover(archive, checkpoint, expected, identity, sponsor, spec):
    pin = read_checkpoint(read_bounded(checkpoint, codec.MAX_BYTES), expected)
    genesis = wallet.read_json(archive / "genesis.json")
    with closing(NativeHistory(genesis, pin["chain_id"], seal_reader(archive / "seals"),
                               backend=KeylessCrypto(), retain_blocks=False)) as history:
        chain, _ = history.advance(pin["height"], pin["tip"])
        return inspect_job(chain, pin, identity, sponsor, spec)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--job", required=True)
    parser.add_argument("--sponsor", required=True)
    parser.add_argument("--spec", required=True)
    args = parser.parse_args()
    try:
        result = recover(args.archive, args.checkpoint, args.expected_sha256, args.job, args.sponsor, args.spec)
    except (KeyError, OSError, TypeError, ValueError, AttributeError, OverflowError):
        parser.exit(2, "UNVERIFIED / NON VÉRIFIÉ — Do not retry. Ne renvoyez rien.\n")
    print(codec.canonical(result).decode())
