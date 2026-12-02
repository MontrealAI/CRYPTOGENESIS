"""Review lock certificates against the pinned source and Lean vectors without signing."""

from argparse import ArgumentParser
import ast
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from types import SimpleNamespace

from cryptogenesis.codec import MAX_INT, loads
from cryptogenesis.ledger import LedgerError

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = {
    "qualification/round_transcript.py": "75c54a674a2526bdb484c1b28e03d89cdfa21fe6fcb8b9b19f183011a4a89b0f",
    "qualification/formal/SignerCases.lean": "0fca08c99d99c686229b208a192ca29918af32cda7dab872909648f8f7739609",
    "qualification/formal/NativeCrossRound.lean": "1f785705fc7957f316af36ec5259f35fef266132fd7cb2be4aaeebe5fe83e0a3",
    "qualification/formal/signer-cases.txt": "1610a24a71809ba89f11c1498ad0a55026724120894a20896eea0562c49cbf84",
}
PHASES = ("prevote", "precommit")


class AtSigningBoundary(Exception):
    pass


class DecodedJournal:
    """Supply the declared input view and reject any access beyond this scope."""

    def __init__(self, lock):
        self.lock = lock

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, command, parameters=()):
        if command == "BEGIN IMMEDIATE":
            value = None
        elif command == "SELECT number, phase FROM votes ORDER BY number DESC, phase DESC LIMIT 1":
            value = None
        elif command == "SELECT proposal, signatures FROM votes WHERE number=? AND phase=?":
            # The fresh-vote subdecision starts after the existing-vote check.
            value = None
        elif command == "SELECT number, proposal FROM votes WHERE phase=1 ORDER BY number DESC LIMIT 1":
            value = self.lock
        else:
            raise AssertionError("source attempted an out-of-scope journal operation")
        return SimpleNamespace(fetchone=lambda: value)


def _stop(*_):
    raise AtSigningBoundary


def _runtime(signer_type, number, phase, lock, proof):
    """Evaluate the actual helper and branch. Hide position from this subdecision."""
    signer = object.__new__(signer_type)
    signer.database = DecodedJournal(lock)
    signer.validator = "disposable"
    signer.rules = SimpleNamespace(body=lambda *_: {}, vote_packet=_stop, verify=lambda _: None)
    try:
        signer.vote(number, phase, "requested", proof)
    except LedgerError:
        return False
    except AtSigningBoundary:
        return True
    raise AssertionError("signer did not stop at the signing boundary")


def lean_reference(number, phase, lock, proof):
    """Direct interpretation of pinned fresh on authenticated decoded inputs."""
    if phase == "prevote" and (lock is None or lock[1] == "requested"):
        return True
    if proof is None or proof["phase"] != "prevote" or proof["proposal"] != "requested":
        return False
    if phase == "precommit":
        return proof["round"] == number
    return number > proof["round"] >= lock[0]


def _represent(number, phase, lock, proof):
    rounds = [number]
    if lock is not None:
        rounds.append(lock[0])
    if proof is not None:
        rounds.append(proof["round"])
    position = {value: index for index, value in enumerate(sorted(set(rounds)))}
    return (phase, lock[1] == "requested" if lock is not None else None,
            proof["phase"] if proof is not None else None,
            proof["proposal"] == "requested" if proof is not None else None,
            *(position[value] for value in rounds))


def _independent_classes(signer_type):
    rounds = (0, 1, MAX_INT - 1, MAX_INT)
    names = ("requested", "different")
    locks = [None, *product(rounds, names)]
    proofs = [None, *({"round": round_, "phase": phase, "proposal": value}
                     for round_, phase, value in product(rounds, PHASES, names))]
    expected = {}
    evaluations = 0
    for number, phase, lock, proof in product(rounds, PHASES, locks, proofs):
        representative = _represent(number, phase, lock, proof)
        allowed = lean_reference(number, phase, lock, proof)
        if (_runtime(signer_type, number, phase, lock, proof) != allowed
                or expected.get(representative, allowed) != allowed):
            raise ValueError("actual lock rule disagrees with the formal projection in decoded scope")
        expected[representative] = allowed
        evaluations += 1
    return expected, evaluations


