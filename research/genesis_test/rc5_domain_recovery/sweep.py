"""Read archived native TEST seals and check every asynchronous observation."""
from collections import Counter
from hashlib import sha256
from itertools import permutations, product
from pathlib import Path
import json
import os
import sys

from support import Support

SOURCE = "d37e36e4130af21227073d7869d2114cdccaa4ed"
TREE = "bb09d9889df96f013f027269a147a908c6c6b548"
INVENTORY = "6e2de02c192b03fda669ba8288d5bdf74e2de8fc5e17b5a6767f40bd4ee75e08"
PIN = ("923ac00af4ac5c025b46a74d0232d27ee14d4c884730b93c609ccac9f7e276ae25e4453026e4bdbcaefe0aacc9c5b141:"
       "a4f4d4efd82d4a84c0c242cb80b00dc9f7151bbe1405b8e9201ea8538c86517dcf92ed6e61cb81c56463bfb66c5bc0ac")


def require(test, reason):
    if not test:
        raise ValueError(reason)


def oracle(at):
    # Independent schedule from the pinned three-domain experiment.
    # Two 250-unit claims at B1 and C1 draw on A1. Source acknowledgements
    # are A2 and A3. A11 locks 31, B9 cancels and A12 refunds.
    a, b, c = at
    if ((a == 0 and (b or c)) or (a >= 2 and b == 0) or (a >= 3 and c == 0)
            or (b == 9 and a < 11) or (a == 12 and b < 9)):
        return None
    pending = (int(b == 0) + int(c == 0)) if a else 0
    transit = pending * 250 + 31 * (a == 11)
    escrow = 15 * ((6 <= a < 10) + (4 <= b < 8) + (4 <= c < 8))
    decisions = dict(pending=pending + (a == 11 and b < 9),
                     claimed=int(b > 0 and a < 2) + int(c > 0 and a < 3),
                     cancelled=int(b == 9 and a == 11), refunded=int(a == 12),
                     settled=int(a >= 2) + int(a >= 3))
    return dict(domains=3, supply=1000000, spendable=1000000 - transit - escrow,
                application_escrow=escrow, in_transit=transit, entitlements=decisions)


def plans(support):
    require(support.tips == (12, 9, 8) and len(support.requirements) == 6, "fixture shape")
    observations = list(product(range(13), range(10), range(9)))
    valid = {x: oracle(x) for x in observations if oracle(x) is not None}
    require(len(valid) == 746, "independent count")
    for observed in observations:
        proposed = support.required(observed)
        require(proposed in valid and all(a <= b for a, b in zip(observed, proposed)), "invalid extension")
        if observed in valid:
            require(observed == proposed, "changed a compatible observation")
        else:
            # Brute force establishes componentwise minimality, including
            # cases with multiple missing prerequisites and chained receipts.
            for other in valid:
                if all(a <= b for a, b in zip(observed, other)):
                    require(all(a <= b for a, b in zip(proposed, other)), "unnecessary history requested")
        yield observed, proposed, valid.get(observed)


def archive(root):
    paths = sorted(p for p in root.rglob("*") if p.is_file())
    records = "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}\n" for p in paths)
    require(len(paths) == 66 and sha256(records.encode()).hexdigest() == INVENTORY, "archive inventory")
    report = json.loads((root / "report.json").read_bytes())
    require((report["source"], report["tree"], report["public_pin"]) == (SOURCE, TREE, PIN), "wrong source or pin")


def run(root):
    from cryptogenesis import native_federation as federation, wallet
    from cryptogenesis.codec import digest
    from cryptogenesis.ledger import LedgerError
    from qualification import proof_components
    from qualification.component_consensus import ComponentCrypto
    from qualification.unified_network import verify_certified
    from qualification.unified_rules import StandardNativeLedger

    archive(root)
    pin = wallet.read_json(root / "public-pins.json")
    require(digest("test-federation-checkpoints-v1", pin) == PIN, "changed checkpoints")
    registry = pin["registry"]
    points, histories, keys = [], [], set()
    for slot, target in enumerate(pin["cuts"]["terminal"]["checkpoints"]):
        public = root / f"domain-{slot:04d}"
        genesis = wallet.read_json(public / "genesis.json")
        chain = StandardNativeLedger(genesis, ComponentCrypto(Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])))
        require(federation.slot(chain) == slot and chain.chain_id == target["chain_id"], "domain identity")
        roster = {key for policy in genesis["validators"].values() for key in policy["keys"].values()}
        require(len(genesis["validators"]) == 4 and not roster.intersection(keys), "roster overlap")
        keys.update(roster)
        rows, blocks = [chain], []
        for h in range(1, target["height"] + 1):
            obj = proof_components.load(public / "seals" / f"{h:08d}", "seal", proof_components.anchor(chain))
            chain = verify_certified(chain, obj["seal"])
            blocks.append(obj["seal"]["native_block"])
            rows.append(chain)
        points.append(rows)
        histories.append(blocks)
    index = Support.from_verified(histories)
    for cut in pin["cuts"].values():
        at = []
        for rows, mark in zip(points, cut["checkpoints"], strict=True):
            chain = rows[mark["height"]]
            require(dict(chain_id=chain.chain_id, height=chain.height, state_root=chain.state_commitment(),
                         tip=chain.tip) == mark, "historical checkpoint")
            at.append(chain.height)
        require(oracle(at) == cut["conservation"], "independent historical accounting")
    totals = Counter()
    for original, needed, expected in plans(index):
        selected = tuple(rows[h] for rows, h in zip(points, original))
        for order in permutations(selected):
            try:
                value = federation.reconcile(order, registry)
            except LedgerError as exc:
                if expected is not None or str(exc) not in (
                    "destination decision lacks its matching certified source reservation",
                    "source closure lacks its required certified destination decision",
                ):
                    raise
                totals["refusals"] += 1
            else:
                require(expected is not None and value == expected, f"accounting error at {original}")
                totals["accepted"] += 1
        restored = [rows[h] for rows, h in zip(points, needed)]
        require(federation.reconcile(restored, registry) == oracle(needed), "forward extension")
        totals["needs_more_history" if original != needed else "unchanged"] += 1
    require(totals == dict(accepted=4476, refusals=2544, unchanged=746, needs_more_history=424), "totals")
    print(json.dumps(dict(source=SOURCE, observer="TEST", blocks=sum(index.tips), authority="NONE",
                          live=False, examples=[index.required(x) for x in [(0, 9, 0), (12, 0, 0)]],
                          **totals), sort_keys=True))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
