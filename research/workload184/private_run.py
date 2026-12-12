"""W1 on a private, pinned, finalized proof-of-stake stack. Never use an outside RPC."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import time

from web3 import Web3
from web3.exceptions import TransactionNotFound
from eth_gate import checkpoint, identity, Pending, require
import equiv
import equiv_proofs
from plan import SEEDS, NS, ROLES, schedule, deliver
from resources import Meter

def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, sort_keys=True, separators=(",", ":"))+"\n")
    temp.replace(path)


def local():
    return Web3(Web3.HTTPProvider("http://127.0.0.1:18545", request_kwargs={"timeout": 5}))


def prepare(directory):
    directory.mkdir(mode=0o700)
    accounts = [Web3().eth.account.create() for _ in ROLES]
    save(directory/"test-keys.json", [a.key.hex() for a in accounts])
    save(directory/"fund.json", {a.address.lower(): {"balance": str(10**21)} for a in accounts})


def wait_safe(timeout=260):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            return checkpoint()
        except Pending:
            time.sleep(.25)
    raise TimeoutError("EL/CL not aligned")


def submitter(w3, keys):
    pending = {}
    def send(i, value, fn=None, dest=None):
        account = keys[i]
        number = pending.get(i)
        if number is None:
            number = w3.eth.get_transaction_count(account.address, "pending")
        tx = dict(chainId=184184, nonce=number, value=value, maxFeePerGas=3*10**9,
                  maxPriorityFeePerGas=10**9, gas=21000 if fn is None else (1600000 if dest=="deploy" else 350000))
        if fn is None:
            tx["to"] = dest
        else:
            tx = fn.build_transaction(tx)
        signed = account.sign_transaction(tx)
        txid = w3.eth.send_raw_transaction(signed.raw_transaction)
        require(txid == signed.hash, "submission mismatch")
        pending[i] = number + 1
        return w3.to_hex(txid)
    return send


def args_for(row):
    return (row["id"], row["amount"], row["spec"], row["evidence"], row["verdict"], row["kind"]=="refund")


def success(w3, txid):
    rec = w3.eth.wait_for_transaction_receipt(txid, timeout=30, poll_latency=.1)
    require(rec.status == 1, "reverted transaction: "+txid)
    return rec


def audit(run, addrs, zero, proofs, storage_proofs):
    """Second client. Credit a row only after canonical receipt and independent balance proof."""
    w = local()
    c = equiv.contract(w, run["contract"])
    roster = addrs+[c.address]
    opening = run["opening"]
    before = equiv_proofs.verify(proofs[str(opening)], w.eth.get_block(opening).hash)
    expected = before.copy()
    pending = list(run["rows"])
    original = pending.copy()
    jobs, outcomes = [], []
    limit = time.monotonic()+350
    last = 0
    while pending:
        if time.monotonic() >= limit:
            raise TimeoutError("unfinalized cohort")
        cp = wait_safe()
        if cp["height"] <= last:
            time.sleep(.4)
            continue
        last = cp["height"]
        while pending and max(pending[0]["heights"]) <= last:
            height = pending[0]["heights"][-1]
            group = []
            while pending and pending[0]["heights"][-1] == height:
                group.append(pending.pop(0))
            proof = equiv_proofs.capture(w, roster, height)
            proofs[str(height)] = proof
            balances = equiv_proofs.verify(proof, w.eth.get_block(height).hash)
            for row in group:
                recs = [success(w, tx) for tx in row["txs"]]
                require([r.blockNumber for r in recs] == row["heights"], "receipt reorg")
                for r in recs:
                    if str(r.blockNumber) not in proofs:
                        proofs[str(r.blockNumber)] = equiv_proofs.capture(w, roster, r.blockNumber)
                    require(w.eth.get_block(r.blockNumber).hash == r.blockHash, "noncanonical")
                    expected[r["from"]] -= r.gasUsed*r.effectiveGasPrice
                row["gas"] = sum(r.gasUsed for r in recs)
                row["fee_wei"] = sum(r.gasUsed*r.effectiveGasPrice for r in recs)
                if row["kind"] in ("paid", "refund"):
                    from equiv_storage import capture_jobs, verify_jobs
                    outcome = equiv.readback(w, c, addrs, *args_for(row), recs, height)
                    jobs.append(row)
                    storage_proofs[str(height)] = capture_jobs(w, proof, c.address, jobs)
                    verify_jobs(proof, storage_proofs[str(height)], c.address, jobs)
                    row["economic"] = outcome
                else:
                    tx = w.eth.get_transaction(row["txs"][0])
                    require(tx.to == addrs[ROLES.index(row["to"])] and tx["from"] == addrs[ROLES.index(row["actor"])]
                            and tx.value == row["amount"] and not tx.input and tx.blockHash == recs[0].blockHash,
                            "bad transfer")
                expected[addrs[ROLES.index(row["actor"])]] -= row["amount"]
                expected[addrs[ROLES.index(row["to"])]] += row["amount"]
            require(expected == balances, "unexpected balances or escrow")
            for row in group:
                row.update(checkpoint=cp, final_ns=time.monotonic_ns()-zero)
    require(len({tx for row in original for tx in row["txs"]}) == 41, "missing or duplicate action")
    end = original[-1]["heights"][-1]
    for row in jobs:
        recs = [success(w, tx) for tx in row["txs"]]
        outcomes.append(equiv.readback(w, c, addrs, *args_for(row), recs, end))
    run["jobs"] = equiv.verify_balances(w, c, addrs, opening, end, outcomes)
    print("verified", run["seed"], last, run["jobs"], flush=True)


def campaign(net, keys_path, out):
    w = local()
    gate = json.loads((net/"gate.json").read_text())
    require(identity(net) == gate["identity"] and wait_safe()["height"] >= gate["checkpoint"]["height"], "gate")
    keys = [w.eth.account.from_key(raw) for raw in json.loads(keys_path.read_text())]
    addrs = [key.address for key in keys]
    genesis_alloc = json.loads((net/"genesis.json").read_text())["alloc"]
    require(len(set(addrs))==8 and all(int(genesis_alloc[a.lower()[2:]]["balance"]) == 10**21 for a in addrs), "wrong fixture")
    send = submitter(w, keys)
    runs, proofs, storage_proofs = [], {}, {}
    report = dict(addresses=addrs, gate=gate, runs=runs)
    out.mkdir(mode=0o700)
    meter = Meter(net, json.loads((net/"pids.json").read_text()).values())
    meter.start()
    futures = []
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for seed in SEEDS:
                deploy = success(w, send(0, 0, equiv.deployment(w, addrs), "deploy"))
                c = equiv.contract(w, deploy.contractAddress)
                opening = deploy.blockNumber
                proofs[str(opening)] = equiv_proofs.capture(w, addrs+[c.address], opening)
                rows = schedule(seed)
                run = dict(seed=seed, opening=opening, contract=c.address, rows=rows,
                           deployment=w.to_hex(deploy.transactionHash), deployment_gas=deploy.gasUsed)
                runs.append(run)
                print("ready", seed, opening, flush=True)
                zero = time.monotonic_ns()
                for row in rows:
                    delay = zero + row["due_ns"] - time.monotonic_ns()
                    if delay > 0:
                        time.sleep(delay/NS)
                    row.update(sent_ns=time.monotonic_ns()-zero, txs=[], heights=[], offchain_ns=0)
                    if row["kind"] in ("paid", "refund"):
                        for role, action, fn, value in equiv.steps(c, *args_for(row)):
                            txid = send(role, value, fn)
                            row["txs"].append(txid)
                            rec = success(w, txid)
                            row["heights"].append(rec.blockNumber)
                            if action == "job_commission" and row["kind"] == "paid":
                                row["offchain_ns"] = deliver(row)
                        row["included_ns"] = time.monotonic_ns()-zero
                    else:
                        row["txs"].append(send(ROLES.index(row["actor"]), row["amount"],
                                               dest=addrs[ROLES.index(row["to"])]))
                    save(out/("offers-"+seed+".json"), run)
                for row in rows:
                    if not row["heights"]:
                        row["heights"] = [success(w, row["txs"][0]).blockNumber]
                print("sent", seed, rows[-1]["heights"][-1], flush=True)
                futures.append(pool.submit(audit, run, addrs, zero, proofs, storage_proofs))
                for f in futures:
                    if f.done():
                        f.result()
            for f in futures:
                f.result()
        report["terminal"] = wait_safe()
    finally:
        report["resources"] = meter.end()
        save(out/"eth.json", report)
        save(out/"proofs.json", proofs)
        save(out/"storage.json", storage_proofs)


if __name__ == "__main__":
    os.umask(0o077)
    os.environ["NO_PROXY"] = "127.0.0.1,localhost"
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path, help="fresh key directory, or existing private network")
    p.add_argument("--keys", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.keys is None and a.out is None:
        prepare(a.directory)
    elif a.keys and a.out:
        campaign(a.directory, a.keys, a.out)
    else:
        p.error("specify both --keys and --out")
