"""Signed TEST readback controls from the first sealed height of attempt 3."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from concurrent_restart import ComponentCrypto, StandardNativeLedger, overlap
from cryptogenesis.ledger import LedgerError
from subset_replay import proofs, verify_certified, checkpoint, wallet


def controls(native, library):
    parent = StandardNativeLedger(wallet.read_json(native/"genesis.json"), ComponentCrypto(library))
    seal = proofs.load(native/"seals/00000001","seal",proofs.anchor(parent))["seal"]
    expected = checkpoint(verify_certified(parent,seal))
    original = checkpoint(parent)
    failures = []
    names = ("ml-dsa-65","slh-dsa-sha2-128f")
    for phase, field in (("prevotes","signatures"),("precommits","signatures"),("native_block","certificate")):
        collection = seal[phase][field]
        if len(collection) != 3 or any(set(row)!=set(names) for row in collection.values()):
            raise ValueError("unexpected signed test fixture")
        for member in sorted(collection):
            for family in names:
                bad = deepcopy(seal)
                row = bad[phase][field][member]
                sig = row[family]
                row[family] = ("A" if sig[0]!="A" else "B")+sig[1:]
                failures.append((phase+"/"+member+"/"+family,bad))
        for kind in ("family","quorum"):
            bad = deepcopy(seal)
            group = bad[phase][field]
            member = min(group)
            if kind == "quorum":
                del group[member]
            else:
                del group[member][names[1]]
            failures.append((phase+"/"+kind,bad))

    def run():
        refused = []
        for tag, value in failures:
            try:
                verify_certified(parent,value)
            except LedgerError:
                refused.append(tag)
            else:
                raise ValueError("accepted changed certificate",tag)
            if checkpoint(parent) != original:
                raise ValueError("failed test changed parent")
        if checkpoint(verify_certified(parent,seal)) != expected:
            raise ValueError("original seal did not reproduce")
        return refused

    baseline = run()
    # Start a second verifier with no first-pass signature memo.
    parent = StandardNativeLedger(wallet.read_json(native/"genesis.json"), ComponentCrypto(library))
    counters = dict(signatures=0,quorums=0)
    with overlap(library,4,counters):
        candidate = run()
    if baseline != candidate or len(candidate)!=24 or not counters["quorums"]:
        raise ValueError("refusal coverage")
    return dict(height=expected["height"],tip=expected["tip"],both_refused=candidate,
                source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),qualification_credit=False)


if __name__=="__main__":
    if not sys.flags.isolated or not __debug__:
        raise ValueError("isolated Python required")
    print(json.dumps(controls(Path(sys.argv[1]),Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])),sort_keys=True))
