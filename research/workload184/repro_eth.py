"""Independent read-only W1 receipt reader for the private loopback pair.

Use --capture to save public data. --offline checks the saved readback and
account proofs without RPC. An offline transcript cannot independently establish
beacon consensus or authenticate the producer's observation times.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from eth_utils import keccak, to_checksum_address

if __package__:
    from . import equiv_proofs, equiv_storage, eth_gate, plan, repro
else:
    import equiv_proofs, equiv_storage, eth_gate, plan, repro

require = repro.require
number = equiv_proofs.number


def as_hex(data):
    return "0x" + data.hex()


def calldata(signature, arguments=b""):
    return as_hex(keccak(text=signature)[:4] + arguments)


def uint(value):
    return value.to_bytes(32, "big")


def job_ref(row):
    return sha256(row["id"].encode("ascii")).digest()


def pin(row, key):
    return bytes.fromhex(row[key].replace(":", ""))


def calls(row, address):
    """Derive expected static ABI bytes from the workload, without the sender's encoder."""
    if row["kind"] not in {"paid", "refund"}:
        yield row["actor"], address[row["to"]], row["amount"], "0x", None
        return
    list(repro.actions(row))  # independently reconstruct the accepted delivery pins
    ref = job_ref(row)
    spec, amount = pin(row, "spec"), row["amount"]
    escrow = address["escrow"]
    yield "sponsor", escrow, amount, calldata("fund(bytes32,uint64,bytes32[3])", ref+uint(10000)+spec), None
    if row["kind"] == "refund":
        yield "worker", escrow, 0, calldata("cancel(bytes32)", ref), "sponsor"
        return
    work = ref + spec + pin(row, "evidence")
    accepted = work + pin(row, "verdict")
    yield "worker", escrow, 0, calldata("submit(bytes32,bytes32[3],bytes32[3])", work), None
    for actor, action in (("reviewer", "approve"), ("sponsor", "accept")):
        signature = action + "(bytes32,bytes32[3],bytes32[3],bytes32[3])"
        yield actor, escrow, 0, calldata(signature, accepted), None
    yield "worker", escrow, 0, calldata("settle(bytes32)", ref), "worker"


