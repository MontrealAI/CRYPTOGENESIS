"""Deterministic multi-family authorization and certified ledger transitions.

This module verifies quorum certificates. It does not implement a Byzantine
leader-election, gossip, or view-change protocol. Genesis is a trust anchor.
"""

from __future__ import annotations

from copy import deepcopy
import re
from collections.abc import Iterable, Mapping
from typing import Any

from .codec import CodecError, MAX_BYTES, MAX_INT, canonical, digest
from .crypto import ALGORITHMS, KeyPair, OpenSSLCrypto

PROTOCOL = 1
SURVIVORS_RULE = "survivors-v1"
QUORUM = 3
VALIDATORS = 4
MAX_ACCOUNTS = 1024
MAX_TRANSACTIONS = 64
# Leave enough room for four maximum-sized registered signature bundles and
# framing. Otherwise validators could lock a near-limit proposal for which no
# serialized certificate can fit in the accepted block envelope.
MAX_BLOCK_BODY_BYTES = MAX_BYTES - 192 * 1024
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}\Z")
_TX_FIELDS = {"protocol", "chain_id", "kind", "actor", "nonce", "policy_version", "valid_until", "payload"}
_BLOCK_FIELDS = {"protocol", "chain_id", "height", "parent_hash", "epoch", "transactions", "state_root"}
_GOVERNANCE = {"retire_family", "rotate_validator"}
_KINDS = {"transfer", "register", "rotate", "set_recovery", "recover", "clear_recovery"} | _GOVERNANCE


class LedgerError(ValueError):
    """A protocol object or transition is invalid; no state was committed."""


def _object(value: Any, fields: set[str] | None = None, label: str = "object") -> dict:
    if type(value) is not dict:
        raise LedgerError(f"{label} must be an object")
    if fields is not None and set(value) != fields:
        raise LedgerError(f"{label} has missing or unexpected fields")
    return value


def _integer(value: Any, minimum: int = 0, maximum: int = MAX_INT, label: str = "integer") -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise LedgerError(f"invalid {label}")
    return value


def _identifier(value: Any, label: str = "identifier") -> str:
    if type(value) is not str or not _IDENTIFIER.fullmatch(value):
        raise LedgerError(f"invalid {label}")
    return value


def _wire(value: Any) -> None:
    try:
        canonical(value)
    except CodecError as exc:
        raise LedgerError(str(exc)) from None


def make_policy(keys: Mapping[str, str] | Iterable[KeyPair], version: int = 1, threshold: int = 2) -> dict:
    """Construct a policy. Ledger validation supplies the security checks."""
    if isinstance(keys, Mapping):
        public = dict(keys)
    else:
        public = {}
        for key in keys:
            if key.algorithm in public:
                raise LedgerError("duplicate algorithm in policy constructor")
            public[key.algorithm] = key.public_key
    return {"version": version, "threshold": threshold, "keys": public}


def make_genesis(accounts: dict, validators: dict, name: str = "CRYPTOGENESIS research", *,
                 survivor_only_retirement: bool = False) -> dict:
    genesis = {"protocol": PROTOCOL, "name": name, "accounts": accounts, "validators": validators}
    if survivor_only_retirement:
        genesis["retirement_rule"] = SURVIVORS_RULE
    return deepcopy(genesis)


def envelope(body: dict, signatures: dict | None = None, proof: dict | None = None, approvals: dict | None = None) -> dict:
    return deepcopy({"body": body, "signatures": {} if signatures is None else signatures,
                     "proof": {} if proof is None else proof,
                     "approvals": {} if approvals is None else approvals})


def tx_message(body: dict) -> bytes:
    return b"CRYPTOGENESIS/transaction/v1\x00" + canonical(body)


def proof_message(body: dict) -> bytes:
    return b"CRYPTOGENESIS/possession/v1\x00" + canonical(body)


def block_message(body: dict) -> bytes:
    return b"CRYPTOGENESIS/finality/v1\x00" + canonical(body)


def block_id(body: dict) -> str:
    return digest("block", body)


