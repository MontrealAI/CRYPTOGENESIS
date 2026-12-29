"""Offline TEST review of earned R6 payments and cash needed before a new order."""
from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import codec, wallet
from qualification.native_history import NativeHistory, seal_reader
from qualification.tokenogenesis import evolution_native as native
from qualification.tokenogenesis.service_round import audit, lots

PAYER, REVIEW = native.PAYER, native.REVIEWER
WORKERS = tuple(row[2] for row in lots())


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def funding(accounts, prices, *, value, reserved, owners, zones):
    """Budget only. A covered budget grants neither an order nor authority."""
    require(set(prices) == set(owners) == set(zones) == set(WORKERS), "expected four service providers")
    require(set(reserved) <= set(accounts) and {PAYER, REVIEW, *WORKERS} <= set(accounts), "cash accounts")
    require(all(type(x) is int and x >= 0 for x in
                (value, *accounts.values(), *prices.values(), *reserved.values())), "integer TEST only")
    require(all(prices.values()), "no unfunded labor")
    require(all(type(item) is str and item.strip() for item in (*owners.values(), *zones.values())),
            "unknown provider control")
    cost = sum(prices.values())
    # Two sponsor actions, one review and two worker actions per job.
    fee = native.FEE
    need = {PAYER: cost + 8 * fee, REVIEW: 4 * fee, **{actor: 2 * fee for actor in WORKERS}}
    gaps = {actor: amount + reserved.get(actor, 0) - accounts[actor] for actor, amount in need.items()
            if accounts[actor] < amount + reserved.get(actor, 0)}
    reasons = []
    if not value:
        reasons.append("no demand")
    if len(set(owners.values())) != 4 or len(set(zones.values())) != 4:
        reasons.append("shared control or zone")
    if value <= sum(need.values()):
        reasons.append("no positive joint cash margin")
    if gaps:
        reasons.append("insufficient free balance")
    return dict(decision="HOLD" if reasons else "COVERED_ONLY", reasons=reasons,
                deficits=gaps, required=need, gross=cost, fees=20 * fee, total=sum(need.values()),
                authority="NONE", committed=0)


def review(root, pin):
    require(pin["height"] == 37 and pin["escrow"] == 0, "expected the R6 stress rehearsal")
    with TemporaryDirectory() as tmp:
        result = native.verify(root, pin, Path(tmp)/"verified", stress=True)
    require(result["verified"] and result["keyless"] and result["terminal"] == pin, "keyless receipt")
    # Recover the pre-service balances directly from the certified prefix.
    # Intermediate tips are provisional until the pinned terminal replay agrees.
    genesis = wallet.read_json(root/"genesis.json")
    with closing(NativeHistory(genesis, pin["chain_id"], seal_reader(root/"seals"),
                               backend=native.KeylessCrypto())) as history:
        for height in (4, 17):
            seal = history.read_seal(height)
            state, _ = history.advance(height, native.ledger.block_id(seal["native_block"]["body"]))
            if height == 4:
                anchor = native.checkpoint(state)
        start = native.checkpoint(state)
        end, blocks = history.advance(37, pin["tip"])
        require(native.checkpoint(end) == pin and start["escrow"] == 0, "wrong interval")
        audit(root, anchor, end.state["compute"]["jobs"])
        expected = {}
        prices = {}
        for _, name, worker, amount in lots():
            prices[worker] = amount
            expected[name] = [("job_commission", PAYER), ("job_submit", worker), ("job_review", REVIEW),
                              ("job_accept", PAYER), ("job_settle", worker)]
        fees, paid = Counter(), Counter()
        for block in blocks[17:]:
            packet, = block["body"]["transactions"]
            tx = packet["body"]
            data = tx["payload"]
            action, actor, name = data["action"], tx["actor"], data["input"]["job"]
            require(tx["kind"] == "compute" and "fee_sponsor" not in data and data["fee"] == native.FEE
                    and expected.get(name) and expected[name].pop(0) == (action, actor), "different service")
            fees[actor] += data["fee"]
            if action == "job_settle":
                paid[actor] += end.state["compute"]["jobs"][name]["amount"]
    require(paid == prices and not any(expected.values()), "unsettled or repeated service")
    balances = Counter(start["balances"])
    balances.subtract(fees)
    balances[native.COLLECTOR] += fees.total()
    balances[PAYER] -= paid.total()
    balances.update(paid)
    require(dict(balances) == pin["balances"] and balances.total() == native.SUPPLY, "unreconciled accounts")
    # Illustrative one-to-one nominal sensitivity, not an exchange rate or an observed bid.
    labels = {k: str(i) for i, k in enumerate(WORKERS)}
    def decision(cash, offers, value):
        return funding(cash, offers, value=value, reserved={}, owners=labels, zones=labels)
    return dict(source=result["source"], certified_tip=pin["tip"], supply=balances.total(),
                earned=prices, fees=dict(fees), gross=paid.total(), worker_net=paid.total()-sum(fees[w] for w in WORKERS),
                observations=dict(before=decision(start["balances"], prices, 369),
                                  repeat=decision(balances, prices, 369),
                                  drought=decision(balances, prices, 0),
                                  premium_quote=decision(start["balances"], dict(zip(WORKERS, (88,91,86,82))), 369)),
                live=False, authority="NONE")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("pin", type=Path)
    parser.add_argument("sha256")
    opts = parser.parse_args()
    raw = opts.pin.read_bytes()
    require(sha256(raw).hexdigest() == opts.sha256, "wrong checkpoint")
    print(json.dumps(review(opts.archive, codec.loads(raw)), sort_keys=True, indent=2))
