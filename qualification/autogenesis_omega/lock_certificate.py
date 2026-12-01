"""Emit passive correspondence evidence for the reviewed Python lock subdecision."""

from argparse import ArgumentParser
import ast
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[2]
SIGNER = "qualification/round_transcript.py"
LEAN = "qualification/formal/SignerCases.lean"
THEOREM = "qualification/formal/NativeCrossRound.lean"
VECTORS = "qualification/formal/signer-cases.txt"
PINS = {
    SIGNER: "75c54a674a2526bdb484c1b28e03d89cdfa21fe6fcb8b9b19f183011a4a89b0f",
    LEAN: "0fca08c99d99c686229b208a192ca29918af32cda7dab872909648f8f7739609",
    THEOREM: "1f785705fc7957f316af36ec5259f35fef266132fd7cb2be4aaeebe5fe83e0a3",
    VECTORS: "1610a24a71809ba89f11c1498ad0a55026724120894a20896eea0562c49cbf84",
}
SCHEMA = "cryptogenesis.decoded-lock-certificate.v1"

# The fragment grammar is intentionally closed. Unknown control flow, additional
# calls and numeric operations outside these forms require a new proof rule.
LOCK_SELECT = '''
    lock = self.database.execute(
        "SELECT number, proposal FROM votes WHERE phase=1 ORDER BY number DESC LIMIT 1"
    ).fetchone()
'''
LOCK_BRANCH = '''
    if phase == "precommit":
        self._require_prevote_proof(proof, proposal, number, number)
    elif lock is not None and lock[1] != proposal:
        self._require_prevote_proof(proof, proposal, lock[0], number - 1)
'''
PROOF_CHECK = '''
    if proof is None:
        raise LedgerError("a prevote quorum for the proposal is required")
    self.rules.verify(proof)
    if (proof["phase"] != "prevote" or proof["proposal"] != proposal
            or not first <= proof["round"] <= last):
        raise LedgerError("prevote quorum does not match the required proposal and round")
'''
SIGN_BOUNDARY = '''
    packet = self.rules.vote_packet(self.validator, number, phase, proposal)
'''


def _same_ast(nodes, template):
    reference = ast.parse(dedent(template)).body
    return [ast.dump(node) for node in nodes] == [ast.dump(node) for node in reference]


def _unique(statements, kind, name):
    matches = [node for node in statements if isinstance(node, kind) and node.name == name]
    if len(matches) != 1:
        raise ValueError(f"expected one source declaration of {name}")
    return matches[0]


def normalize(source):
    """Check the exact proof rule, lock dispatch and location before signing."""
    signer = _unique(ast.parse(source).body, ast.ClassDef, "_Signer")
    vote = _unique(signer.body, ast.FunctionDef, "vote")
    helper = _unique(signer.body, ast.FunctionDef, "_require_prevote_proof")
    scopes = [node for node in vote.body if isinstance(node, ast.With)]
    if len(scopes) != 1 or not _same_ast(helper.body, PROOF_CHECK):
        raise ValueError("source exceeds the supported lock fragment")
    nodes = scopes[0].body
    locks = [index for index, node in enumerate(nodes) if _same_ast([node], LOCK_SELECT)]
    if len(locks) != 1 or not _same_ast(nodes[locks[0] + 1:locks[0] + 3], LOCK_BRANCH + SIGN_BOUNDARY):
        raise ValueError("lock decision exceeds the supported comparison and phase grammar")
    # For integer p and n, p <= n - 1 iff p < n, even when n is zero.
    return ["same-round-prevote-proof", "no-lock-or-same-value",
            "lock-round<=proof-round<vote-round"]


def source_inputs():
    sources = {}
    for name, expected in PINS.items():
        raw = (ROOT / name).read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"source pin differs for {name}")
        sources[name] = raw
    return sources


def _orders(width):
    for ranks in product(range(width), repeat=width):
        if set(ranks) == set(range(max(ranks) + 1)):
            yield ranks


def _cases():
    for phase, locked, proof_phase in product(("prevote", "precommit"), (False, True),
                                             (None, "prevote", "precommit")):
        lock_values = (False, True) if locked else (None,)
        proof_values = (False, True) if proof_phase is not None else (None,)
        for same_lock, same_proof in product(lock_values, proof_values):
            for ranks in _orders(1 + locked + (proof_phase is not None)):
                yield [phase, same_lock, proof_phase, same_proof, *ranks]


def normalized_decision(case):
    phase, same_lock, proof_phase, same_proof, vote_round, *ranks = case
    proof_matches = proof_phase == "prevote" and same_proof
    if phase == "precommit":
        return bool(proof_matches and ranks[-1] == vote_round)
    if same_lock is None or same_lock:
        return True
    return bool(proof_matches and ranks[0] <= ranks[-1] < vote_round)


def construct():
    inputs = source_inputs()
    rules = normalize(inputs[SIGNER])
    return {"schema": SCHEMA, "source_sha256": dict(PINS), "rules": rules,
            "classes": [{"case": case, "allowed": normalized_decision(case)} for case in _cases()]}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(construct(), stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