class Ledger:
    """An in-memory deterministic state machine with atomic block acceptance.

    The injected crypto interface exists for testing and alternative reviewed
    implementations; network entry points must instantiate the real backend.
    No private keys are accepted or stored by this class.
    """

    def __init__(self, genesis: dict, crypto: OpenSSLCrypto | None = None):
        self.crypto = crypto if crypto is not None else OpenSSLCrypto()
        _wire(genesis)
        _object(genesis, label="genesis")
        fields = {"protocol", "name", "accounts", "validators"}
        if "retirement_rule" in genesis:
            fields.add("retirement_rule")
            if genesis["retirement_rule"] != SURVIVORS_RULE:
                raise LedgerError("unknown genesis retirement rule")
        _object(genesis, fields, "genesis")
        _integer(genesis["protocol"], PROTOCOL, PROTOCOL, "protocol")
        if type(genesis["name"]) is not str or not 1 <= len(genesis["name"]) <= 128:
            raise LedgerError("invalid genesis name")
        accounts = _object(genesis["accounts"], label="genesis accounts")
        validators = _object(genesis["validators"], label="genesis validators")
        if not 1 <= len(accounts) <= MAX_ACCOUNTS:
            raise LedgerError("invalid genesis account count")
        if len(validators) != VALIDATORS:
            raise LedgerError("genesis requires exactly four validators")
        state = {"accounts": {}, "validators": {}, "retired_families": [], "governance_nonce": 0, "epoch": 0}
        total = 0
        seen_keys: set[str] = set()
        for name, account in accounts.items():
            _identifier(name, "account")
            if name == "governance":
                raise LedgerError("reserved account name")
            _object(account, {"balance", "policy"}, "genesis account")
            balance = _integer(account["balance"], label="balance")
            total += balance
            if total > MAX_INT:
                raise LedgerError("genesis supply exceeds protocol limit")
            self._policy(account["policy"], [], expected_version=1)
            self._unique_genesis_keys(account["policy"], seen_keys)
            state["accounts"][name] = {"balance": balance, "nonce": 0, "policy": deepcopy(account["policy"])}
        for name, policy in validators.items():
            _identifier(name, "validator")
            self._policy(policy, [], expected_version=1)
            self._unique_genesis_keys(policy, seen_keys)
            state["validators"][name] = deepcopy(policy)
        self._genesis = deepcopy(genesis)
        self._state = state
        self._height = 0
        self._chain_id = digest("genesis", genesis)
        self._tip = self._chain_id
        self._supply = total

    @staticmethod
    def _unique_genesis_keys(policy: dict, seen: set[str]) -> None:
        for key in policy["keys"].values():
            if key in seen:
                raise LedgerError("key reuse across genesis identities")
            seen.add(key)

    @property
    def genesis(self) -> dict:
        return deepcopy(self._genesis)

    @property
    def state(self) -> dict:
        return deepcopy(self._state)

    @property
    def height(self) -> int:
        return self._height

    @property
    def tip(self) -> str:
        return self._tip

    @property
    def chain_id(self) -> str:
        return self._chain_id

    def fork(self) -> Ledger:
        """Return an independent state copy sharing only the crypto backend."""
        result = object.__new__(type(self))
        result.crypto = self.crypto
        result._genesis = deepcopy(self._genesis)
        result._state = deepcopy(self._state)
        result._height = self._height
        result._chain_id = self._chain_id
        result._tip = self._tip
        result._supply = self._supply
        return result

    def _policy(self, policy: dict, retired: list[str], expected_version: int | None = None) -> None:
        _object(policy, {"version", "threshold", "keys"}, "policy")
        version = _integer(policy["version"], 1, label="policy version")
        if expected_version is not None and version != expected_version:
            raise LedgerError("unexpected policy version")
        keys = _object(policy["keys"], label="policy keys")
        if not 2 <= len(keys) <= len(ALGORITHMS):
            raise LedgerError("policy requires at least two supported keys")
        families: set[str] = set()
        for algorithm, public in keys.items():
            if algorithm not in ALGORITHMS:
                raise LedgerError("unsupported algorithm")
            family = ALGORITHMS[algorithm].family
            if family in families:
                raise LedgerError("duplicate cryptographic family")
            if family in retired:
                raise LedgerError("retired family cannot enter a new policy")
            if not self.crypto.validate_public_key(algorithm, public):
                raise LedgerError("invalid or mislabeled public key")
            families.add(family)
        _integer(policy["threshold"], 2, len(families), "family threshold")

    def _authorize(self, policy: dict, signatures: dict, message: bytes, retired: list[str], *,
                   all_keys: bool = False, exclude_retired: bool = False) -> None:
        _object(signatures, label="signatures")
        keys = policy["keys"]
        if set(signatures) - set(keys):
            raise LedgerError("signature not registered in authorization policy")
        if all_keys and set(signatures) != set(keys):
            raise LedgerError("proof of possession requires every new key")
        good: set[str] = set()
        for algorithm, signature in signatures.items():
            maximum_encoded = 4 * ((ALGORITHMS[algorithm].signature_bytes + 2) // 3)
            if type(signature) is not str or len(signature) > maximum_encoded:
                raise LedgerError("invalid signature representation")
            family = ALGORITHMS[algorithm].family
            if family in retired:
                if all_keys:
                    raise LedgerError("retired key cannot prove possession")
                if exclude_retired:
                    raise LedgerError("retirement requires only surviving signature families")
                continue
            if not self.crypto.verify(algorithm, keys[algorithm], signature, message):
                raise LedgerError("invalid cryptographic signature")
            good.add(family)
        required = len(keys) if all_keys else policy["threshold"]
        if len(good) < required:
            raise LedgerError("insufficient distinct active signature families")

    def _quorum(self, state: dict, approvals: dict, message: bytes, *,
                retirement: list[str] | None = None) -> None:
        _object(approvals, label="validator approvals")
        if not QUORUM <= len(approvals) <= VALIDATORS:
            raise LedgerError("three distinct validator approvals are required")
        for validator, signatures in approvals.items():
            if validator not in state["validators"]:
                raise LedgerError("unknown validator")
            self._authorize(state["validators"][validator], signatures, message,
                            state["retired_families"] if retirement is None else retirement,
                            exclude_retired=retirement is not None)

    def _retirement(self, family: str, retired: list[str]) -> list[str]:
        families = {spec.family for spec in ALGORITHMS.values()}
        if type(family) is not str or family not in families:
            raise LedgerError("unknown cryptographic family")
        if family in retired:
            raise LedgerError("invalid or repeated retirement")
        next_retired = sorted([*retired, family])
        if "retirement_rule" in self._genesis and len(families.difference(next_retired)) < 2:
            raise LedgerError("retirement must leave at least two signature families")
        return next_retired

    def governance_retired_families(self, family: str) -> list[str]:
        """Return the signature exclusions for an operator's retirement approval."""
        retired = self._state["retired_families"]
        next_retired = self._retirement(family, retired)
        return next_retired if "retirement_rule" in self._genesis else list(retired)

    @staticmethod
    def _ensure_distinct_keys(state: dict, policy: dict, *, account: str | None = None,
                              validator: str | None = None, recovery: bool = False) -> None:
        proposed = set(policy["keys"].values())
        for identity, record in state["accounts"].items():
            if (identity != account or recovery) and proposed & set(record["policy"]["keys"].values()):
                raise LedgerError("key belongs to an independent spending policy")
            prepared = record.get("recovery")
            if prepared and (identity != account or not recovery) and proposed & set(prepared["keys"].values()):
                raise LedgerError("key belongs to an independent recovery policy")
        for identity, current in state["validators"].items():
            if identity != validator and proposed & set(current["keys"].values()):
                raise LedgerError("key belongs to another validator")

    def authorize_account_statement(self, account: str, signatures: dict, message: bytes) -> None:
        """Validate an external domain-separated statement against a trusted ledger head."""
        _identifier(account, "account")
        record = self._state["accounts"].get(account)
        if record is None:
            raise LedgerError("unknown account")
        self._authorize(record["policy"], signatures, message, self._state["retired_families"])

    def _replace_account_policy(self, state: dict, account: dict, body: dict, proof: dict) -> None:
        retired = state["retired_families"]
        payload = _object(body["payload"], {"policy"}, "credential update payload")
        policy = payload["policy"]
        prepare = body["kind"] == "set_recovery"
        expected = account["policy"]["version"] if prepare else account["policy"]["version"] + 1
        self._policy(policy, retired, expected_version=expected)
        if policy["threshold"] < account["policy"]["threshold"]:
            raise LedgerError("authorization threshold downgrade")
        if prepare:
            active = {value.family for value in ALGORITHMS.values()} - set(retired)
            if {ALGORITHMS[name].family for name in policy["keys"]} != active:
                raise LedgerError("recovery policy requires every active family")
        self._ensure_distinct_keys(state, policy, account=body["actor"], recovery=prepare)
        self._authorize(policy, proof, proof_message(body), retired, all_keys=True)
        if prepare:
            account["recovery"] = deepcopy(policy)
        else:
            account["policy"] = deepcopy(policy)
            account.pop("recovery", None)

    def transaction(self, kind: str, actor: str, payload: dict, valid_for: int = 100) -> dict:
        """Build an unsigned body from the current head; signing is external."""
        if type(kind) is not str or kind not in _KINDS:
            raise LedgerError("unknown transaction kind")
        _identifier(actor, "actor")
        _integer(valid_for, 1, 100_000, "validity window")
        if kind in _GOVERNANCE:
            if actor != "governance":
                raise LedgerError("governance actor required")
            nonce, version = self._state["governance_nonce"], self._state["epoch"]
        elif kind == "register":
            nonce, version = 0, 1
        else:
            if actor not in self._state["accounts"]:
                raise LedgerError("unknown account")
            record = self._state["accounts"][actor]
            nonce, version = record["nonce"], record["policy"]["version"]
        _integer(self.height + valid_for, 1, label="expiry height")
        return deepcopy({"protocol": PROTOCOL, "chain_id": self.chain_id, "kind": kind, "actor": actor,
                         "nonce": nonce, "policy_version": version, "valid_until": self.height + valid_for,
                         "payload": payload})

    def _apply(self, state: dict, item: dict, height: int) -> None:
        _object(item, {"body", "signatures", "proof", "approvals"}, "transaction envelope")
        body = _object(item["body"], _TX_FIELDS, "transaction body")
        _integer(body["protocol"], PROTOCOL, PROTOCOL, "protocol")
        if body["chain_id"] != self.chain_id:
            raise LedgerError("transaction belongs to another chain")
        kind = body["kind"]
        if type(kind) is not str or kind not in _KINDS:
            raise LedgerError("unknown transaction kind")
        actor = _identifier(body["actor"], "actor")
        nonce = _integer(body["nonce"], 0, MAX_INT - 1, "nonce")
        version = _integer(body["policy_version"], 0, MAX_INT - 1, "policy version")
        if _integer(body["valid_until"], label="expiry height") < height:
            raise LedgerError("transaction has expired")
        payload = _object(body["payload"], label="transaction payload")
        for name in ("signatures", "proof", "approvals"):
            _object(item[name], label=name)
        message = tx_message(body)
        retired = state["retired_families"]

        if kind in _GOVERNANCE:
            if actor != "governance" or item["signatures"]:
                raise LedgerError("invalid governance envelope")
            if nonce != state["governance_nonce"] or version != state["epoch"]:
                raise LedgerError("stale governance nonce or epoch")
            if kind == "retire_family":
                _object(payload, {"family"}, "retirement payload")
                if item["proof"]:
                    raise LedgerError("retirement takes no proof")
                next_retired = self._retirement(payload["family"], retired)
                self._quorum(state, item["approvals"], message,
                             retirement=next_retired if "retirement_rule" in self._genesis else None)
                state["retired_families"] = next_retired
            else:
                self._quorum(state, item["approvals"], message)
                _object(payload, {"validator", "policy"}, "validator rotation payload")
                validator = _identifier(payload["validator"], "validator")
                if validator not in state["validators"]:
                    raise LedgerError("unknown validator")
                old = state["validators"][validator]
                new = payload["policy"]
                self._policy(new, retired, expected_version=old["version"] + 1)
                if new["threshold"] < old["threshold"]:
                    raise LedgerError("authorization threshold downgrade")
                self._ensure_distinct_keys(state, new, validator=validator)
                self._authorize(new, item["proof"], proof_message(body), retired, all_keys=True)
                state["validators"][validator] = deepcopy(new)
            state["governance_nonce"] += 1
            state["epoch"] += 1
            return

        if actor == "governance" or item["approvals"]:
            raise LedgerError("invalid account transaction envelope")
        if kind == "register":
            _object(payload, {"policy"}, "registration payload")
            if actor in state["accounts"] or len(state["accounts"]) >= MAX_ACCOUNTS:
                raise LedgerError("account already exists or capacity reached")
            if nonce != 0 or version != 1 or item["proof"]:
                raise LedgerError("invalid registration version or proof")
            policy = payload["policy"]
            self._policy(policy, retired, expected_version=1)
            self._ensure_distinct_keys(state, policy)
            self._authorize(policy, item["signatures"], message, retired, all_keys=True)
            state["accounts"][actor] = {"balance": 0, "nonce": 1, "policy": deepcopy(policy)}
            return

        if actor not in state["accounts"]:
            raise LedgerError("unknown account")
        account = state["accounts"][actor]
        if nonce != account["nonce"] or version != account["policy"]["version"]:
            raise LedgerError("stale account nonce or policy version")
        authorization = account.get("recovery") if kind == "recover" else account["policy"]
        if authorization is None:
            raise LedgerError("account has no prepared recovery policy")
        self._authorize(authorization, item["signatures"], message, retired)
        if kind == "transfer":
            _object(payload, {"to", "amount"}, "transfer payload")
            recipient = _identifier(payload["to"], "recipient")
            amount = _integer(payload["amount"], 1, label="amount")
            if recipient not in state["accounts"] or item["proof"]:
                raise LedgerError("invalid recipient or transfer proof")
            if account["balance"] < amount:
                raise LedgerError("insufficient balance")
            account["balance"] -= amount
            state["accounts"][recipient]["balance"] += amount
        elif kind == "clear_recovery":
            _object(payload, set(), "recovery revocation payload")
            if item["proof"]:
                raise LedgerError("recovery revocation takes no proof")
            account.pop("recovery", None)
        else:
            self._replace_account_policy(state, account, body, item["proof"])
        account["nonce"] += 1

    def _execute(self, transactions: list, height: int) -> dict:
        if type(transactions) is not list or len(transactions) > MAX_TRANSACTIONS:
            raise LedgerError("invalid transaction list")
        candidate = deepcopy(self._state)
        for item in transactions:
            self._apply(candidate, item, height)
        if sum(account["balance"] for account in candidate["accounts"].values()) != self._supply:
            raise LedgerError("supply invariant violated")
        _wire(candidate)
        return candidate

    def prepare_block(self, transactions: list) -> dict:
        """Validate transactions and return an unsigned next-block proposal."""
        _wire(transactions)
        _integer(self.height + 1, 1, label="height")
        candidate = self._execute(transactions, self.height + 1)
        body = {"protocol": PROTOCOL, "chain_id": self.chain_id, "height": self.height + 1,
                "parent_hash": self.tip, "epoch": self._state["epoch"],
                "transactions": deepcopy(transactions), "state_root": digest("state", candidate)}
        _wire(body)
        if len(canonical(body)) > MAX_BLOCK_BODY_BYTES:
            raise LedgerError("block proposal leaves no room for its certificate")
        return body

    def _preview(self, body: dict) -> tuple[dict, dict]:
        _wire(body)
        _object(body, _BLOCK_FIELDS, "block body")
        if len(canonical(body)) > MAX_BLOCK_BODY_BYTES:
            raise LedgerError("block proposal leaves no room for its certificate")
        _integer(body["protocol"], PROTOCOL, PROTOCOL, "protocol")
        _integer(body["height"], 1, label="height")
        _integer(body["epoch"], label="epoch")
        if body["chain_id"] != self.chain_id:
            raise LedgerError("block belongs to another chain")
        if body["height"] != self.height + 1 or body["parent_hash"] != self.tip:
            raise LedgerError("block does not extend the current head")
        if body["epoch"] != self._state["epoch"]:
            raise LedgerError("stale block epoch")
        candidate = self._execute(body["transactions"], body["height"])
        root = digest("state", candidate)
        if body["state_root"] != root:
            raise LedgerError("state commitment mismatch")
        receipt = {"height": body["height"], "block_hash": block_id(body), "state_root": root,
                   "transactions": len(body["transactions"])}
        return candidate, receipt

    def validate_proposal(self, body: dict) -> dict:
        """Validate a proposal without committing or requiring a certificate."""
        _, receipt = self._preview(body)
        return receipt

    def _certificate_retirement(self, candidate: dict) -> list[str] | None:
        retired = candidate["retired_families"]
        if "retirement_rule" in self._genesis and retired != self._state["retired_families"]:
            return retired
        return None

    def finality_retired_families(self, body: dict) -> list[str]:
        """Validate the proposal and return the families its signers must exclude."""
        candidate, _ = self._preview(body)
        retirement = self._certificate_retirement(candidate)
        return list(self._state["retired_families"] if retirement is None else retirement)

    def validate_vote(self, body: dict, vote: dict) -> None:
        """Validate one vote against this proposal's required PRE-block state.

        A caller replaying historical votes must use the ledger state directly
        preceding that height, not today's possibly rotated validator policy.
        """
        _wire(vote)
        _object(vote, {"validator", "block_id", "signatures"}, "validator vote")
        candidate, _ = self._preview(body)
        validator = _identifier(vote["validator"], "validator")
        if validator not in self._state["validators"]:
            raise LedgerError("unknown validator")
        if vote["block_id"] != block_id(body):
            raise LedgerError("vote commitment does not match proposal")
        retirement = self._certificate_retirement(candidate)
        self._authorize(self._state["validators"][validator], vote["signatures"], block_message(body),
                        self._state["retired_families"] if retirement is None else retirement,
                        exclude_retired=retirement is not None)

    def commit(self, block: dict) -> dict:
        """Accept a fully certified block atomically, or leave state unchanged."""
        _wire(block)
        _object(block, {"body", "certificate"}, "certified block")
        body = block["body"]
        # Finality is governed by pre-block validator identities and keys. The
        # survivor rule also excludes any families this block retires.
        candidate, receipt = self._preview(body)
        self._quorum(self._state, block["certificate"], block_message(body),
                     retirement=self._certificate_retirement(candidate))
        self._state = candidate
        self._height = body["height"]
        self._tip = receipt["block_hash"]
        return receipt