class Reader:
    def __init__(self, archive=None):
        self.results = {} if archive is None else archive
        self.offline = archive is not None

    def get(self, method, *args):
        key = json.dumps([method, *args], separators=(",", ":"))
        if not self.offline and key not in self.results:
            self.results[key] = eth_gate.cl(*args) if method == "beacon" else eth_gate.el(method, *args)
        return self.results[key]

    def block(self, height):
        block = self.get("eth_getBlockByNumber", hex(height), False)
        require(block and number(block["number"]) == height, "missing canonical EL block")
        return block

    def checkpoint(self, cp):
        root = cp["root"]
        require(re.fullmatch(r"0x[0-9a-f]{64}", root) and int(root, 16) and cp["epoch"] > 0,
                "invalid checkpoint")
        block = self.get("beacon", "v2/beacon/blocks/" + root)
        require(block["finalized"] is True and block["execution_optimistic"] is False
                and block["version"].lower() == "fulu", "unsafe beacon checkpoint")
        message = block["data"]["message"]
        payload = message["body"]["execution_payload"]
        height = cp["height"]
        header = self.block(height)
        require(0 < int(message["slot"]) == cp["slot"] <= 32*cp["epoch"]
                and 0 < int(payload["block_number"]) == height <= self.final
                and header["hash"] == cp["execution_hash"] == payload["block_hash"]
                and header["stateRoot"] == cp["state_root"] == payload["state_root"]
                and header["receiptsRoot"] == cp["receipts_root"] == payload["receipts_root"],
                "checkpoint and EL commitments disagree")

    def check_proof(self, proof, height, roster):
        block = self.block(height)
        require(proof["height"] == height and proof["state_root"] == block["stateRoot"], "proof anchor")
        balances = equiv_proofs.verify(proof, expected_hash=block["hash"])
        require(list(balances) == list(roster), "wrong account proof roster")
        return balances

    def check_tx(self, txid, height, src, dest, value, encoded):
        require(re.fullmatch(r"0x[0-9a-f]{64}", txid) and txid not in self.seen,
                "duplicate or invalid transaction")
        self.seen.add(txid)
        block = self.block(height)
        tx = self.get("eth_getTransactionByHash", txid)
        receipt = self.get("eth_getTransactionReceipt", txid)
        index = number(receipt["transactionIndex"])
        require(number(tx["chainId"]) == 184184 and number(receipt["status"]) == 1
                and number(tx["blockNumber"]) == number(receipt["blockNumber"]) == height
                and number(tx["transactionIndex"]) == index
                and block["transactions"][index] == tx["hash"] == receipt["transactionHash"] == txid
                and block["hash"] == tx["blockHash"] == receipt["blockHash"], "noncanonical transaction")
        receiver = None if tx["to"] is None else to_checksum_address(tx["to"])
        require(to_checksum_address(tx["from"]) == src and receiver == dest
                and number(tx["value"]) == value and tx["input"] == encoded,
                "wrong sender, destination, amount or call")
        cost = number(receipt["gasUsed"]) * number(receipt["effectiveGasPrice"])
        return index, cost, number(receipt["gasUsed"])

    def check_run(self, run, accounts, proofs, storage):
        contract, opening, seed = run["contract"], run["opening"], run["seed"]
        address = dict(zip(plan.ROLES, accounts, strict=True), escrow=contract)
        require(len(set(address.values())) == 9 and 0 < opening < self.final, "roster or opening")
        creation = json.loads(Path(__file__).with_name("equiv_artifact.json").read_text())["creation"]
        args = "".join(addr[2:].lower().zfill(64) for addr in accounts[:4])
        deploy = run["deployment"]
        _, deployment_cost, used = self.check_tx(deploy, opening, accounts[0], None, 0, creation + args)
        require(used == run["deployment_gas"] and to_checksum_address(
                self.get("eth_getTransactionReceipt", deploy)["contractAddress"]) == contract,
                "wrong deployment")
        jobs = []
        balances = self.check_proof(proofs[str(opening)], opening, address.values())
        require(balances[contract] == 0, "nonempty opening escrow")
        rows, by_height, groups = run["rows"], defaultdict(list), defaultdict(list)
        for row, expected in zip(rows, plan.schedule(seed), strict=True):
            require(all(row[k] == v and type(row[k]) is type(v) for k, v in expected.items()), "schedule mismatch")
            due, sent, final = (row[k] for k in ("due_ns", "sent_ns", "final_ns"))
            require(all(type(x) is int for x in (due, sent, final)) and 0 <= due <= sent < final,
                    "inconsistent timestamps")
            self.checkpoint(row["checkpoint"])
            previous, gas, fee = (opening, -1), 0, 0
            for height, txid, call in zip(row["heights"], row["txs"], calls(row, address), strict=True):
                require(type(height) is int and opening < height <= row["checkpoint"]["height"],
                        "transaction outside finalized range")
                role, dest, value, encoded, payee = call
                src = address[role]
                index, cost, used = self.check_tx(txid, height, src, dest, value, encoded)
                fee += cost
                gas += used
                require(previous < (height, index), "bad transaction order")
                previous = height, index
                by_height[height].append((index, txid, src, dest, value, cost, payee, row["amount"]))
            require(gas == row["gas"] and fee == row["fee_wei"], "gas or fee mismatch")
            if row["kind"] in ("paid", "refund"):
                jobs.append(row)
                key = str(row["heights"][-1])
                equiv_storage.verify_jobs(proofs[key], storage[key], contract, jobs)
            groups[row["kind"]].append(row)
        fees = 0
        for height, records in sorted(by_height.items()):
            require([r[1] for r in sorted(records)] == self.block(height)["transactions"],
                    "unexpected transaction in workload block")
            for _, _, src, dest, value, cost, payee, amount in sorted(records):
                fees += cost
                balances[src] -= cost + value
                balances[dest] += value
                if payee:
                    balances[contract] -= amount
                    balances[address[payee]] += amount
            require(balances == self.check_proof(proofs[str(height)], height, address.values()),
                    "incorrect balance or escrow delta")
        require(balances[contract] == 0, "open escrow")
        last_due = max(row["due_ns"] for row in rows)
        return {"seed": seed, "verified_blocks_including_opening": len(by_height)+1,
                "heights": [opening, *sorted(by_height)], "transactions": sum(map(len, by_height.values())),
                "fee_wei": fees, "deployment_fee_wei": deployment_cost, "escrow": balances[contract],
                "balances": {role: balances[a] for role, a in address.items()},
                "latency": {k: repro.stats(v, last_due) for k, v in sorted(groups.items())}}

    def verify(self, root):
        raw_doc = (root/"eth.json").read_bytes()
        raw_proofs = (root/"proofs.json").read_bytes()
        raw_storage = (root/"storage.json").read_bytes()
        doc, proofs, storage = [json.loads(data, object_pairs_hook=repro.unique)
                                for data in (raw_doc, raw_proofs, raw_storage)]
        require(number(self.get("eth_chainId")) == 184184 and number(self.get("net_peerCount")) == 0,
                "expected isolated TEST only")
        self.final = number(self.get("eth_getBlockByNumber", "finalized", False)["number"])
        start, end = doc["gate"]["checkpoint"], doc["terminal"]
        for cp in (start, end):
            self.checkpoint(cp)
        require(0 < start["height"] < end["height"] <= self.final, "invalid checkpoint interval")
        previous = self.block(start["height"])
        for h in range(start["height"] + 1, end["height"] + 1):
            block = self.block(h)
            require(previous["hash"] == block["parentHash"], "checkpoint interval gap")
            previous = block
        self.seen = set()
        runs = [self.check_run(run, doc["addresses"], proofs, storage) for run in doc["runs"]]
        require({str(row["heights"][-1]) for run in doc["runs"] for row in run["rows"]
                 if row["kind"] in ("paid", "refund")} == set(storage), "storage coverage differs")
        require(tuple(r["seed"] for r in runs) == plan.SEEDS, "incomplete or reordered campaign")
        require(all(start["height"] < h <= end["height"] for r in runs for h in r["heights"]),
                "work outside anchored interval")
        require({str(h) for r in runs for h in r["heights"]} == set(proofs), "proof coverage differs")
        return {"runs": runs, "sha256": {"eth.json": sha256(raw_doc).hexdigest(),
                                          "storage.json": sha256(raw_storage).hexdigest(),
                                          "proofs.json": sha256(raw_proofs).hexdigest()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--capture", type=Path)
    mode.add_argument("--offline", type=Path)
    args = parser.parse_args()
    reader = Reader(json.loads(args.offline.read_bytes(), object_pairs_hook=repro.unique) if args.offline else None)
    result = reader.verify(args.root)
    if args.capture:
        with args.capture.open("x") as out:
            json.dump(reader.results, out, sort_keys=True, separators=(",", ":"))
            out.write("\n")
    print(json.dumps(result, sort_keys=True, indent=2))
