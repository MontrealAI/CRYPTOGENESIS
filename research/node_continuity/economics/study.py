"""Reproduce a bounded offline NODE study. No network, signing, payment or policy changes."""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb
from pathlib import Path
from statistics import median

if __package__:
    from . import costs
else:
    import costs

ROOT = Path(__file__).resolve().parent
PR439 = "ba85999e427fcdc85337a2f67ceca556648c1ec9"
MAIN = "e182f87cda44834c68e74d972fd1a9135703f575"
PINS = {
    "matched-batch/comparison.json": "bf30d5824211ac6dfe40ba7e42297c684fc33a2ed2a36b9340b4fb633ff08168",
    "peer-batch/aggregate.json": "6738e9bcfd7e62db0f6cbce85b0cf1d528fa95312f1197e8bc841cb5c5ef195a",
    "peer-batch-rejoin/aggregate.json": "527d1e063f41546c08e693e974fc7f6f3a64b2f22267420175cf8d7fb73b956c",
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def observations(root=ROOT):
    inputs = []
    for path, pin in PINS.items():
        raw = (root / "inputs" / path).read_bytes()
        require(sha256(raw).hexdigest() == pin, "changed #439 input " + path)
        inputs.append(json.loads(raw))
    matched, peers, recovery = inputs
    seals = [sum(h["frames"]) for h in peers["heights"]]
    count = sum(h["transactions"] for h in peers["heights"])
    require(count == matched["transactions"] == recovery["receipt_count"] == 12, "different workload")
    require(matched["balances_equal"] and recovery["all_exact_receipts_match"] and
            recovery["all_recovered"] and sum(peers["final_balances"].values()) == 10**9, "incomplete")
    require(all(max(h["frames"]) <= 2**21 for h in peers["heights"]), "unexpected frame size")
    require(sum(row["count"] for row in recovery["refusal_counts"]) == recovery["total_refusals"],
            "unreconciled refusals")
    require(all(r["distinct_pids"] == r["native_cold_reopen"] == r["finality_reopen"] == 77 and
                r["receipt_sets_match"] for r in peers["observations"]), "different reopen results")
    raw = sum(seals) * recovery["total_replicas"]
    return {
        "provenance": "Recalculated from #439 aggregate results only, single administrator",
        "source": PR439, "pins": PINS, "transfers_per_history": count,
        "separate_direct_certificates": {
            "single_bytes": matched["individual_bytes"], "group_bytes": matched["grouped_bytes"],
            "bytes_saved_each_complete_copy": matched["individual_bytes"] - matched["grouped_bytes"],
            "fraction_saved": rnd(1 - F(matched["grouped_bytes"], matched["individual_bytes"])),
            "signature_components_saved": matched["individual_components"] - matched["grouped_components"],
        },
        "full_peer_rounds": {
            "bytes_by_height": seals, "bytes_total": sum(seals),
            "useful_bytes_per_transfer_one_copy": sum(seals) / count,
            "roster": peers["roster"], "active": peers["quorum"], "absent": peers["offline"],
        },
        "subsequent_keyless_recovery": {
            "copies": recovery["total_replicas"], "raw_seal_copy_floor": raw,
            "http_response_bytes": recovery["total_http_bytes"],
            "bytes_above_raw_floor_including_manifests_and_failures": recovery["total_http_bytes"] - raw,
            "requests": recovery["total_http_attempts"], "refusals": recovery["total_refusals"],
        },
    }


def rnd(x):
    return float(format(float(x), ".11g"))


def draw(population, controlled, n, *, replace=False):
    """Integer mass by number of withholding seats. With replacement = iid tickets."""
    require(all(type(a) is int for a in (population, controlled, n)) and
            0 <= controlled <= population and 1 <= n <= population, "invalid roster")
    honest = population - controlled
    if replace:
        return [comb(n, k) * controlled**k * honest**(n-k) for k in range(n + 1)]
    return [comb(controlled, k) * comb(honest, n-k) for k in range(n + 1)]


def tail(mass, threshold):
    return F(sum(mass[max(0, threshold):]), sum(mass))


def outage(mass, q, offline):
    """Honest seats are offline independently, conditioned on the drawn committee."""
    n = len(mass) - 1
    require(1 <= q <= n and 0 <= offline <= 1, "invalid availability")
    d, a = offline.denominator, offline.numerator
    # All terms share denominator sum(mass) * d**n. Sum the available side.
    ok = 0
    for k in range(n - q + 1):
        available = sum(comb(n-k, i) * (d-a)**i * a**(n-k-i) for i in range(q, n-k+1))
        ok += mass[k] * available * d**k
    return 1 - F(ok, sum(mass) * d**n)


def committee(n, share_pct):
    population = 1_000_000
    controlled = population * share_pct // 100
    q = 2*n // 3 + 1
    seats_to_block = n - q + 1
    no_honest_guarantee = 2*q - n
    mass = draw(population, controlled, n)
    one = tail(mass, seats_to_block)
    return {
        "n": n, "q": q, "withholding_pct": share_pct, "unavailable_margin": n-q,
        "min_intersection": no_honest_guarantee, "p_short": rnd(one),
        "p_no_guaranteed_honest_intersection": rnd(tail(mass, no_honest_guarantee)),
        "p_short_one_extra_honest_lost": rnd(tail(mass, seats_to_block-1)),
        "p_short_iid_honest_downtime_2pct": rnd(outage(mass, q, F(1, 50))),
        "p_short_any_100_independent_redraws": rnd(1-(1-one)**100),
        "p_short_iid_stake_tickets": rnd(tail(draw(population, controlled, n, replace=True), seats_to_block)),
        "phase_all_to_all_directed_sends": n*(n-1), "one_collector_in_and_out_sends": 2*(n-1),
    }


def common_domain():
    # One provider lost, 5 equal 200k domains with 10% noncooperation in EACH domain.
    # Balance sample: exactly 4 per domain, one whole domain absent, 3 more losses halt.
    mass = draw(200_000, 20_000, 4)
    totals = [1]
    for _ in range(4):
        temp = [0] * (len(totals)+4)
        for i, a in enumerate(totals):
            for j, b in enumerate(mass):
                temp[i+j] += a*b
        totals = temp
    return {
        "n": 20, "q": 14, "fixed_outage_domains": 1, "equal_domains": 5, "per_domain_withholding_pct": 10,
        "p_short_uniform": rnd(tail(draw(1_000_000, 280_000, 20), 7)),
        "p_short_four_per_domain": rnd(tail(totals, 3)),
        "p_short_if_seven_assigned_same_failed_domain": 1,
        "p_short_if_ten_pct_identities_can_duplicate_fivefold":
            rnd(tail(draw(1_400_000, 500_000, 20), 7)),
    }


def renewal(gross, fee, payer, reviewer, workers, reserved):
    """One four-job tranche, no future revenue, all amounts in historical TEST units."""
    require(len(workers) == 4 and len(reserved) == 6 and
            all(type(x) is int and x >= 0 for x in (gross, fee, payer, reviewer, *workers, *reserved)),
            "cash input")
    costs = [gross + 8*fee, 4*fee, *([2*fee]*4)]
    cash = [payer, reviewer, *workers]
    gaps = [max(0, d + reserve - c) for d, reserve, c in zip(costs, reserved, cash)]
    return {"funds_required": costs, "liquidity": sum(costs), "deficits": gaps, "fees": fee*20,
            "coverage_only": not any(gaps), "authority": "none"}


def cover(savings, bribe, detection, false_refusal, hold_up):
    """Integer quote making honest service individually rational and strictly preferred.

    A sponsor blockage applies equally to apparently valid claims. A false refusal
    is a final error on honest evidence. A detected omission earns no new fee.
    The outside option is zero, honest service costs savings, omission costs zero.
    """
    require(savings >= 0 and bribe >= 0 and all(0 <= x <= 1 for x in
            (detection, false_refusal, hold_up)), "bad assumption")
    advantage = (detection - false_refusal)*(1-hold_up)
    return None if advantage <= 0 else (savings+bribe)//advantage + 1


def main():
    # Workers modeled with exact fee cover to isolate documented sponsor and reviewer gaps.
    repeat = renewal(207, 3, 205, 2, [6]*4, [0]*6)
    return {
        "canonical": MAIN, "kind": "offline TEST aggregates and scenarios, no authority",
        "prior": observations(), "registry_equal_seats": 1_000_000,
        "scenarios": [committee(n, s) for s in (10, 20, 25) for n in (4, 19, 20, 22, 31, 64, 115, 256)],
        "stress": common_domain(), "R6_repeated_minimum_worker_cover": repeat,
        "model_min_integer_fee": [
            {"cost": 30, "bribe": b, "detection_pct": d, "false_refusal_pct": 2,
             "hold_up_pct": h, "strict_fee": cover(30, b, F(d, 100), F(2, 100), F(h, 100))}
            for b in (0, 10) for d in (2, 50, 90) for h in (0, 20)
        ],
        "lookup_local": lookup(),
        "block_sensitivity": costs.loads(),
        "costs_unknown": costs.quote(dict.fromkeys(costs.LINES), 12),
    }


def lookup(root=ROOT):
    raw = (root / "lookup.json").read_bytes()
    require(sha256(raw).hexdigest() == "6e4ebaadf159098577f5a32af267b73a85d521ac9b1e8b84ab85336a3c52700a",
            "changed measurement file")
    require(sha256((root / "protocol.md").read_bytes()).hexdigest() ==
            "b382cf0add7f44353313a1370e680c9796ec370c64fb354df4461dcff1adb1d0", "changed protocol")
    record = json.loads(raw)
    require(record["source"] == MAIN and record["scriptSHA256"] == sha256(
        (root / "lookup.mjs").read_bytes()).hexdigest(), "mismatched benchmark code")
    samples = record["samples"]
    require(len(samples) == 12 and all(r["changedMediaRefusedByBinder"] for r in samples)
            and len({r["answersSHA256"] for r in samples}) == 1, "inconsistent answers")
    result = {}
    for name in ("request", "wave", "rehash", "snapshot"):
        rows = [r for r in samples if r["mode"] == name]
        require(len(rows) == 3, "incomplete samples")
        result[name] = {
            "median_elapsed_us": median(r["elapsedUs"] for r in rows),
            "median_cpu_us": median(r["userUs"] + r["systemUs"] for r in rows),
            "median_peak_KiB": median(r["peakKiB"] for r in rows),
            "ledger_bytes_per_sample": rows[0]["ledgerBytes"], "passes_per_sample": rows[0]["passes"],
        }
    return result


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, sort_keys=True))
