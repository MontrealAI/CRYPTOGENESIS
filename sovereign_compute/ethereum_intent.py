"""Translate Ethereum call objects for local native wallet review. No keys or network."""
from cryptogenesis.codec import canonical, loads
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from cryptogenesis.submission import transaction_id
from . import (evm, forks, native_sdk, prague, prague_resources, prague_temporal_intent,
               prague_state_intent, capacity_v6_intent, capacity_v7_renewal)
from .prague_rpc import address, quantity


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prepare(chain, actor, transaction, *, chain_id, max_fee, resource_reservation=None):
    """All trust inputs come from the wallet, never the remote application."""
    require(chain.chain_id == chain_id and "financial_authority" not in chain.genesis,
            "expected the selected TEST chain")
    config = chain.compute_config() or {}
    profile = config.get("evm")
    capacity = profile == capacity_v6_intent.PROFILE
    if capacity:
        require(capacity_v6_intent.active(chain._state) or capacity_v7_renewal.active(chain._state),
                "expected exact authenticated capacity profile")
        capacity_v6_intent.verify_reservation(config["capacity_v6"])
        require(type(resource_reservation) is dict, "wallet must explicitly choose a native resource reservation")
    else:
        require(resource_reservation is None, "resource reservations require the active native capacity profile")
        active = (forks.active(chain._state) == profile or prague.active_profile(chain._state) == profile
                  or (profile == prague_resources.PROFILE and prague_resources.active(chain._state))
                  or (profile == prague_temporal_intent.PROFILE and prague_temporal_intent.active(chain._state))
                  or (profile == prague_state_intent.PROFILE and prague_state_intent.active(chain._state)))
        require(profile in (prague.PROFILE,*forks.PROFILES,prague_resources.PROFILE,
                            prague_temporal_intent.PROFILE,prague_state_intent.PROFILE) and active,
                "expected admitted governed TEST runtime")
    require(type(transaction) is dict and set(transaction) <= {
        "from", "to", "data", "input", "value", "gas", "nonce", "chainId", "gasPrice", "type"
    }, "unsupported transaction fields")
    require({"from", "gas", "nonce"} <= transaction.keys(), "supply sender, gas and nonce")
    require("data" in transaction or "input" in transaction, "missing calldata")
    if "data" in transaction and "input" in transaction:
        require(transaction["data"] == transaction["input"], "different calldata fields")
    account = chain._state["accounts"][actor]
    require(address(transaction["from"]) == evm.native_address(account["compute_id"]), "different sender")
    require(quantity(transaction["nonce"]) == account["nonce"], "stale native nonce")
    if "chainId" in transaction:
        require(quantity(transaction["chainId"]) == int(chain_id[:16], 16), "different projected chain")
    require(quantity(transaction.get("gasPrice", "0x0")) == 0 and quantity(transaction.get("type", "0x0")) == 0,
            "no Ethereum fee market or typed envelope")
    gas = quantity(transaction["gas"])
    creation = transaction.get("to") is None
    maximum = (config["capacity_v6"]["policy"]["tx"]["gas"] if capacity else
               prague_resources.MAX_CREATE_GAS if creation and profile in
               (prague_resources.PROFILE,prague_temporal_intent.PROFILE,prague_state_intent.PROFILE)
               else evm.MAX_GAS)
    require(0 < gas <= maximum, "gas outside authenticated admitted limits")
    if capacity:
        from . import capacity_policy_v6
        require(capacity_policy_v6.vector(resource_reservation)["gas"] == gas,
                "wallet's explicit signed resource vector must include the exact message gas")
    data = transaction.get("data", transaction.get("input"))
    require(type(data) is str and data.startswith("0x"), "invalid calldata")
    data = evm.hex_bytes(data[2:].lower(), evm.MAX_INPUT, label="calldata").hex()
    message = {"data": data, "gas": gas, "value": quantity(transaction.get("value", "0x0"))}
    action = "evm_create"
    if transaction.get("to") is not None:
        action = "evm_call"
        to = address(transaction["to"])
        record = chain._state["compute"]["evm"].get(to)
        require(record and record["code"], "destination has no admitted code")
        message.update(to=to, code=evm.code_commitment(record["code"]))
    else:
        require(data, "empty creation code")
    if capacity:
        from copy import deepcopy
        message["reservation"] = deepcopy(resource_reservation)
    proposal = native_sdk.proposal(chain, actor, action, message)
    require(type(max_fee) is int and 0 <= proposal["payload"]["fee"] <= max_fee,
            "native fee exceeds wallet budget")
    body = chain.transaction("compute", actor, proposal["payload"], valid_for=1)
    return proposal, body


def review(app, actor, transaction, *, chain_id, max_fee, resource_reservation=None):
    proposal, body = prepare(app.history.ledger(), actor, transaction, chain_id=chain_id, max_fee=max_fee,
                             resource_reservation=resource_reservation)
    draft = app.prepare_compute({"account": actor, "proposal": canonical(proposal).decode("ascii")})
    require(loads(draft["request"])["transaction"] == body, "wallet request changed during review")
    return draft, body


def submit(app, body, assembly):
    """Submit only an already approved wallet assembly. Admission alone is not settlement."""
    packet = loads(assembly["envelope"])
    require(packet["body"] == body and set(packet["signatures"]) == set(PQ_ONLY_ALGORITHMS),
            "different transaction or authority")
    chain = app.history.ledger()
    require(body == chain.transaction("compute", body["actor"], body["payload"], valid_for=1),
            "stale wallet approval")
    identifier = transaction_id(packet)
    require(identifier == assembly["id"], "different signed transaction")
    result = app.submit({"envelope": assembly["envelope"]})
    require(result["id"] == identifier and result["gateway_report"] == "queued", "verify admission by ID")
    return identifier
