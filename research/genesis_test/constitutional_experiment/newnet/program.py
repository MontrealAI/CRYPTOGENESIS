"""Native multi-asset qualification on an isolated, funded, valueless TEST ledger.

The caller supplies a submission boundary. No signing material, origin creation,
host management, network discovery or live transaction retry takes place here.
"""
from hashlib import sha256

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError, PQ_ONLY_LAUNCH_PROFILE
from sovereign_compute import assets, native, native_sdk


def compute_config():
    """Strict v4 baseline. EVM fork admission remains a separate governed action."""
    return {"base_fee": 3, "batch": {"actions": 4, "bytes": 262144, "collect_ms": 0,
                                    "fuel": 250000},
            "compile_byte_fee": 1, "fuel_price": 1, "omega_assets": "omega-assets-v1",
            "profile": "sovereign-native-compute-valueless-v4",
            "storage": {"pages": 80, "reserved_bytes": 7962624}}


def _require(condition, why):
    if not condition:
        raise LedgerError(why)


def _supply(ledger):
    state = ledger.state
    return sum(a["balance"] for a in state["accounts"].values()) + native.locked_supply(state)


def _receipt(ledger, body, submitted, expected, height):
    _require(ledger.height == height, "ambiguous submission height, reconcile before continuing")
    rows = [(key, value) for key, value in ledger.state["compute"]["receipts"].items()
            if value["height"] == height]
    _require(len(rows) == 1, "expected one application receipt at the certified height")
    key, row = rows[0]
    if isinstance(submitted, dict) and "signatures" in submitted:
        _require(submitted["body"] == body and sha256(canonical(submitted)).hexdigest() == key,
                 "native application receipt differs from submitted envelope")
    proof = native_sdk.record_proof(ledger, "receipts", key)
    root = ledger.state_commitment()
    verified = native_sdk.verify_record_proof(proof, root, "receipts", key)
    _require(verified == row == expected and row["status"] == "committed",
             "certified execution differs from the preflight")
    return {"id": key, "block": ledger.tip, "state_root": root, **row}


def _balances(ledger, contract, actor, recipient):
    answer = {}
    for asset, kind, amount, transferred in ((1, "lot", 1000, 37), (2, "unique", 1, 1)):
        sender, receiver = (assets.inspect(ledger, contract, asset, name)
                            for name in (actor, recipient))
        for row, expected in ((sender, amount - transferred), (receiver, transferred)):
            _require(row["kind"] == kind and row["balance"] == str(expected)
                     and row["issued"] == row["live"] == row["cap"] == str(amount),
                     "certified token distribution differs from requested action")
        answer[kind] = {"issued": amount, "actor": int(sender["balance"]),
                        "recipient": int(receiver["balance"])}
    return answer


def journey(ledger, actor, recipient, submit, *, contract=1):
    """Commit seven individual, one-height native intents via submit(body).

    Use only on a separate experimental TEST ledger reserved for qualification.
    Any failure stops the run. A partial run must be reconciled before resuming.
    """
    genesis = ledger.genesis
    _require(genesis.get("launch_profile") == PQ_ONLY_LAUNCH_PROFILE
             and genesis.get("native_asset") == {"symbol": "TEST", "decimals": 9}
             and "financial_authority" not in genesis
             and genesis.get("native_compute") == compute_config(),
             "requires the strict valueless dual-PQ TEST profile")
    state = ledger.state
    _require(actor != recipient and {actor, recipient} <= set(state["accounts"]),
             "two distinct enrolled TEST accounts required")
    _require(str(contract) not in state["compute"]["contracts"],
             "existing deployment, reconcile its history instead of retrying")
    supply = _supply(ledger)
    _require(supply == 10**18, "incorrect TEST atom supply")
    receipts = []
    steps = (("deploy", None, None, None),
             ("define", 1, 1, 1000), ("mint", 1, actor, 1000), ("transfer", 1, recipient, 37),
             ("define", 2, 2, 1), ("mint", 2, actor, 1), ("transfer", 2, recipient, 1))
    for operation, asset, other, amount in steps:
        proposal = assets.prepare(ledger, actor, operation, contract, asset=asset,
                                  other=other, amount=amount)
        payload = native_sdk.read_proposal(ledger, actor, proposal)
        body = ledger.transaction("compute", actor, payload, valid_for=1)
        expected = native_sdk.simulate(ledger, body)["execution"]
        _require(expected["status"] == "committed", "preflight refused the action")
        height = ledger.height + 1
        result = submit(body)
        record = _receipt(ledger, body, result, expected, height)
        _require(_supply(ledger) == supply, "TEST supply diverged")
        receipts.append({"operation": operation, "asset": asset, **record})
    balances = _balances(ledger, contract, actor, recipient)
    # Negative checks are simulation only. No signing or fee-bearing failures.
    root = ledger.state_commitment()
    for operation, asset, other, amount in (("mint", 2, actor, 1), ("transfer", 1, recipient, 964)):
        try:
            assets.prepare(ledger, actor, operation, contract, asset=asset, other=other, amount=amount)
        except LedgerError as exc:
            if "collection declined this operation" not in str(exc):
                raise
        else:
            raise LedgerError("unexpected acceptance in refusal simulation")
    _require(root == ledger.state_commitment(), "preflight changed certified state")
    return {"chain_id": ledger.chain_id, "contract": contract, "code": assets.CODE,
            "runtime": "native-wasm", "receipts": receipts, "balances": balances,
            "fees_atoms": sum(r["fee"] for r in receipts), "supply_atoms": str(supply),
            "refused_simulations": ["second-unique-issuance", "overdrawn-transfer"]}
