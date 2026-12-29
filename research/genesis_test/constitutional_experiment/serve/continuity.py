"""Read-only native verification for the isolated visitor payment experiment.

The caller supplies a trusted Genesis digest. Archive replay validates every
certificate and witness checkpoint in order. A pinned prefix does not establish
freshness or rule out another later checkpoint. Use the last trusted head when
recovering. Keys, consensus votes and publication are outside this module.
"""
from pathlib import Path
import re

from cryptogenesis.codec import canonical, loads, MAX_BYTES
from cryptogenesis.ledger import Ledger, LedgerError, PQ_ONLY_ALGORITHMS
from sovereign_compute import assets, evm, forks
from newnet import mandate, node, osaka, profile, program


BUDGET = 10_000
FEE = 9
_MAX_HEIGHT = node.END + BUDGET // (FEE + 1)


def _require(ok, message):
    if not ok:
        raise LedgerError(message)


def payment_id(item):
    """Index exact signed envelopes, including both signatures."""
    return profile.sha(canonical(item))


def _read(path, pin=None):
    _require(path.is_file() and not path.is_symlink(), "missing detached record")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if pin is not None:
        _require(profile.sha(raw) == pin, "incorrect TEST origin pin")
    obj = loads(raw)
    _require(type(obj) is dict and raw == canonical(obj), "noncanonical detached record")
    return obj


def check_shape(item, height):
    """Check the post-qualification envelope at its proposed block height.

    This performs no signature or ledger operations. The native execution
    boundary must additionally check the chain, authority, balance and nonce.
    """
    _require(type(height) is int and node.END < height <= _MAX_HEIGHT,
             "not a qualified payment height")
    _require(type(item) is dict and set(item) == {"body", "signatures", "proof", "approvals"}
             and item["proof"] == {} and item["approvals"] == {}
             and type(item["signatures"]) is dict
             and set(item["signatures"]) == set(PQ_ONLY_ALGORITHMS), "expected a native owner payment")
    body = item["body"]
    _require(type(body) is dict and set(body) == {
        "protocol", "chain_id", "kind", "actor", "nonce", "policy_version", "valid_until", "payload"}
        and type(body["protocol"]) is int and body["protocol"] == 1
        and type(body["chain_id"]) is str and re.fullmatch("[0-9a-f]{96}:[0-9a-f]{96}", body["chain_id"])
        and body["kind"] == "transfer" and body["actor"] == "visitor"
        and type(body["nonce"]) is int and body["nonce"] == height - node.END - 1
        and type(body["policy_version"]) is int and body["policy_version"] == 1
        and type(body["valid_until"]) is int and body["valid_until"] == height,
        "outside the visitor payment scope")
    payload = body["payload"]
    _require(type(payload) is dict and set(payload) == {"to", "amount", "fee"}
             and payload["to"] == "builder" and type(payload["fee"]) is int and payload["fee"] == FEE
             and type(payload["amount"]) is int and 0 < payload["amount"] <= BUDGET - FEE,
             "expected a positive funded payment to builder")
    return True


def _payment(ledger, item):
    """Construct the sole permitted payment from the certified predecessor."""
    _require(profile.selected(ledger.genesis), "not the TEST payment profile")
    check_shape(item, ledger.height + 1)
    body = item["body"]
    amount = body["payload"]["amount"]
    account = ledger.state["accounts"]["visitor"]
    _require(account["nonce"] == ledger.height - node.END
             and amount + FEE <= account["balance"] <= BUDGET, "outside funded visitor budget")
    expected = ledger.transaction("transfer", "visitor", {"to": "builder", "amount": amount,
                                                        "fee": FEE}, valid_for=1)
    _require(canonical(body) == canonical(expected), "outside the current one-block payment scope")
    return ledger.prepare_block([item])


def check_payment(ledger, item):
    """Validate one pending intent on a scratch ledger. Never advance the caller."""
    return _payment(ledger.fork(reuse_proposal=False), item)


