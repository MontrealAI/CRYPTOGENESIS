"""Independent checker controls. Run python3 -B test_prices.py slates.jsonl."""
from collections import Counter
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
from random import Random
import sys

from check_slates import possible, PAIRS, period, regenerate, require


def controls(stream):
    rng = Random(18487)
    for _ in range(2500):
        low = [rng.randrange(6) for i in range(4)]
        high = [x+rng.randrange(6) for x in low]
        pairs = [(i,j,rng.randrange(15)) for i,j in PAIRS]
        gross = rng.randrange(25)
        box = product(*(range(m,n+1) for m,n in zip(low,high)))
        exact = any(sum(x)==gross and all(x[i]+x[j]>=v for i,j,v in pairs) for x in box)
        require(possible(low.copy(),high.copy(),pairs,gross)==exact, "box disagrees with enumeration")
    with Path(stream).open(encoding="utf-8") as raw:
        x = json.loads(raw.readline())
    market = next(regenerate(470598196,0))
    period(x,market,Counter())
    reasons = ["missing a feasible group","duplicate or ineligible slate","unproved minimum",
               "nonhonest profile does not lose at least one credit","R6 generator mismatch"]
    for i, reason in enumerate(reasons):
        y = deepcopy(x)
        if i==0:
            y["slates"].pop()
        elif i==1:
            y["slates"].append(y["slates"][0])
        elif i in (2,3):
            delta = 1 if i==2 else -1
            y["slates"][0]["pay"][0] += delta
            y["slates"][0]["total"] += delta
        else:
            y["m"]["providers"][0]["owner"] = 5
        try:
            period(y,market,Counter())
        except ValueError as exc:
            require(str(exc)==reason, "unexpected control result")
        else:
            raise ValueError("changed quote accepted")
    return dict(status="PASS",integer_boxes=2500,positive_controls=1,negative_controls=len(reasons))


if __name__ == "__main__":
    print(json.dumps(controls(sys.argv[1]),sort_keys=True))
