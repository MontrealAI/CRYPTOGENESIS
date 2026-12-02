"""Explicit, isolated forgery experiment. Never imported by a validator server.

The oracle grants an attacker arbitrary signatures in chosen algorithm families.
This simulates a threat assumption; it is not a cryptanalytic break of OpenSSL.
"""

from __future__ import annotations

import base64
from copy import deepcopy

from .crypto import ALGORITHMS, OpenSSLCrypto
from .ledger import Ledger, LedgerError, block_message, envelope, make_policy, proof_message, tx_message
from .wallet import new_keys, sign_message


class ForgeryOracle:
    def __init__(self, real, compromised):
        self.real, self.compromised = real, frozenset(compromised)

    def validate_public_key(self, algorithm, public_key):
        return self.real.validate_public_key(algorithm, public_key)

    def verify(self, algorithm, public_key, signature, message):
        if ALGORITHMS[algorithm].family in self.compromised:
            return True
        return self.real.verify(algorithm, public_key, signature, message)


def forged_signatures(families):
    return {algorithm: base64.b64encode(b"F" * spec.signature_bytes).decode()
            for algorithm, spec in ALGORITHMS.items() if spec.family in families}


def certify(ledger, transaction, validators, crypto):
    body = ledger.prepare_block([transaction])
    state = ledger.state
    retired = ledger.finality_retired_families(body)
    certificate = {name: sign_message(crypto, keys, block_message(body),
                                      retired=retired, policy=state["validators"][name])
                   for name, keys in list(validators.items())[:3]}
    block = {"body": body, "certificate": certificate}
    ledger.commit(block)
    return block


def run_forgery_lab(genesis, wallets, crypto=None):
    crypto = crypto or OpenSSLCrypto()
    validators = {name: wallets[name] for name in genesis["validators"]}
    cases = []

    def record(name, operation, should_accept=False):
        try:
            operation()
            accepted = True
        except LedgerError:
            accepted = False
        cases.append({"name": name, "expected": "accept" if should_accept else "reject",
                      "observed": "accept" if accepted else "reject", "passed": accepted == should_accept})

    for family in ("elliptic-curve", "lattice", "hash-based"):
        chain = Ledger(genesis, crypto=ForgeryOracle(crypto, [family]))
        body = chain.transaction("transfer", "alice", {"to": "bob", "amount": 1})
        attack = envelope(body, forged_signatures([family]))
        record(f"single_family_forgery_{family}_rejected", lambda c=chain, t=attack: c.prepare_block([t]))
        governance = chain.transaction("retire_family", "governance", {"family": "hash-based"})
        attack = envelope(governance, approvals={name: forged_signatures([family]) for name in list(validators)[:3]})
        record(f"single_family_governance_forgery_{family}_rejected", lambda c=chain, t=attack: c.prepare_block([t]))
        legitimate = envelope(body, sign_message(crypto, wallets["alice"], tx_message(body)))
        proposal = chain.prepare_block([legitimate])
        record(f"single_family_validator_forgery_{family}_rejected", lambda c=chain, p=proposal, f=family: c.commit(
            {"body": p, "certificate": {name: forged_signatures([f]) for name in list(validators)[:3]}}))

    # Negative control: two broken active families exhaust a default 2-of-3 policy.
    exhausted = Ledger(genesis, crypto=ForgeryOracle(crypto, ["elliptic-curve", "lattice"]))
    body = exhausted.transaction("transfer", "alice", {"to": "bob", "amount": 1})
    attack = envelope(body, forged_signatures(["elliptic-curve", "lattice"]))
    record("two_active_family_breaks_can_authorize_theft_negative_control",
           lambda: certify(exhausted, attack, validators, crypto), should_accept=True)

    chain = Ledger(genesis, crypto=ForgeryOracle(crypto, ["elliptic-curve"]))
    body = chain.transaction("retire_family", "governance", {"family": "elliptic-curve"})
    healthy = ("elliptic-curve",)
    retirement = envelope(body, approvals={name: sign_message(crypto, keys, tx_message(body), retired=healthy)
                                           for name, keys in list(validators.items())[:3]})
    record("healthy_credentials_authorize_family_retirement",
           lambda: certify(chain, retirement, validators, crypto), should_accept=True)
    replacement = new_keys(crypto, ("ml-dsa-65", "slh-dsa-sha2-128f"))
    body = chain.transaction("rotate", "alice", {"policy": make_policy(replacement.values(), version=2)})
    rotation = envelope(body, sign_message(crypto, wallets["alice"], tx_message(body), retired=healthy),
                        sign_message(crypto, replacement, proof_message(body)))
    substituted = deepcopy(rotation)
    substituted["body"]["payload"]["policy"]["keys"]["ml-dsa-65"] = wallets["bob"]["ml-dsa-65"].public_key
    record("substituted_recovery_key_rejected", lambda: chain.prepare_block([substituted]))
    record("owner_rotates_with_surviving_keys", lambda: certify(chain, rotation, validators, crypto), should_accept=True)
    record("rotation_replay_rejected", lambda: chain.prepare_block([rotation]))
    body = chain.transaction("transfer", "alice", {"to": "bob", "amount": 1})
    stale = envelope(body, sign_message(crypto, wallets["alice"], tx_message(body), retired=healthy))
    record("old_keys_rejected_after_rotation", lambda: chain.prepare_block([stale]))
    missing = envelope(body, sign_message(crypto, {"ml-dsa-65": replacement["ml-dsa-65"]}, tx_message(body)))
    record("missing_surviving_key_stops_authorization", lambda: chain.prepare_block([missing]))
    chain.crypto = ForgeryOracle(crypto, ["elliptic-curve", "lattice"])
    # Retired keys do not occur in the rotated policy; one active forged family remains.
    active_attack = envelope(body, forged_signatures(["lattice"]))
    record("retirement_restores_two_active_family_forgery_requirement",
           lambda: chain.prepare_block([active_attack]))
    chain.crypto = ForgeryOracle(crypto, ["lattice", "hash-based"])
    attack = envelope(body, forged_signatures(["lattice", "hash-based"]))
    record("both_remaining_families_broken_negative_control", lambda: chain.prepare_block([attack]), should_accept=True)
    return {"experiment": "isolated-total-family-forgery-oracle", "cases": cases,
            "passed": sum(case["passed"] for case in cases), "total": len(cases),
            "all_passed": all(case["passed"] for case in cases),
            "scope": "Injected signature-family forgery assumptions; no real cryptographic break or deployed attack."}
