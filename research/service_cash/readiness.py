"""Finite TEST research. Reserve every remaining readiness cost before quoting new work."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path


SLATES = "4111258268db5524ba527dc1706ed7fddb640b9de4da9fe9c1600e5c9dea239c"
PERIODS = 12
# #449 joint.md, power 100 or 50. No TEST or fiat conversion is assumed.
READINESS, DISPATCH, FEES = 10, 1, 60
MAX_UNIT = 2


def admission(cash, *, held, remaining, unit):
    """Can one optional order be funded with zero receipts now or later?"""
    if (any(type(v) is not int or v < 0 for v in (cash, held, remaining, unit))
            or unit not in (1, MAX_UNIT) or not remaining or held > cash):
        raise ValueError("invalid funding input")
    floor = held + READINESS * (unit + MAX_UNIT * (remaining - 1))
    return {"readiness_gap": max(0, floor - cash),
            "with_order_gap": max(0, floor + DISPATCH * unit - cash)}


def schedule(rows, rule, opening=None):
    """Self-funded R144. No pooling, supporter credit, fee reuse or revenue forecast."""
    if rule not in ("fixed", "choice") or len(rows) != PERIODS:
        raise ValueError("unknown menu or wrong horizon")
    if opening is not None and (type(opening) is not int or opening < 0):
        raise ValueError("invalid opening balance")
    buyer, reviewer = 800, 144
    spent = orders = received = lost = 0
    required = worst_prefix = 0
    for i, row in enumerate(rows):
        m = row["m"]
        if m["power"] not in (100, 50) or m["t"] != i:
            raise ValueError("unsupported unit or period")
        unit = 100 // m["power"]
        buyer += m["income"]
        menu = [q for q in row["slates"] if rule == "choice" or q["ids"] == row["fixed"]]
        best = min(menu, key=lambda q: (q["total"], q["cost"], q["key"]), default=None)
        buy = (best is not None and reviewer >= 12 and buyer >= best["total"] + 24
               and m["value"] * unit > best["total"] + FEES)
        if opening is not None:
            quote = admission(opening - spent, held=0, remaining=PERIODS - i, unit=unit)
            if quote["readiness_gap"]:
                raise ValueError("unfunded protected readiness")
            if buy and quote["with_order_gap"]:
                lost += 1
                buy = False
        if buy:
            orders += 1
            buyer -= best["total"] + 24
            reviewer -= 12
            received += FEES
        spent += (READINESS + DISPATCH * int(buy)) * unit
        # Independent readback of every prefix with the most costly remaining readiness.
        required = max(required, spent + (PERIODS - i - 1) * MAX_UNIT * READINESS)
        worst_prefix = max(worst_prefix, spent - received)
    if opening is not None and required > opening:
        raise ArithmeticError("unfunded future readiness")
    return dict(orders=orders, declined_for_security=lost, actual_cost=spent,
                fee_only=int(worst_prefix == 0), covered_at_120=int(worst_prefix <= 120),
                covered_orders_at_120=orders * int(worst_prefix <= 120),
                ready_without_fees_at_120=int(spent <= 120),
                required=required)


def compare(raw):
    if sha256(raw).hexdigest() != SLATES:
        raise ValueError("expected exact #449 provider stream")
    rows = [json.loads(line) for line in raw.splitlines()]
    paths = [rows[i:i+PERIODS] for i in range(0, len(rows), PERIODS)]
    result = {"stream_sha256": SLATES, "markets": len(paths), "periods": PERIODS,
              "authority": "NONE", "units": "modeled only"}
    floor = PERIODS * MAX_UNIT * READINESS
    maximum = floor + PERIODS * MAX_UNIT * DISPATCH
    for rule in ("fixed", "choice"):
        totals = Counter()
        for market in paths:
            row = schedule(market, rule)
            totals["minimum_after_observing_first_power"] = max(totals["minimum_after_observing_first_power"], row.pop("required"))
            totals.update(row)
        experiments = []
        # Funding before the first observation must assume MAX_UNIT even then.
        after_first = max(READINESS * (100 // m[0]["m"]["power"] + MAX_UNIT * (PERIODS - 1)) for m in paths)
        for opening in sorted({after_first, floor, totals["minimum_after_observing_first_power"], maximum}):
            funded = [schedule(market, rule, opening) for market in paths]
            experiments.append({"opening_per_market": opening, "markets_covered": len(funded),
                                "orders": sum(row["orders"] for row in funded),
                                "declined_for_security": sum(row["declined_for_security"] for row in funded)})
        result[rule] = {"original": dict(totals), "without_fee_credit": experiments}
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("stream", type=Path)
    print(json.dumps(compare(parser.parse_args().stream.read_bytes()), indent=2, sort_keys=True))
