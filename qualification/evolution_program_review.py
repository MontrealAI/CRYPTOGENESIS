"""Passively check the frozen history instrument against both original public reports."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from qualification.evolution_receipt_cases import SOURCE_ROOT, SOURCES

PROGRAM_SHA256 = "e90e31eeb47249af50f824856f7ab68e3695ddc2c5fa6337508cc452b330058f"
INSTRUMENT_SHA256 = "4f7751abc4af7675d5ff7608142247461c3ffad003a411d86aa5b213123d7035"
FIELDS = {"digest": "file", "block": "tip", "chain": "genesis", "height": "index",
          "alice": "alice_units", "bob": "bob_units"}


def semantic(program, row):
    """Interpret the positive-atom program independently without loading constructor code."""
    def same(x, y):
        return type(x) is type(y) and x == y

    def satisfied(atom):
        op, field = atom[:2]
        if field not in row:
            return False
        if op == "has":
            return True
        if op == "literal":
            return same(row[field], atom[2])
        if op == "equal":
            return atom[2] in row and same(row[field], row[atom[2]])
        raise ValueError("unexpected passive atom")

    matched = {pos for pos, atom in enumerate(program["atoms"]) if satisfied(atom)}
    clauses = program["reject_training_negatives"]
    if any(not group for group in clauses):
        return "undetermined"
    if len(matched) == len(program["atoms"]):
        return "consistent"
    return "inconsistent" if any(matched.isdisjoint(c) for c in clauses) else "undetermined"


def documents():
    pins = {
        "checkpoint": "e8449fd650b3738c354769bde64151d71f5f68e811b177c2d5ff125da0afd54e",
        "reserve": "a4d95f68bd6d8ad79fccfd9f8f62e1ff934420ffa1e141ecdc4f05c9eee4cea8",
    }
    def read(key):
        raw = (SOURCE_ROOT / "evidence" / (SOURCES[key] + ".json")).read_bytes()
        if sha256(raw).hexdigest() != pins[key]:
            raise ValueError("the pinned public qualification evidence changed")
        return json.loads(raw)

    return read("checkpoint")["campaigns"], read("reserve")["replay_cases"]


def records():
    checkpoints, replays = documents()
    rows = []
    for campaign in checkpoints:
        report = campaign["report"]
        head = report["head"]
        anchor = head["anchor"]
        # Join on the cryptographically bound chain identifier, then check roster size independently.
        replay, = (item for item in replays if item["chain_id"] == anchor["chain_id"])
        if replay["validators"] != head["validator_count"]:
            raise ValueError("quorum cohort disagrees")
        rows.append({"digest": report["archive_sha256"], "file": replay["ledger_sha256"],
                     "block": anchor["block_id"], "tip": replay["tip"], "height": anchor["height"],
                     "index": replay["height"], "chain": anchor["chain_id"], "genesis": replay["chain_id"],
                     "alice": head["balances"]["alice"], "alice_units": replay["balances"]["alice"],
                     "bob": head["balances"]["bob"], "bob_units": replay["balances"]["bob"]})
    if len(rows) != 2 or any(any(r[a] != r[b] for a, b in FIELDS.items()) for r in rows):
        raise ValueError("source records fail the complete pinned field-by-field baseline")
    return rows


def qualify(program_file, instrument):
    data = program_file.read_bytes()
    if sha256(data).hexdigest() != PROGRAM_SHA256 or sha256(instrument.read_bytes()).hexdigest() != INSTRUMENT_SHA256:
        raise ValueError("the submitted instrument or program differs from the review commitment")
    program = json.loads(data)
    original = records()
    altered = []
    for index, record in enumerate(original):
        reference = original[1-index]
        diff = [right for right in FIELDS.values() if record[right] != reference[right]]
        for size in (1, 2):
            for swaps in combinations(diff, size):
                altered.append({**record, **{k: reference[k] for k in swaps}})
        for right in FIELDS.values():
            altered.append({k: v for k, v in record.items() if k != right})
    counts = Counter(semantic(program, r) for r in altered)
    if not all(semantic(program, r) == "consistent" for r in original) or counts != {"inconsistent": 32}:
        raise ValueError("submitted passive program did not preserve genuine records or detect training discrepancies")
    # The two cohorts ended with identical balances. Vary only one observation of an amount.
    balance_disagreement = {**original[0], "alice_units": original[0]["alice_units"] + 1}
    out_of_scope = semantic(program, balance_disagreement)
    if balance_disagreement["alice_units"] == balance_disagreement["alice"] or out_of_scope != "undetermined":
        raise ValueError("scope control ceased to distinguish corroboration from training evidence")
    return {"schema": "cryptogenesis.binding-review.v1", "program_sha256": PROGRAM_SHA256,
            "instrument_sha256": INSTRUMENT_SHA256, "mission": "historical-ownership-corroboration",
            "verified": True, "reviewer": "separate passive evaluator over public sources",
            "original_public_histories_matched": len(original), "controlled_training_inconsistencies": counts["inconsistent"],
            "prior_checker_decision_on_fresh_balance_disagreement": "inconsistent",
            "instrument_decision_on_fresh_balance_disagreement": out_of_scope,
            "scope": "Advisory consistency on the two pinned public reports and explicit discrepancies. Replaying either certificate or checking a trusted exact field requires the independent domain verifier.",
            "production_authority": False}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--program", type=Path, required=True)
    parser.add_argument("--instrument", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(qualify(args.program, args.instrument), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
