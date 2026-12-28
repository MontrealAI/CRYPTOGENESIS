"""Translate Ethereum call objects for local native wallet review. No keys or network."""
from cryptogenesis.codec import canonical, loads
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS
from cryptogenesis.submission import transaction_id
from . import evm, forks, native_sdk, prague
from .prague_rpc import address, quantity


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prepare(chain, actor, transaction, *, chain_id, max_fee):
    """All trust inputs come from the wallet, never the remote application."""
    require(chain.chain_id == chain_id and "financial_authority" not in chain.genesis,
            "expected the selected TEST chain")
    profile = (chain.compute_config() or {}).get("evm")
    require(profile in (prague.PROFILE, *forks.PROFILES) and
            (forks.active(chain._state) or prague.active_profile(chain._state)) == profile,
            "expected admitted sparse TEST runtime")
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
    require(0 < gas <= evm.MAX_GAS, "gas outside admitted limits")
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
    proposal = native_sdk.proposal(chain, actor, action, message)
    require(type(max_fee) is int and 0 <= proposal["payload"]["fee"] <= max_fee,
            "native fee exceeds wallet budget")
    body = chain.transaction("compute", actor, proposal["payload"], valid_for=1)
    return proposal, body


def review(app, actor, transaction, *, chain_id, max_fee):
    proposal, body = prepare(app.history.ledger(), actor, transaction, chain_id=chain_id, max_fee=max_fee)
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
