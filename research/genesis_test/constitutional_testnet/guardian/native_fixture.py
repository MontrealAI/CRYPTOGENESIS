"""One disposable native TEST payment. No operational inputs or signing endpoint."""
from copy import deepcopy
from pathlib import Path
import re
import secrets

from cryptogenesis import archive, crypto, history, ledger, wallet

WITNESSES = ("w1", "w2", "w3")
VALIDATORS = ("v1", "v2", "v3", "v4")
OPENING = {"alice": 6000, "bob": 4000}
ASSET = {"symbol": "TEST", "decimals": 0}
NAME = "Disposable guardian TEST "
AGE = 120


def _require(ok):
    if not ok:
        raise ValueError("disposable native fixture mismatch")


def _anchor(chain):
    return dict(chain_id=chain.chain_id, height=chain.height, block_id=chain.tip,
                state_root=chain.state_commitment())


def _validate(policy, anchor):
    _require(type(anchor) is dict and set(anchor) == {"chain_id", "height", "block_id", "state_root"})
    _require(type(anchor["height"]) is int and anchor["height"] == 1)
    _require(policy["chain_id"] == anchor["chain_id"] and policy["version"] == 1
             and policy["minimum_height"] == 1 and policy["witness_threshold"] == 2
             and policy["maximum_age_seconds"] == AGE and set(policy["witnesses"]) == set(WITNESSES))
    history.require_dual_family_witnesses(policy)


def statement(policy, anchor, issued, expiry):
    """Reconstruct the fixed head only. Verify the archive and pin the policy separately."""
    _validate(policy, anchor)
    pin = history.policy_digest(policy)
    result = dict(anchor, schema=history.STATEMENT, policy_digest=pin,
                  policy_version=policy["version"], issued_at=issued, valid_until=expiry)
    history.validate_statement(result, policy, pin, at_unix=issued, minimum_height=1)
    return result


def verify(path: Path, policy, anchor):
    """Replay the original signed block and check distinct ledger and witness credentials."""
    backend = crypto.OpenSSLCrypto()
    witness_keys = history.validate_policy(policy, history.policy_digest(policy), backend)
    _validate(policy, anchor)
    expected = None

    def inspect(chain, block):
        nonlocal expected
        _require(chain.quorum == 3)
        history._check_no_role_overlap(chain.state, witness_keys)
        if block is None:
            genesis = chain.genesis
            _require(re.fullmatch(re.escape(NAME) + "[a-f0-9]{32}", genesis["name"]))
            accounts, validators = genesis["accounts"], genesis["validators"]
            _require(set(validators) == set(VALIDATORS))
            _require({n: row["balance"] for n, row in accounts.items()} == OPENING)
            _require(genesis == ledger.make_genesis(accounts, validators, genesis["name"],
                                                   pq_only=True, native_asset=ASSET))
            for role in [*validators.values(), *(r["policy"] for r in accounts.values())]:
                _require(role["threshold"] == 2 and set(role["keys"]) == set(ledger.PQ_ONLY_ALGORITHMS))
            expected = chain.transaction("transfer", "alice", {"to": "bob", "amount": 7})
        else:
            _require(chain.height == 1 and set(block["certificate"]) == set(VALIDATORS[:3]))
            transactions = block["body"]["transactions"]
            _require(len(transactions) == 1 and transactions[0]["body"] == expected)

    chain = archive.verify_archive(path, expected_chain_id=anchor["chain_id"],
                                   expected_tip=anchor["block_id"], crypto=backend,
                                   observe_state=inspect)
    _require(_anchor(chain) == anchor)
    accounts = chain.state["accounts"]
    _require({n: (row["balance"], row["nonce"]) for n, row in accounts.items()}
             == {"alice": (5993, 1), "bob": (4007, 0)})
    _require(sum(row["balance"] for row in accounts.values()) == 10000)


def create(path: Path, public_witnesses: dict):
    """Create disposable validators and accounts. Accept only public witness policies."""
    backend = crypto.OpenSSLCrypto()
    keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
            for name in (*OPENING, *VALIDATORS)}
    accounts = {name: dict(balance=value, policy=ledger.make_policy(keys[name].values()))
                for name, value in OPENING.items()}
    validators = {name: ledger.make_policy(keys[name].values()) for name in VALIDATORS}
    genesis = ledger.make_genesis(accounts, validators, NAME + secrets.token_hex(16),
                                  pq_only=True, native_asset=ASSET)
    chain = ledger.Ledger(genesis, crypto=backend)
    intent = chain.transaction("transfer", "alice", {"to": "bob", "amount": 7})
    sig = wallet.sign_message(backend, keys["alice"], ledger.tx_message(intent))
    body = chain.prepare_block([ledger.envelope(intent, sig)])
    block = dict(body=body, certificate={
        n: wallet.sign_message(backend, keys[n], ledger.block_message(body)) for n in VALIDATORS[:3]})
    chain.commit(block)
    anchor = _anchor(chain)
    policy = dict(schema=history.POLICY, chain_id=chain.chain_id, version=1,
                  witness_threshold=2, minimum_height=1, maximum_age_seconds=AGE,
                  witnesses=deepcopy(public_witnesses))
    _validate(policy, anchor)
    witness_keys = history.validate_policy(policy, history.policy_digest(policy), backend)
    history._check_no_role_overlap(chain.state, witness_keys)
    archive.write_archive(path, genesis, [block], crypto=backend)
    verify(path, policy, anchor)
    return policy, anchor
