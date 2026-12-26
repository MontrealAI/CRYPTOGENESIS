"""Explicit, valueless, disposable v8.8.8 authority enrollment.

This instrument fixes a rehearsal scope, never an adoption or deployment.
The complete descriptor and role policies enter the native genesis digest.
"""
from .ledger import LedgerError, _object
from .sov_constitution import ALLOCATION_BPS

NAME = "SOVEREIGN Omega v8.8.8 Constitutional TESTnet - disposable rehearsal"
REGISTER = "def740e24e9a6b931e27adee577171ef89b075af8cf63b48bf9889b5e370fe81"
FIELDS = frozenset({
    "protocol", "name", "accounts", "validators", "governors", "validator_membership",
    "launch_profile", "round_protocol", "retirement_rule", "native_asset", "native_fees",
    "validator_economics", "founder_authority", "constitutional_test",
})


def instrument():
    return {"schema": "sovereign.constitutional-test.rehearsal.v888.1",
            "parity_register_sha256": REGISTER, "scope": "isolated-valueless-test"}


def check(genesis):
    from . import reserve_mandates

    _object(genesis, FIELDS, "isolated constitutional TEST")
    entry = _object(genesis["founder_authority"], label="TEST authority")
    if (genesis["constitutional_test"] != instrument() or genesis["name"] != NAME
            or genesis["native_asset"] != {"symbol": "TEST", "decimals": 9}
            or entry.get("schema") != reserve_mandates.SCHEMA
            or entry.get("allocation_accounts") != {role: role for role, _ in ALLOCATION_BPS}
            or len(_object(genesis["validators"])) != 4 or len(_object(genesis["governors"])) != 4):
        raise LedgerError("invalid constitutional TEST rehearsal")
