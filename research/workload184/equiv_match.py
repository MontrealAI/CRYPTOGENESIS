"""Pair fully replayed W1 native and private-L1 outcomes. Never contacts an RPC."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from eth_utils import to_checksum_address

if __package__:
    from . import eth_chain, equiv_proofs, plan, repro, repro_eth
else:
    import eth_chain, equiv_proofs, plan, repro, repro_eth


def parse(data):
    return json.loads(data, object_pairs_hook=repro.unique)


def digest(data):
    return sha256(data).hexdigest()


def read_pinned(path, expected):
    data = path.read_bytes()
    repro.require(digest(data) == expected, "file changed since readback")
    return parse(data)


def expected(seed):
    rows = plan.schedule(seed)
    delta = dict.fromkeys(plan.ROLES, 0)
    actions = Counter()
    for row in rows:
        delta[row["actor"]] -= row["amount"]
        delta[row["to"]] += row["amount"]
        if row["kind"] == "paid":
            plan.deliver(row)
        actions.update(actor for actor, _, _ in plan.native_actions(row))
    return delta, actions, Counter(row["kind"] for row in rows)


def fees(reader, eth_run, accounts):
    role_of = dict(zip(accounts, plan.ROLES, strict=True))
    by_role, actions = Counter(), Counter()
    for row in eth_run["rows"]:
        for txid in row["txs"]:
            tx = reader.get("eth_getTransactionByHash", txid)
            receipt = reader.get("eth_getTransactionReceipt", txid)
            role = role_of[to_checksum_address(tx["from"])]
            actions[role] += 1
            by_role[role] += int(receipt["gasUsed"], 16) * int(receipt["effectiveGasPrice"], 16)
    return by_role, actions


def paired(seed, eth, opening, paid_fees, calls, native):
    delta, actions, counts = expected(seed)
    repro.require(native["seed"] == seed == eth["seed"], "different inputs")
    repro.require(eth["escrow"] == native["escrow"] == 0, "open obligation")
    repro.require(eth["transactions"] == native["height"] == actions.total() and calls == actions,
                  "action or actor mismatch")
    repro.require(native["balances"]["collector"] - 100000 == actions.total() * 2
                  and paid_fees.total() == eth["fee_wei"], "unreconciled charges")
    for report in (native, eth):
        repro.require({k: v["n"] for k, v in report["latency"].items()} == dict(counts),
                      "outcome counts differ")
    for role in plan.ROLES:
        n = native["balances"][role] - 100000 + 2*actions[role]
        e = eth["balances"][role] - opening[role] + paid_fees[role]
        repro.require(n == e == delta[role], "principal mismatch for " + role)
    schedule = json.dumps(plan.schedule(seed), sort_keys=True, separators=(",", ":")).encode("ascii")
    return {"seed": seed, "schedule_sha256": digest(schedule), "principal_deltas": delta,
            "actions_per_system": actions.total(), "payments": sum(counts[k] for k in ("local", "hot", "burst")),
            "warmup": counts["warmup"], "completed_jobs": counts["paid"], "refunded": counts["refund"],
            "native_fees_TEST": actions.total()*2, "l1_fees_wei": paid_fees.total(), "escrow": 0}


def match(eth_dir, transcript, native_dirs):
    raw = transcript.read_bytes()
    reader = repro_eth.Reader(parse(raw))
    checked = reader.verify(eth_dir)
    doc = read_pinned(eth_dir / "eth.json", checked["sha256"]["eth.json"])
    proofs = read_pinned(eth_dir / "proofs.json", checked["sha256"]["proofs.json"])
    execution = eth_chain.verify(doc, reader.results)
    eth_by_seed = {}
    for eth, run in zip(checked["runs"], doc["runs"], strict=True):
        accounts = doc["addresses"]
        opening = equiv_proofs.verify(proofs[str(run["opening"])], reader.block(run["opening"])["hash"])
        opening = {role: opening[a] for role, a in zip(plan.ROLES, accounts, strict=True)}
        eth_by_seed[eth["seed"]] = (eth, opening, *fees(reader, run, accounts))

    pairs, seen, wheels = [], set(), {}
    for directory in native_dirs:
        native = repro.verify(directory)
        receipt = read_pinned(directory / "receipt.json", native["sha256"]["receipt.json"])
        seed, arm, wheel = native["seed"], receipt["arm"], receipt["wheel"]
        repro.require(arm in ("baseline", "candidate") and wheels.setdefault(arm, wheel) == wheel,
                      "mixed or unknown build arm")
        repro.require((seed, arm) not in seen, "duplicate seed for arm")
        seen.add((seed, arm))
        row = paired(seed, *eth_by_seed[seed], native)
        row.update(arm=arm, native_sha256=native["sha256"])
        pairs.append(row)
    missing = {arm: [seed for seed in plan.SEEDS if (seed, arm) not in seen]
               for arm in ("baseline", "candidate")}
    return {"scope": "Matched principal and obligations only. No timing, security or performance verdict.",
            "eth_sha256": checked["sha256"], "transcript_sha256": digest(raw),
            "execution": execution, "reported_wheels": wheels, "unpaired_by_arm": missing, "pairs": pairs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("eth_dir", type=Path)
    parser.add_argument("transcript", type=Path)
    parser.add_argument("native_dirs", nargs="+", type=Path)
    a = parser.parse_args()
    print(json.dumps(match(a.eth_dir, a.transcript, a.native_dirs), sort_keys=True, indent=2))