def _opening_body(ledger):
    """Reconstruct the exact #425 sequence before any visitor operation."""
    height = ledger.height + 1
    state = ledger.state
    if height == 1:
        act = mandate.action(state["founding"], "record", subject=profile.build_pin())
        return profile.body_for(ledger, act)
    if height <= 3:
        sender, to, amount = (("founder", "builder", 1_000_000),
                              ("builder", "visitor", BUDGET))[height - 2]
        return ledger.transaction("transfer", sender, {"to": to, "amount": amount}, valid_for=1)
    accounts = state["accounts"]
    if height in (4, 5):
        init, runtime = osaka._register(evm.native_address(accounts["builder"]["compute_id"]))
        inputs = {"value": 0, "gas": 100_000, "runtime": forks.OSAKA}
        if height == 4:
            action = "evm_create"
            inputs.update(data=init)
        else:
            action = "evm_call"
            deployed = state["compute"]["evm"]
            _require(len(deployed) == 1, "expected the newly installed register")
            address = next(iter(deployed))
            _require(deployed[address]["code"] == runtime, "unexpected register code")
            inputs.update(to=address, code=evm.code_commitment(runtime), data=f"{888:064x}")
    elif height == 6:
        action, inputs = "deploy", {"contract": 1, "module": assets.module()}
    else:
        action = "invoke"
        builder, visitor = (accounts[k]["compute_id"] for k in ("builder", "visitor"))
        operation, args = (("define", [1, 1, 1000]), ("mint", [1, builder, 1000]),
                           ("transfer", [1, visitor, 37]), ("define", [2, 2, 1]),
                           ("mint", [2, builder, 1]), ("transfer", [2, visitor, 1]))[height - 7]
        inputs = {"contract": 1, "code": assets.CODE, "epoch": 1, "value": 0,
                  "dependencies": {}, "call": {"operation": assets.OPERATIONS[operation],
                                              "args": args, "fuel": assets.FUEL}}
    return ledger.transaction("compute", "builder", {"action": action, "input": inputs}, valid_for=1)


def verify_block(ledger, block):
    """Check scope, execution and finality on a fork. Witness proof still required."""
    _require(profile.selected(ledger.genesis) and type(block) is dict
             and type(block.get("body")) is dict, "expected a certified TEST block")
    body = block["body"]
    items = body.get("transactions")
    _require(type(items) is list and len(items) == 1 and type(items[0]) is dict,
             "one transaction is required per certified height")
    item = items[0]
    trial = ledger.fork(reuse_proposal=False)
    if ledger.height >= node.END:
        _require(canonical(_payment(trial, item)) == canonical(body), "unexpected payment proposal")
    else:
        _require(canonical(item.get("body")) == canonical(_opening_body(trial)),
                 "different TEST qualification sequence")
    receipt = trial.commit(block)
    _require(trial.state_commitment() == receipt["state_root"] and program._supply(trial) == 10**18,
             "certified root or TEST conservation mismatch")
    state = trial.state
    if 4 <= trial.height <= node.END:
        row = state["compute"]["receipts"].get(payment_id(item))
        _require(row and row["height"] == trial.height and row["status"] == "committed",
                 "missing successful application receipt")
        if trial.height in (4, 5):
            _require(row["evm"]["outcome"] == "success" and (
                trial.height == 4 or row["evm"]["output"] == f"{888:064x}"), "unexpected EVM result")
    if trial.height == node.END:
        account = state["accounts"]["visitor"]
        _require(account["nonce"] == 0 and account["balance"] == BUDGET
                 and state["governors"] == {} and state["founding"]["mode"] == "founding"
                 and state["founding"]["last"]["governor_votes"] == 0, "wrong TEST opening state")
        program._balances(trial, 1, "builder", "visitor")
    if trial.height > node.END:
        old, new = ledger.state["accounts"], state["accounts"]
        amount = item["body"]["payload"]["amount"]
        _require(new["visitor"]["nonce"] == trial.height - node.END
                 and old["visitor"]["balance"] - new["visitor"]["balance"] == amount + FEE
                 and new["builder"]["balance"] - old["builder"]["balance"] == amount,
                 "payment reconciliation failed")
    return trial


def verify_next(ledger, block, witness):
    """Return a new witnessed ledger. On failure the predecessor remains intact."""
    successor = verify_block(ledger, block)
    _require(type(witness) is dict and canonical(witness.get("claim")) == canonical(node.checkpoint(successor)),
             "detached witness claim differs")
    node.verify_checkpoint(successor, witness)
    return successor


def replay(directory: Path, genesis_sha256, *, until=None) -> Ledger:
    """Replay complete public records, optionally stopping at a specified prefix.

    With no explicit prefix, refuse gaps, orphaned records and incomplete
    qualification. No private files, inferred trust pins or cached receipts.
    """
    _require(type(genesis_sha256) is str and re.fullmatch("[0-9a-f]{64}", genesis_sha256),
             "expected a trusted Genesis SHA-256")
    g = _read(directory / "genesis.json", genesis_sha256)
    _require(profile.selected(g), "different origin profile")
    if until is None:
        heights = [int(m[1]) for p in directory.iterdir()
                   if (m := re.fullmatch(r"(?:block|witness)-([1-9][0-9]*)", p.name))]
        until = max(heights, default=0)
        _require(until >= node.END, "incomplete TEST qualification sequence")
    _require(type(until) is int and 0 <= until <= _MAX_HEIGHT, "invalid TEST prefix length")
    ledger = Ledger(g)
    for height in range(1, until + 1):
        ledger = verify_next(ledger, _read(directory / f"block-{height}"),
                             _read(directory / f"witness-{height}"))
    return ledger
