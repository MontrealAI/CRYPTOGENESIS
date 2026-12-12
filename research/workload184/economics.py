"""Separate #184 control. No enrollment, key creation, admission or monetary value."""
from collections import Counter
from hashlib import sha256
from math import comb
import json
from types import SimpleNamespace

from cryptogenesis.codec import digest
from cryptogenesis.ledger import Ledger
from cryptogenesis.validator_registry import (ValidatorRegistry, committee_ordinals,
                                               verify_committee, MEMBER_FIELDS)


def require(ok):
    if not ok:
        raise ValueError("control invariant failed")


def fee_test():
    # Test only the splitter on the registered five-seat rotating TEST economics.
    obj = SimpleNamespace(_genesis={"native_fees": {"collector": "fees"},
                                    "validator_economics": {"share_bps": 10000}})
    out = {}
    for label, fees in (("no_fee_flows",[0]*100), ("one_unit_sensitivity",[1]*100),
                        ("one_local_transfer",[60]), ("five_job_actions",[3]*5)):
        state = {"validator_payees": {str(i): f"p{i}" for i in range(5)},
                 "fee_fraction":0,"reward_cursor":0}
        credits = Counter()
        for fee in fees:
            change = Ledger.split_fee(obj, state, fee)
            require(sum(change.values()) == fee)
            credits.update(change)
        require(len(set(credits[f"p{i}"] for i in range(5))) == 1 and credits["fees"] == 0)
        out[label] = dict(total_TEST=sum(fees), per_active_seat_TEST=credits["p0"])
    return out


def exposure(n, k):
    # One unrestricted 5-seat draw, without replacement. An excessive draw
    # fails in full. Preserve that failure and assign it zero realized work.
    den = comb(n, 5)
    none = comb(n-k, 5)
    once = k*comb(n-k, 4)
    return dict(pool=n, common_owner_records=k, exactly_one=once/den,
                blocked=(den-none-once)/den, gross_multiple=(once*n)/(5*den),
                hidden_ownership_sensitivity_multiple=k)


def registry_test(n, k, samples=256):
    """Exercise the actual registry and verifier with synthetic commitments."""
    tree = ValidatorRegistry()
    for j in range(n):
        item = {field:digest("C1-"+field, j) for field in MEMBER_FIELDS[1:]}
        if j < k:
            item["operator"] = digest("C1-operator", 0)
        tree = tree.add(dict(role=f"v{j}", **item))
    records = [tree.prove(i) for i in range(n)]
    counts = Counter()
    for i in range(samples):
        args = dict(size=5, chain_id=digest("C1-chain", n), policy=digest("C1-policy", 5),
                    parent=digest("C1-parent", i), epoch=i+1,
                    seed=sha256(f"184-C1-independent-draws-{i}".encode()).hexdigest())
        ranks = committee_ordinals(tree.summary, **args)
        proofs = [records[r] for r in ranks]
        number = sum(p["member"]["operator"] == digest("C1-operator", 0) for p in proofs)
        try:
            verify_committee(tree.summary, proofs, minimum_domains=4, **args)
        except ValueError as exc:
            require(number > 1 and "concentration" in str(exc))
            counts["rejected"] += 1
        else:
            require(number <= 1)
            counts["selected" if number else "absent"] += 1
    return {key:counts[key] for key in ("rejected","selected","absent")}


def stress():
    cases = []
    for n in (96,64,48):
        for k in (1,2,4,8,16):
            cases.append({**exposure(n, k), "checked_ordinary_draws":registry_test(n,k)})
    # Per operator cost normalized to 1. D is actual demand relative to plan.
    # F is net monetizable fee revenue / full independent cost at plan volume.
    # This is sensitivity arithmetic, never a CAD valuation of TEST.
    rates = [dict(demand_fraction=d, fee_fraction=f, coverage=d*f, shortfall=max(0,1-d*f))
             for d in (0, .1, .5, 1) for f in (0, .1, .5, 1, 2)]
    return dict(scope="One ordinary five-seat draw, no priorities, disjoint handoff or redraw. No deployment credit.",
                splitter=fee_test(), coverage_sensitivity=rates, common_ownership=cases,
                actual_TEST_CAD_revenue=0)


if __name__ == "__main__":
    print(json.dumps(stress(),sort_keys=True,indent=2))