def _lean_vectors(signer_type):
    vectors = ROOT / "qualification/formal/signer-cases.txt"
    latest = (None, 0, 2)
    proof_rows = (None, (0, "prevote", 0), (1, "prevote", 1), (2, "prevote", 1), (1, "precommit", 1))
    checked = positives = 0
    for line in vectors.read_text().splitlines():
        state, number, phase, value, cert, expected = map(int, line.split())
        # Both phases already exist at the latest round of either pinned nonempty journal.
        if latest[state] is not None and number <= latest[state]:
            continue
        lock = None if state == 0 else (latest[state], "requested" if (state - 1) == value else "different")
        proof = None
        if proof_rows[cert] is not None:
            r, p, v = proof_rows[cert]
            proof = {"round": r, "phase": p, "proposal": "requested" if v == value else "different"}
        if _runtime(signer_type, number, PHASES[phase], lock, proof) != bool(expected):
            raise ValueError("fresh-vote qualification disagrees with a committed Lean vector")
        checked += 1
        positives += expected
    if not positives:
        raise ValueError("the vector projection omitted every positive permission")
    return {"fresh_vectors": checked, "fresh_permissions": positives}


def _validated_sources():
    for name, pin in EXPECTED.items():
        if sha256((ROOT / name).read_bytes()).hexdigest() != pin:
            raise ValueError(f"unreviewed source commitment for {name}")
    # Inspect the complete pinned AST. The mathematical normalization is
    # justified in the accompanying proof and relies on these exact bytes.
    ast.parse((ROOT / "qualification/round_transcript.py").read_bytes())


def review(certificate):
    _validated_sources()
    from qualification.round_transcript import _Signer
    if (type(certificate) is not dict
            or set(certificate) != {"schema", "source_sha256", "rules", "classes"}
            or certificate["schema"] != "cryptogenesis.decoded-lock-certificate.v1"
            or certificate["source_sha256"] != EXPECTED
            or certificate["rules"] != ["same-round-prevote-proof", "no-lock-or-same-value",
                                        "lock-round<=proof-round<vote-round"]):
        raise ValueError("incorrect certificate scope, commitments or rules")
    expected, evaluations = _independent_classes(_Signer)
    if type(certificate["classes"]) is not list or len(certificate["classes"]) != len(expected):
        raise ValueError("certificate omits or adds decision classes")
    for record in certificate["classes"]:
        if (type(record) is not dict or set(record) != {"case", "allowed"}
                or type(record["allowed"]) is not bool or type(record["case"]) is not list
                or len(record["case"]) < 5):
            raise ValueError("invalid decision class")
        key = tuple(record["case"])
        if type(record["case"][1]) not in (bool, type(None)) or type(record["case"][3]) not in (bool, type(None)):
            raise ValueError("invalid value relationship in decision class")
        if any(type(rank) is not int for rank in record["case"][4:]):
            raise ValueError("invalid round ordering in decision class")
        if expected.pop(key, None) is not record["allowed"]:
            raise ValueError("incorrect, duplicate or unsupported decision class")
    return {"accepted": True, "classes": len(certificate["classes"]), "source_evaluations": evaluations,
            **_lean_vectors(_Signer), "scope": "pinned lock subdecision on decoded inputs", "production_authority": False}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("certificate", type=Path)
    args = parser.parse_args()
    if args.certificate.stat().st_size > 256 * 1024:
        parser.error("certificate exceeds the passive evidence limit")
    try:
        print(json.dumps(review(loads(args.certificate.read_bytes())), indent=2, sort_keys=True))
    except (ValueError, TypeError, IndexError) as error:
        parser.exit(1, f"lock review stopped: {error}\n")


if __name__ == "__main__":
    main()
