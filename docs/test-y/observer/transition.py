"""Measure TEST-Y predecessor admission using the original native runtime.

This is a negative conformance test. It has no positive authorization path.
The caller must first verify every certificate, checkpoint and state change.
"""
from hashlib import sha256
from pathlib import Path

from cryptogenesis import ledger as core
from cryptogenesis.codec import canonical
from newnet import continuity, mandate, node, profile, program

BUILD = "5d68af3fcab59df2734a28a58bd4a30009bde01ec704b14a21930b416e08a048"
LEDGER = "5b6865975113143590a19101a827dabf661e03bad5536a7d4346ae57581d80b6"
SCOPE = ["nominate-test-review", "accept-test-report"]
KIND_ERROR = "outside the visitor payment scope"
COUNT_ERROR = "one external payment per continuation block"


def require(condition):
    if not condition:
        raise ValueError("unexpected predecessor behavior")


def digest(value):
    return sha256(canonical(value)).hexdigest()


def protected(ledger):
    """Everything except the narrow payment delta allowed after block 12."""
    state = ledger.state
    balances = {"builder", "visitor", profile.FEES["collector"], *profile.PAYEES.values()}
    # Derive a separate projection. Never edit accounts or the replayed state.
    rows = {name: {k: v for k, v in row.items()
                   if not (k == "balance" and name in balances or
                           k == "nonce" and name == "visitor")}
            for name, row in state["accounts"].items()}
    return digest({k: rows if k == "accounts" else v for k, v in state.items()
                   if k not in ("fee_fraction", "reward_cursor")})


def refuses(ledger, items, reason):
    """Use the actual public proposal entry point on a disposable copy."""
    trial = ledger.fork(reuse_proposal=False)
    before = node.checkpoint(trial)
    try:
        trial.prepare_block(items)
    except core.LedgerError as exc:
        require(str(exc) == reason and node.checkpoint(trial) == before)
        return
    raise ValueError("unexpected proposal acceptance")


def measure(ledger, invariant, records):
    """Report what the pinned predecessor can admit, never cast or infer a vote."""
    state = ledger.state
    account = state["accounts"]["visitor"]
    instrument = state["founding"]["instrument"]
    require(ledger.height >= 15 and ledger.height > node.END == 12
            and ledger.height == account["nonce"] + node.END
            and len(records) == 1 + 2 * ledger.height
            and protected(ledger) == invariant
            and program._supply(ledger) == 10**18
            and profile.build_pin() == instrument["build"] == BUILD
            and sha256(Path(core.__file__).read_bytes()).hexdigest() == LEDGER
            and instrument["scope"] == SCOPE and instrument["budget_atoms"] == 0
            and instrument["edition"] == mandate.R311 and state["governors"] == {})
    kinds = sorted((set(core._KINDS) | {profile.KIND}) - {"transfer"})
    require(len(kinds) == 37 and continuity.FEE == 9 and continuity.BUDGET == 10000)
    before = node.checkpoint(ledger)
    n = ledger.height + 1
    # The native shape ceiling cannot be reached with the verified H15 balance.
    # Even when the balance is exhausted the structural checks are meaningful.
    require(n <= continuity._MAX_HEIGHT)
    body = ledger.transaction("transfer", "visitor", {"to": "builder", "amount": 1,
                              "fee": continuity.FEE}, valid_for=1)
    control = {"body": body, "proof": {}, "approvals": {},
               "signatures": dict.fromkeys(core.PQ_ONLY_ALGORITHMS, "")}
    require(continuity.check_shape(control, n))
    # No owner signatures are supplied, including on the positive shape control.
    refuses(ledger, [control], "invalid cryptographic signature")
    refuses(ledger, [], COUNT_ERROR)
    refuses(ledger, [control, control], COUNT_ERROR)
    for kind in kinds:
        refuses(ledger, [dict(control, body=dict(body, kind=kind))], KIND_ERROR)
    refuses(ledger, [dict(control, body=dict(body, actor="builder"))], KIND_ERROR)
    other = dict(body["payload"], to="visitor")
    refuses(ledger, [dict(control, body=dict(body, payload=other))],
            "expected a positive funded payment to builder")
    require(node.checkpoint(ledger) == before and digest(ledger.state) == digest(state))
    return {
        "schema": "sovereign.test-y.predecessor.v1", "status": "HOLD",
        "reason": "NO_ADMITTED_TRANSITION", "permissions": [], "freshness": "UNKNOWN",
        "head": before, "genesis_sha256": records[0], "witness_sha256": records[-1],
        "record_digests_sha256": digest(records), "build_sha256": BUILD,
        "generated_ledger_sha256": LEDGER, "protected_since_12_sha256": invariant,
        "state_fields_sha256": {k: digest(v) for k, v in state.items()},
        "supply_atoms": str(program._supply(ledger)),
        "mandate": {"scope": instrument["scope"], "budget_atoms": instrument["budget_atoms"],
                    "edition_commitment": instrument["edition"]},
        "shape_only": {"height": n, "kind": "transfer", "actor": "visitor", "to": "builder",
                       "fee_atoms": continuity.FEE, "nonce": account["nonce"],
                       "unsigned_accepted": False},
        "rejected_kind_tags": kinds, "remaining_balance_atoms": account["balance"],
        "additional_payment_upper_bound": account["balance"] // (1 + continuity.FEE),
    }
