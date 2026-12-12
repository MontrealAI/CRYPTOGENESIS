"""#184 ordinary Job adapter. Requires the separately verified private EL+CL gate.

This module never dispatches a transaction. Construction and readback use
the caller's private Web3 instance. Each readback is provisional until the
entire cohort and fee-adjusted role balances reconcile at the same anchor.
"""
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARTIFACT_SHA256 = "dde8bd2fea1e1110992814b771be073f4b8a8b4a349c5eea8b61f106e6c71098"
ROLES = ("sponsor", "worker", "reviewer", "arbiter")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def artifact():
    raw = (HERE / "equiv_artifact.json").read_bytes()
    require(sha(raw) == ARTIFACT_SHA256, "incorrect escrow artifact")
    build = json.loads(raw)
    require(sha((HERE / "Escrow184.sol").read_bytes()) == build["source"], "incorrect source")
    return build


def deployment(w3, addresses):
    require(w3.eth.chain_id == 184184, "private TEST only")
    build = artifact()
    factory = w3.eth.contract(abi=build["abi"], bytecode=build["creation"])
    return factory.constructor(*addresses[:4])


def contract(w3, address):
    require(w3.eth.chain_id == 184184, "private TEST only")
    return w3.eth.contract(abi=artifact()["abi"], address=address)


def words(pin):
    require(isinstance(pin, str) and re.fullmatch(r"[a-f0-9]{96}:[a-f0-9]{96}", pin), "dual pin")
    payload = bytes.fromhex(pin.replace(":", ""))
    return [payload[n:n+32] for n in (0, 32, 64)]


def job_id(job):
    require(isinstance(job, str) and job.isascii() and 1 <= len(job) <= 64, "job ID")
    return hashlib.sha256(job.encode("ascii")).digest()


def steps(c, job, amount, spec, evidence, verdict, refund, *, expires=10000):
    """Return ordered (signer index, native action, contract function, wei)."""
    require(type(refund) is bool and type(amount) is int and 0 < amount < 2**63, "terms")
    key, s, f = job_id(job), words(spec), c.functions
    fund = (0, "job_commission", f.fund(key, expires, s), amount)
    if refund:
        return [fund, (1, "job_cancel", f.cancel(key), 0)]
    e, v = words(evidence), words(verdict)
    return [fund, (1, "job_submit", f.submit(key, s, e), 0),
            (2, "job_review", f.approve(key, s, e, v), 0),
            (0, "job_accept", f.accept(key, s, e, v), 0),
            (1, "job_settle", f.settle(key), 0)]


def anchor(w3, height):
    require(w3.eth.chain_id == 184184, "private TEST only")
    require(type(height) is int and 0 < height <= w3.eth.get_block("finalized").number, "unfinalized")
    return w3.eth.get_block(height).hash.hex()


def readback(w3, c, addresses, job, amount, spec, evidence, verdict, refund, receipts,
             finalized_block, *, expires=10000):
    """Re-fetch canonical receipts, call data, signers, code and terminal state."""
    block_hash = anchor(w3, finalized_block)
    calls = steps(c, job, amount, spec, evidence, verdict, refund, expires=expires)
    require(len(receipts) == len(calls), "partial or repeated journey")
    require(sha(w3.eth.get_code(c.address, finalized_block)) == artifact()["runtime"], "wrong runtime")
    for i, role in enumerate(ROLES):
        getter = getattr(c.functions, role)
        require(getter().call(block_identifier=finalized_block) == addresses[i], "role mismatch")
    txs, fees, last = [], [0, 0, 0], (-1, -1)
    for receipt, (actor, action, fn, value) in zip(receipts, calls):
        txid = receipt["transactionHash"]
        r = w3.eth.get_transaction_receipt(txid)
        tx = w3.eth.get_transaction(txid)
        pos = (r.blockNumber, r.transactionIndex)
        require(last < pos and r.blockNumber <= finalized_block and r.status == 1, "order/finality/status")
        require(r.blockHash == w3.eth.get_block(r.blockNumber).hash == tx.blockHash
                and tx.transactionIndex == r.transactionIndex and r.transactionHash == tx.hash,
                "noncanonical job step")
        require(tx["from"] == addresses[actor] and tx.to == c.address and tx.value == value
                and w3.to_hex(tx.input) == fn._encode_transaction_data(), "actor, destination, value or input")
        cost = int(r.gasUsed) * int(r.effectiveGasPrice)
        fees[actor] += cost
        txs.append({"action": action, "hash": w3.to_hex(tx.hash), "block": r.blockNumber,
                    "index": r.transactionIndex, "gas": r.gasUsed, "wei_fee": cost})
        last = pos
    state = c.functions.read(job_id(job)).call(block_identifier=finalized_block)
    zero = [bytes(32)] * 3
    require(list(state[:4]) == [amount, 0, expires, 6 if refund else 5]
            and list(state[4]) == words(spec) and list(state[5]) == (zero if refund else words(evidence))
            and list(state[6]) == (zero if refund else words(verdict)), "unreconciled Job")
    require(anchor(w3, finalized_block) == block_hash, "anchor changed")
    return {"job": job, "amount": amount, "status": "refunded" if refund else "settled",
            "transactions": txs, "fees_wei": fees, "at": finalized_block, "block_hash": block_hash}


def verify_balances(w3, c, addresses, opening_block, finalized_block, outcomes):
    """Only for an isolated cohort. Opening state includes deployment and no Jobs."""
    block_hash = anchor(w3, finalized_block)
    require(0 < opening_block < finalized_block and outcomes, "empty cohort")
    require(sha(w3.eth.get_code(c.address, opening_block)) == artifact()["runtime"], "opening runtime")
    seen, txs, fees, paid = set(), set(), [0, 0, 0], 0
    for row in outcomes:
        require(row["at"] == finalized_block and row["block_hash"] == block_hash, "anchor mismatch")
        require(row["job"] not in seen and row["status"] in ("settled", "refunded"), "duplicate or open Job")
        seen.add(row["job"])
        for tx in row["transactions"]:
            require(tx["hash"] not in txs and opening_block < tx["block"] <= finalized_block, "duplicate or stale receipt")
            txs.add(tx["hash"])
        fees = [x + y for x, y in zip(fees, row["fees_wei"], strict=True)]
        if row["status"] == "settled":
            paid += row["amount"]
    delta = []
    for account in [*addresses[:3], c.address]:
        before = w3.eth.get_balance(account, opening_block)
        after = w3.eth.get_balance(account, finalized_block)
        require(account != c.address or before == after == 0, "unreleased escrow")
        delta.append(after - before)
    require(delta == [-paid-fees[0], paid-fees[1], -fees[2], 0], "fee-adjusted balance mismatch")
    require(anchor(w3, finalized_block) == block_hash, "anchor changed")
    return {"paid_wei": paid, "fees_wei": fees, "balance_deltas_wei": delta, "transactions": len(txs),
            "completed": sum(row["status"] == "settled" for row in outcomes),
            "refunded": sum(row["status"] == "refunded" for row in outcomes)}
