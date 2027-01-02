"""Deterministic multi-family authorization and certified ledger transitions.

This module verifies quorum certificates. It does not implement a Byzantine
leader-election, gossip, or view-change protocol. Genesis is a trust anchor.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import re
from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from . import native_accounts, state_pages
from .codec import CodecError, MAX_BYTES, MAX_INT, canonical, digest
from .crypto import DEFAULT_ALGORITHMS, SUPPORTED_ALGORITHMS, KeyPair, OpenSSLCrypto

if TYPE_CHECKING:
    from .dynamic_sov_roster import Plan

PROTOCOL = 1
SURVIVORS_RULE = "survivors-v1"
RESEARCH_RESERVE_ALGORITHM = "rsa-pss-3072-sha384"
RESEARCH_RESERVE_PROFILE = "rsa-pss-3072-sha384-v1"
PQ_ONLY_LAUNCH_PROFILE = "pq-only-valueless-v1"
PQ_ONLY_ALGORITHMS = ("ml-dsa-65", "slh-dsa-sha2-128f")
NATIVE_ROUND_PROFILE = "standard-dual-pq-rounds-v1"
SUSTAINED_ROUND_PROFILE = "standard-dual-pq-rounds-v2"
NATIVE_ROUND_PROFILES = (NATIVE_ROUND_PROFILE, SUSTAINED_ROUND_PROFILE)
VALIDATOR_REPLACEMENT_PROFILE = "fixed-cardinality-replacement-v1"
EXPANDABLE_VALIDATOR_PROFILE = "valueless-bounded-validator-expansion-v1"
EXPANDABLE_VALIDATOR_LIMIT = 13
EXPANDED_TEST_PROFILE = "valueless-bounded-validator-expansion-v2"
EXPANDED_TEST_LIMIT = 25
EXPANDED_TEST_ROUND_BYTES = 3 * 1024 * 1024
COMPONENT_TEST_PROFILE = "valueless-component-validator-expansion-v3"
COMPONENT_TEST_LIMIT = 49
COMMITTEE_TEST_PROFILE = "valueless-native-committee-rotation-v1"
SOV_DYNAMIC_ROSTER_PROFILE = "sovereign-dynamic-native-roster-v1"
SOV_DYNAMIC_ROSTER_LIMIT = 13
SOV_DYNAMIC_ROSTER_OPERATION = "reconfigure_validators"
# The new profile's block carries the next-roster quorum, independent review,
# incumbent governor approvals, and incoming and payout possession proofs.
# Its native transport remains held until the complete round path is qualified.
SOV_DYNAMIC_ROSTER_BODY_BYTES = MAX_BYTES // 3
FEE_SPONSORSHIP = "cosigned-transfer-v1"
QUORUM = 3
VALIDATORS = 4
MAX_ACCOUNTS = 1024
MAX_TRANSACTIONS = 64
# A round progress response can carry four copies of a candidate in different
# proofs. Reserve the other half of the frame for seven-seat PQ proofs.
MAX_NATIVE_BATCH_BYTES = MAX_BYTES // 8
# Leave enough room for seven maximum-sized registered signature bundles and
# framing. Otherwise validators could lock a near-limit proposal for which no
# serialized certificate can fit in the accepted block envelope.
MAX_BLOCK_BODY_BYTES = MAX_BYTES - 192 * 1024
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}\Z")
_ASSET_SYMBOL = re.compile(r"[A-Z][A-Z0-9]{0,11}\Z")
_TX_FIELDS = {"protocol", "chain_id", "kind", "actor", "nonce", "policy_version", "valid_until", "payload"}
_BLOCK_FIELDS = {"protocol", "chain_id", "height", "parent_hash", "epoch", "transactions", "state_root"}
_GOVERNOR_CHANGES = {"rotate_governor", "replace_governor"}
_GOVERNANCE = {"retire_family", "rotate_validator", "admit_reserve", "replace_validator"} | _GOVERNOR_CHANGES
_GOVERNANCE.update({"treasury_disbursement", "budget_disbursement"})
_GOVERNANCE.update({"set_validator_payee", "advance_profile", "admit_capability"})
_GOVERNANCE.update(("add_validator", "retire_validator", SOV_DYNAMIC_ROSTER_OPERATION))
_GOVERNANCE.update(("commission_contribution", "grow_commission_pages", "commission_instrument", "cancel_instrument"))
_PAYMENTS = {"transfer", "sponsor_account"}
FOUNDER_DECISION = "founder_decision"
_CAPACITY_BATCH = "sponsor_accounts"
FEDERATION_KINDS = frozenset({"domain_reserve", "domain_claim", "domain_cancel", "domain_settle", "domain_refund"})
FEDERATION_BODY_BYTES = 320 * 1024
_KINDS = _PAYMENTS | {FOUNDER_DECISION, _CAPACITY_BATCH, "fund_contributions", "refund_sponsored_work", "attest_monetary_time", "reward_contribution", "compute", "register", "rotate", "set_recovery", "recover", "clear_recovery"} | _GOVERNANCE | FEDERATION_KINDS | {"potential_test_action"}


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


def _native_asset(value: dict) -> None:
    asset = _object(value, {"symbol", "decimals"}, "native asset metadata")
    if type(asset["symbol"]) is not str or not _ASSET_SYMBOL.fullmatch(asset["symbol"]):
        raise LedgerError("native asset symbol must contain 1–12 uppercase ASCII letters or digits, starting with a letter")
    _integer(asset["decimals"], 0, 18, "native asset decimals")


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
                 survivor_only_retirement: bool = False, research_reserve: bool = False,
                 pq_only: bool = False, native_asset: dict | None = None,
                 validator_replacement: bool = False, native_fees: dict | None = None,
                 governors: dict | None = None, native_rounds: bool = False,
                 sustained_rounds: bool = False, validator_economics: dict | None = None,
                 financial_authority: str | None = None, native_batch: dict | None = None,
                 omega_treasury: dict | None = None,
                 native_compute: dict | None = None, compute_admission: str | None = None,
                 commerce_admission: str | None = None, valueless_profile_progression: dict | None = None,
                 frontier_institution: str | None = None, contribution_pool: dict | None = None, commission_archive: str | None = None,
                 active_commission_pages: dict | None = None, economic_delegation: str | None = None,
                 capital_reinvestment: str | None = None, monetary_constitution: dict | None = None, omega_reserve: dict | None = None,
                 evolution_registry: dict | None = None, certified_time: dict | None = None,
                 validator_capacity: str | None = None, founder_authority: dict | None = None,
                 validator_roster_review: dict | None = None,
                 validator_roster_policy: dict | None = None,
                 validator_roster_budget_continuity: str | None = None,
                 validator_committee_handoff: dict | None = None) -> dict:
    if type(validator_replacement) is not bool or type(native_rounds) is not bool:
        raise LedgerError("validator_replacement and native_rounds must be boolean")
    genesis = {"protocol": PROTOCOL, "name": name, "accounts": accounts, "validators": validators}
    if pq_only and research_reserve:
        raise LedgerError("PQ-only genesis cannot enable the classical research reserve")
    if survivor_only_retirement or research_reserve or pq_only or validator_replacement or governors is not None:
        genesis["retirement_rule"] = SURVIVORS_RULE
    if research_reserve:
        genesis["research_reserve"] = RESEARCH_RESERVE_PROFILE
    if validator_replacement:
        genesis["validator_membership"] = VALIDATOR_REPLACEMENT_PROFILE
    if validator_capacity is not None:
        genesis["validator_capacity"] = validator_capacity
    if validator_roster_review is not None:
        genesis["validator_roster_review"] = validator_roster_review
    if validator_roster_policy is not None:
        genesis["validator_roster_policy"] = validator_roster_policy
    if validator_roster_budget_continuity is not None:
        genesis["validator_roster_budget_continuity"] = validator_roster_budget_continuity
    if validator_committee_handoff is not None:
        genesis["validator_committee_handoff"] = validator_committee_handoff
    if pq_only:
        genesis["launch_profile"] = PQ_ONLY_LAUNCH_PROFILE
    if native_asset is not None:
        _native_asset(native_asset)
        genesis["native_asset"] = native_asset
    if native_fees is not None:
        genesis["native_fees"] = native_fees
    if governors is not None:
        genesis["governors"] = governors
    if type(sustained_rounds) is not bool or (sustained_rounds and not native_rounds):
        raise LedgerError("sustained rounds require the native round profile")
    if native_rounds:
        genesis["round_protocol"] = SUSTAINED_ROUND_PROFILE if sustained_rounds else NATIVE_ROUND_PROFILE
    if validator_economics is not None:
        genesis["validator_economics"] = validator_economics
    if financial_authority is not None:
        genesis["financial_authority"] = financial_authority
    if founder_authority is not None:
        genesis["founder_authority"] = founder_authority
    if native_batch is not None:
        genesis["native_batch"] = native_batch
    if omega_treasury is not None:
        genesis["omega_treasury"] = omega_treasury
    if native_compute is not None:
        genesis["native_compute"] = native_compute
    if compute_admission is not None:
        genesis["compute_admission"] = compute_admission
    if commerce_admission is not None:
        genesis["commerce_admission"] = commerce_admission
    if capital_reinvestment is not None:
        genesis["capital_reinvestment"] = capital_reinvestment
    if frontier_institution is not None:
        genesis["frontier_institution"] = frontier_institution
    if contribution_pool is not None:
        genesis["contribution_pool"] = contribution_pool
    if active_commission_pages is not None:
        genesis["active_commission_pages"] = active_commission_pages
    if commission_archive is not None:
        genesis["commission_archive"] = commission_archive
    if economic_delegation is not None:
        genesis["economic_delegation"] = economic_delegation
    if monetary_constitution is not None:
        genesis["monetary_constitution"] = monetary_constitution
    if omega_reserve is not None:
        genesis["omega_reserve"] = omega_reserve
    if evolution_registry is not None:
        genesis["evolution_registry"] = evolution_registry
    if certified_time is not None:
        genesis["certified_time"] = certified_time
    if valueless_profile_progression is not None:
        genesis["valueless_profile_progression"] = valueless_profile_progression
    return deepcopy(genesis)


def envelope(body: dict, signatures: dict | None = None, proof: dict | None = None, approvals: dict | None = None) -> dict:
    return deepcopy({"body": body, "signatures": {} if signatures is None else signatures,
                     "proof": {} if proof is None else proof,
                     "approvals": {} if approvals is None else approvals})


def tx_message(body: dict) -> bytes:
    return b"CRYPTOGENESIS/transaction/v1\x00" + canonical(body)


def proof_message(body: dict) -> bytes:
    return b"CRYPTOGENESIS/possession/v1\x00" + canonical(body)


def fee_sponsor_message(body: dict) -> bytes:
    return b"CRYPTOGENESIS/fee-sponsorship/v1\x00" + canonical(body)


def block_message(body: dict) -> bytes:
    return b"CRYPTOGENESIS/finality/v1\x00" + canonical(body)


def block_id(body: dict) -> str:
    return digest("block", body)


@dataclass(frozen=True)
class _ProposalExecution:
    parent: dict
    crypto: OpenSSLCrypto
    body: bytes
    candidate: dict


class Ledger:
    """An in-memory deterministic state machine with atomic block acceptance.

    The injected crypto interface exists for testing and alternative reviewed
    implementations; network entry points must instantiate the real backend.
    No private keys are accepted or stored by this class.
    """

    _LAUNCH_PROFILES = MappingProxyType({PQ_ONLY_LAUNCH_PROFILE: PQ_ONLY_ALGORITHMS})
    _SIGNATURE_SUITES = SUPPORTED_ALGORITHMS

    def __init__(self, genesis: dict, crypto: OpenSSLCrypto | None = None):
        self.crypto = crypto if crypto is not None else OpenSSLCrypto()
        _wire(genesis)
        _object(genesis, label="genesis")
        fields = {"protocol", "name", "accounts", "validators"}
        if "potential_research" in genesis:
            fields.add("potential_research")
        if "test_federation" in genesis:
            fields.add("test_federation")
        if "retirement_rule" in genesis:
            fields.add("retirement_rule")
            if genesis["retirement_rule"] != SURVIVORS_RULE:
                raise LedgerError("unknown genesis retirement rule")
        if "research_reserve" in genesis:
            fields.add("research_reserve")
            if (genesis["research_reserve"] != RESEARCH_RESERVE_PROFILE
                    or genesis.get("retirement_rule") != SURVIVORS_RULE):
                raise LedgerError("invalid genesis research reserve profile")
        membership = "validator_membership" in genesis
        if membership:
            fields.add("validator_membership")
            if (genesis["validator_membership"] != VALIDATOR_REPLACEMENT_PROFILE
                    or genesis.get("retirement_rule") != SURVIVORS_RULE):
                raise LedgerError("invalid genesis validator membership profile")
        pq_only = "launch_profile" in genesis
        if pq_only:
            fields.add("launch_profile")
            profile = genesis["launch_profile"]
            if (type(profile) is not str or profile not in self._LAUNCH_PROFILES
                    or genesis.get("retirement_rule") != SURVIVORS_RULE
                    or "research_reserve" in genesis):
                raise LedgerError("invalid PQ-only valueless genesis profile")
        if "omega_treasury" in genesis:
            fields.add("omega_treasury")
        if "native_asset" in genesis:
            fields.add("native_asset")
            _native_asset(genesis["native_asset"])
        if "native_fees" in genesis:
            fields.add("native_fees")
            fees = _object(genesis["native_fees"], label="native fee policy")
            fee_fields = {"collector", "transfer", "registration"}
            if "sponsorship" in fees:
                if fees["sponsorship"] != FEE_SPONSORSHIP:
                    raise LedgerError("unknown native transfer sponsorship policy")
                fee_fields.add("sponsorship")
            _object(fees, fee_fields, "native fee policy")
            _identifier(fees["collector"], "fee collector")
            for operation in ("transfer", "registration"):
                _integer(fees[operation], label=f"{operation} fee")
        if "governors" in genesis:
            fields.add("governors")
            if genesis.get("retirement_rule") != SURVIVORS_RULE:
                raise LedgerError("separate governance requires survivor-only retirement")
        if "round_protocol" in genesis:
            fields.add("round_protocol")
            if (genesis["round_protocol"] not in NATIVE_ROUND_PROFILES or not membership
                    or genesis.get("launch_profile") != PQ_ONLY_LAUNCH_PROFILE or "governors" not in genesis):
                raise LedgerError("native rounds require the standard PQ-only profile, separate governors and membership")
        if "validator_capacity" in genesis:
            fields.add("validator_capacity")
            capacity = genesis["validator_capacity"]
            if capacity == SOV_DYNAMIC_ROSTER_PROFILE:
                from . import dynamic_roster_policy, dynamic_sov_roster, native_committee_handoff, roster_funding

                dynamic_sov_roster.check_profile(genesis)
                fields.add(dynamic_sov_roster.REVIEW_POLICY)
                roster_fields = (dynamic_roster_policy.FIELD, roster_funding.FIELD, native_committee_handoff.FIELD)
                fields.update(field for field in roster_fields if field in genesis)
            elif capacity == COMMITTEE_TEST_PROFILE:
                from .dynamic_sov_roster import committee_test_fields

                fields.update(committee_test_fields(genesis))
            elif (capacity not in (EXPANDABLE_VALIDATOR_PROFILE, EXPANDED_TEST_PROFILE, COMPONENT_TEST_PROFILE)
                    or genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
                    or genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}
                    or {"financial_authority", "validator_economics", "evolution_registry"}.intersection(genesis)):
                raise LedgerError("unsupported expandable validator genesis profile")
        if "validator_economics" in genesis:
            fields.add("validator_economics")
            if genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE or "native_fees" not in genesis:
                raise LedgerError("validator compensation requires sustained rounds and a native fee policy")
            economics = _object(genesis["validator_economics"], {"share_bps", "payees"}, "validator economics")
            _integer(economics["share_bps"], 1, 10_000, "validator allocation basis points")
        if "native_batch" in genesis:
            fields.add("native_batch")
            if genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE:
                raise LedgerError("native transaction batches require sustained rounds")
            batch = _object(genesis["native_batch"], {"max_transfers", "collect_ms"}, "native batch policy")
            _integer(batch["max_transfers"], 2, MAX_TRANSACTIONS, "maximum batch transfers")
            _integer(batch["collect_ms"], 0, 5000, "batch collection milliseconds")
        if "financial_authority" in genesis:
            research_profiles = {"omega_treasury", "omega_reserve", "monetary_constitution", "contribution_pool",
                                 "commission_archive", "frontier_institution", "active_commission_pages",
                                 "economic_delegation", "capital_reinvestment", "evolution_registry"}
            if research_profiles.intersection(genesis):
                raise LedgerError("these experimental extensions require a valueless genesis")
            fields.add("financial_authority")
            pin = genesis["financial_authority"]
            if (type(pin) is not str or re.fullmatch(r"[0-9a-f]{96}:[0-9a-f]{96}", pin) is None
                    or "validator_economics" not in genesis or "native_asset" not in genesis):
                raise LedgerError("financial genesis requires a pinned activation authority and explicit allocations")
        if "native_compute" in genesis:
            from sovereign_compute import native

            fields.add("native_compute")
            if genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE or "native_fees" not in genesis:
                raise LedgerError("native Compute requires the sustained dual-PQ fee profile")
            compute = _object(genesis["native_compute"], label="native Compute configuration")
            if "financial_authority" in genesis:
                if isinstance(compute.get("storage"), dict) and compute["storage"].get("profile") is not None:
                    raise LedgerError("the optional extended storage reservation is valueless only")
                if compute.get("profile") not in native.FINANCIAL_PROFILES or "compute_admission" not in genesis:
                    raise LedgerError("the valueless sustained native Compute profiles cannot use a financial genesis")
                native.commitment(genesis["compute_admission"])
                fields.add("compute_admission")
                if compute["profile"] == native.COMMERCE_PROFILE:
                    application = native.commitment(genesis.get("commerce_admission"))
                    if application in (pin, genesis["compute_admission"]):
                        raise LedgerError("financial commerce needs its own admission policy")
                    fields.add("commerce_admission")
            elif compute.get("profile") in native.FINANCIAL_PROFILES:
                raise LedgerError("financial native Compute requires both distinct launch authorities")
        if "capital_reinvestment" in genesis:
            if (genesis["capital_reinvestment"] != "sov-test-sale-reinvestment-v1" or "financial_authority" in genesis
                    or "monetary_constitution" not in genesis or not genesis.get("native_compute", {}).get("omega_commerce")):
                raise LedgerError("capital reinvestment requires the enrolled valueless commercial profile")
            fields.add("capital_reinvestment")
        if "economic_delegation" in genesis:
            from sovereign_compute import economic_delegation
            economic_delegation.configure(genesis)
            fields.add(economic_delegation.FIELD)
        if "valueless_profile_progression" in genesis:
            fields.add("valueless_profile_progression")
        if "frontier_institution" in genesis:
            fields.add("frontier_institution")
        if "contribution_pool" in genesis:
            fields.add("contribution_pool")
        if "active_commission_pages" in genesis:
            fields.add("active_commission_pages")
        if "commission_archive" in genesis:
            from .commission_archive import PROFILE
            if "monetary_constitution" not in genesis or genesis["commission_archive"] != PROFILE:
                raise LedgerError("commission archive requires explicit valueless monetary enrollment")
            fields.add("commission_archive")
        if "monetary_constitution" in genesis:
            fields.add("monetary_constitution")
        if "omega_reserve" in genesis:
            fields.add("omega_reserve")
        if "evolution_registry" in genesis:
            fields.add("evolution_registry")
        if "continuity_test" in genesis or "opening_continuity" in genesis:
            from . import chartered_test
            fields.add(chartered_test.OPENING if chartered_test.OPENING in genesis else chartered_test.FIELD)
            chartered_test.configure(genesis)
        if "certified_time" in genesis:
            from . import certified_time
            from sovereign_compute import native

            fields.add("certified_time")
            if (genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
                    or ("continuity_test" not in genesis and "opening_continuity" not in genesis and (
                        "financial_authority" in genesis or "evolution_registry" not in genesis
                        or genesis.get("native_compute", {}).get("profile") != native.STRICT_PROFILE))):
                raise LedgerError("certified time requires the enrolled sustained valueless execution registry")
            certified_time.config(genesis["certified_time"])
        if "founder_authority" in genesis:
            if "financial_authority" not in genesis or "governors" not in genesis:
                raise LedgerError("founder authority requires the governed financial profile")
            fields.add("founder_authority")
        _object(genesis, fields, "genesis")
        _integer(genesis["protocol"], PROTOCOL, PROTOCOL, "protocol")
        if type(genesis["name"]) is not str or not 1 <= len(genesis["name"]) <= 128:
            raise LedgerError("invalid genesis name")
        accounts = _object(genesis["accounts"], label="genesis accounts")
        validators = _object(genesis["validators"], label="genesis validators")
        if "native_fees" in genesis and genesis["native_fees"]["collector"] not in accounts:
            raise LedgerError("fee collector must be an existing genesis account")
        if not 1 <= len(accounts) <= MAX_ACCOUNTS:
            raise LedgerError("invalid genesis account count")
        if genesis.get("validator_capacity") == COMPONENT_TEST_PROFILE:
            if not VALIDATORS <= len(validators) <= COMPONENT_TEST_LIMIT:
                raise LedgerError("component TEST genesis requires four to 49 validators")
        elif genesis.get("validator_capacity") == EXPANDED_TEST_PROFILE:
            if not VALIDATORS <= len(validators) <= EXPANDED_TEST_LIMIT:
                raise LedgerError("expanded TEST genesis requires four to 25 validators")
        elif len(validators) not in (VALIDATORS, 7):
            raise LedgerError("genesis requires four or seven validators")
        retired = ["elliptic-curve"] if pq_only else []
        admitted = self._LAUNCH_PROFILES[profile] if pq_only else DEFAULT_ALGORITHMS
        state = {"accounts": {}, "validators": {}, "retired_families": retired, "governance_nonce": 0, "epoch": 0}
        if "research_reserve" in genesis:
            state["admitted_reserves"] = []
        if membership:
            if set(accounts) & set(validators) or "governance" in validators:
                raise LedgerError("membership profile requires disjoint account and validator identifiers")
            state["retired_validators"] = []
            state["revoked_validator_keys"] = []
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
            self._policy(account["policy"], retired, expected_version=1, admitted=admitted)
            self._unique_genesis_keys(account["policy"], seen_keys)
            state["accounts"][name] = {"balance": balance, "nonce": 0, "policy": deepcopy(account["policy"])}
        for name, policy in validators.items():
            _identifier(name, "validator")
            self._policy(policy, retired, expected_version=1, admitted=admitted)
            self._unique_genesis_keys(policy, seen_keys)
            state["validators"][name] = deepcopy(policy)
        if "governors" in genesis:
            governors = _object(genesis["governors"], label="genesis governors")
            if len(governors) not in (4, 7) or set(governors) & (set(accounts) | set(validators) | {"governance"}):
                raise LedgerError("separate governance requires four or seven disjoint identities")
            if set(accounts) & set(validators) or "governance" in validators:
                raise LedgerError("separate governance requires disjoint account and validator identities")
            for name, policy in governors.items():
                _identifier(name, "governor")
                self._policy(policy, retired, expected_version=1, admitted=admitted)
                self._unique_genesis_keys(policy, seen_keys)
            state.update(governors=deepcopy(governors), retired_governors=[], revoked_governor_keys=[])
        if "validator_economics" in genesis:
            payees = _object(economics["payees"], set(validators), "validator payout roster")
            collected = genesis["native_fees"]["collector"]
            for payee in payees.values():
                if _identifier(payee, "validator payee") not in accounts or payee == collected:
                    raise LedgerError("each payout account must exist separately from the fee collector")
            if len(set(payees.values())) != len(payees):
                raise LedgerError("validator payout accounts must be distinct")
            state.update(validator_payees=deepcopy(payees), fee_fraction=0, reward_cursor=0)
        if "valueless_profile_progression" in genesis:
            from . import profile_progression

            profile_progression.configure(self, genesis, state, seen_keys, admitted)
        elif "native_compute" in genesis:
            from sovereign_compute import native

            native.initialize(state, genesis["native_compute"])
        if "capital_reinvestment" in genesis:
            state["capital_reinvestment"] = {}
        if "evolution_registry" in genesis:
            from .evolution_registry import configure
            configure(self, genesis, state, seen_keys, admitted)
        if "certified_time" in genesis:
            state["certified_time"] = {"timestamp": genesis["certified_time"]["anchor"], "slot": 0,
                                       "height": 0, "activation_height": None}
        if "omega_treasury" in genesis:
            from .monetary_treasury import configure as configure_treasury
            configure_treasury(genesis, state)
        if "omega_reserve" in genesis:
            from . import omega_reserve

            omega_reserve.configure(genesis, state, total)
        if "monetary_constitution" in genesis:
            from . import monetary_constitution
            monetary_constitution.configure(genesis, state)
        if "contribution_pool" in genesis:
            from . import contribution_pool
            contribution_pool.configure(genesis, state)
        if "active_commission_pages" in genesis:
            from . import active_commissions
            active_commissions.configure(genesis, state)
        if "frontier_institution" in genesis:
            from . import frontier_institution
            state["frontier_institution"] = frontier_institution.configure(genesis)
        if "founder_authority" in genesis:
            from . import founder_authority
            founder_authority.configure(self, genesis, state, seen_keys, admitted)
        if genesis.get("validator_capacity") == SOV_DYNAMIC_ROSTER_PROFILE:
            dynamic_sov_roster.configure(self, genesis, state, seen_keys, admitted)
        elif genesis.get("validator_capacity") == COMMITTEE_TEST_PROFILE:
            from .dynamic_sov_roster import configure_committee_test

            configure_committee_test(self, genesis, state, seen_keys, admitted)
        if "potential_research" in genesis:
            from . import potential_research
            potential_research.configure(genesis, state, total)
        self._genesis = deepcopy(genesis)
        self._state = state
        self._account_page_cache = []
        self._proposal_execution = None
        self._height = 0
        if "test_federation" in genesis:
            from . import native_federation

            self._chain_id = native_federation.configure(genesis, state, total)
        else:
            self._chain_id = digest("genesis", genesis)
        self._tip = self._chain_id
        self._supply = total
        if "founder_authority" in genesis:
            from .founder_continuity import ATOMIC
            if genesis["founder_authority"]["schema"] == ATOMIC:
                from .atomic_continuity import initialize
                initialize(self, state, genesis)
                if "opening_continuity" in genesis:
                    from . import panel_recovery_test
                    panel_recovery_test.validate_opening(self, state, genesis["opening_continuity"])
                if "panel_recovery" in genesis.get("continuity_test", {}):
                    from . import panel_recovery_test
                    panel_recovery_test.validate(self, state, genesis["continuity_test"]["panel_recovery"])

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
        visible = deepcopy(self._state)
        if isinstance(visible["accounts"], native_accounts.Accounts):
            visible["accounts"] = visible["accounts"].detached()
        return visible

    @property
    def account_capacity(self) -> int:
        reserved = native_accounts.reservation(self._state)
        if reserved is not None:
            return reserved
        return state_pages.MAX_ACCOUNTS if self._genesis.get("round_protocol") == SUSTAINED_ROUND_PROFILE else MAX_ACCOUNTS

    def state_commitment(self, state=None) -> str:
        if state is None:
            return self._owned_state_commitment(self._state)
        if self._genesis.get("round_protocol") == SUSTAINED_ROUND_PROFILE:
            return state_pages.root(state_pages.index(state))
        return digest("state", state)

    def _owned_state_commitment(self, state):
        if self._genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE:
            return digest("state", state)
        if native_accounts.reservation(state) is not None:
            return state_pages.root(state_pages.index(state))
        manifest, cache = state_pages.index_with_account_cache(state, self._account_page_cache)
        root = state_pages.root(manifest)
        self._account_page_cache = cache
        return root

    @property
    def native_batch_limit(self) -> int:
        batch = self._genesis.get("native_batch")
        return batch["max_transfers"] if batch else 1

    @property
    def native_batch_collection_seconds(self) -> float:
        batch = self._genesis.get("native_batch")
        return batch["collect_ms"] / 1000 if batch else 0

    def compute_config(self, state=None):
        from .profile_progression import active_config

        state = self._state if state is None else state
        config = deepcopy(active_config(self._genesis, state))
        if config and "evolution_registry" in self._genesis:
            from sovereign_compute import forks, native, prague, prague_resources, prague_state_intent, prague_temporal_intent
            from . import application_storage

            storage = state.get("evolution_registry", {}).get("active", {}).get(application_storage.COMPONENT, {})
            if "reservation" in storage:
                config["storage"] = deepcopy(storage["reservation"])
            if config["profile"] == native.STRICT_PROFILE:
                from sovereign_compute import capacity_v6_intent, capacity_v7_renewal
                if capacity_v7_renewal.active(state):
                    # Same byte-identical native execution ABI; only admission lineage changes.
                    profile = capacity_v6_intent.PROFILE
                    config["capacity_v6"] = deepcopy(capacity_v7_renewal.execution_reservation(
                        state["evolution_registry"]["active"]["evm"]))
                elif capacity_v6_intent.active(state):
                    profile = capacity_v6_intent.PROFILE
                    config["capacity_v6"] = deepcopy(state["evolution_registry"]["active"]["evm"]["reservation"])
                elif prague_state_intent.active(state):
                    profile = prague_state_intent.PROFILE
                elif prague_temporal_intent.active(state):
                    profile = prague_temporal_intent.PROFILE
                else:
                    profile = (prague_resources.PROFILE if prague_resources.active(state)
                               else forks.active(state) or prague.active_profile(state))
                if profile:
                    config["evm"] = profile
        return config

    @property
    def compute_batch_policy(self):
        return deepcopy((self.compute_config() or {}).get("batch"))

    @property
    def live_batch_limit(self):
        compute = self.compute_batch_policy
        return max(self.native_batch_limit, compute["actions"] if compute else 1)

    def validate_native_batch(self, transactions):
        if not 1 <= len(transactions) <= MAX_TRANSACTIONS:
            raise LedgerError("invalid native transaction count")
        if len(transactions) == 1:
            return
        bodies = [_object(_object(intent, label="batched envelope").get("body"), label="batched body")
                  for intent in transactions]
        compute = self.compute_batch_policy if bodies[0].get("kind") == "compute" else None
        kind = "compute" if compute else "transfer"
        limit = compute["actions"] if compute else self.native_batch_limit
        if len(transactions) > limit:
            raise LedgerError("transaction count exceeds the signed native batch policy")
        if len(canonical(transactions)) > (compute["bytes"] if compute else MAX_NATIVE_BATCH_BYTES):
            raise LedgerError("native batch exceeds the round wire budget")
        actors = {_identifier(body.get("actor"), "batched sender") for body in bodies}
        if len(actors) != len(bodies) or any(body.get("kind") != kind for body in bodies):
            raise LedgerError("a batch requires one transaction kind and distinct senders")
        if compute:
            from sovereign_compute import native

            consumed = 0
            for body in bodies:
                payload = _object(body.get("payload"), label="batched Compute payload")
                native.required_fee(self.compute_config(), payload, economic="economic_delegation" in self._genesis)
                if payload.get("batch") is not True:
                    raise LedgerError("an ordered Compute batch requires explicit signed consent")
                consumed += native.declared_fuel(payload)
            if consumed > compute["fuel"]:
                raise LedgerError("native batch exceeds the signed aggregate fuel budget")

    @property
    def height(self) -> int:
        return self._height

    @property
    def tip(self) -> str:
        return self._tip

    @property
    def chain_id(self) -> str:
        return self._chain_id

    @property
    def validator_count(self) -> int:
        return len(self._state["validators"])

    @property
    def expandable_validator_roster(self) -> bool:
        return self.validator_roster_limit is not None

    @property
    def dynamic_sov_roster(self) -> bool:
        return self._genesis.get("validator_capacity") == SOV_DYNAMIC_ROSTER_PROFILE

    @property
    def committee_test(self) -> bool:
        return self._genesis.get("validator_capacity") == COMMITTEE_TEST_PROFILE

    @property
    def governed_roster(self) -> bool:
        return self.dynamic_sov_roster or self.committee_test

    @property
    def validator_roster_limit(self) -> int | None:
        capacity = self._genesis.get("validator_capacity")
        if capacity in (SOV_DYNAMIC_ROSTER_PROFILE, COMMITTEE_TEST_PROFILE):
            return SOV_DYNAMIC_ROSTER_LIMIT
        if capacity == COMPONENT_TEST_PROFILE:
            return COMPONENT_TEST_LIMIT
        if capacity == EXPANDED_TEST_PROFILE:
            return EXPANDED_TEST_LIMIT
        if capacity == EXPANDABLE_VALIDATOR_PROFILE:
            return EXPANDABLE_VALIDATOR_LIMIT
        return None

    @property
    def round_envelope_budget(self) -> int:
        if self._genesis.get("validator_capacity") == EXPANDED_TEST_PROFILE:
            return EXPANDED_TEST_ROUND_BYTES
        return MAX_BYTES

    @property
    def block_body_budget(self) -> int:
        if "test_federation" in self._genesis:
            return FEDERATION_BODY_BYTES
        if self.governed_roster:
            return SOV_DYNAMIC_ROSTER_BODY_BYTES
        if self.expandable_validator_roster:
            return MAX_NATIVE_BATCH_BYTES
        return MAX_BLOCK_BODY_BYTES

    @property
    def quorum(self) -> int:
        return (2 * self.validator_count) // 3 + 1

    def _admitted_algorithms(self, state: dict) -> tuple[str, ...]:
        if "launch_profile" in self._genesis:
            return self._LAUNCH_PROFILES[self._genesis["launch_profile"]]
        return (*DEFAULT_ALGORITHMS, *state.get("admitted_reserves", ()))

    @classmethod
    def _family(cls, algorithm: str) -> str:
        return cls._SIGNATURE_SUITES[algorithm].family

    def _active_algorithms(self, state: dict) -> tuple[str, ...]:
        retired = set(state["retired_families"])
        return tuple(name for name in self._admitted_algorithms(state) if self._family(name) not in retired)

    @property
    def active_algorithms(self) -> tuple[str, ...]:
        return self._active_algorithms(self._state)

    def fork(self, *, reuse_proposal=True) -> Ledger:
        """Copy owned state and its checked local proposal for the current parent."""
        result = object.__new__(type(self))
        result.crypto = self.crypto
        result._genesis = deepcopy(self._genesis)
        result._state = deepcopy(self._state)
        result._account_page_cache = []
        result._proposal_execution = None
        execution = self._proposal_execution
        if reuse_proposal and execution is not None and execution.parent is self._state and execution.crypto is self.crypto:
            result._proposal_execution = _ProposalExecution(result._state, result.crypto, execution.body,
                                                              deepcopy(execution.candidate))
        result._height = self._height
        result._chain_id = self._chain_id
        result._tip = self._tip
        result._supply = self._supply
        return result

    def _policy(self, policy: dict, retired: list[str], expected_version: int | None = None, *,
                admitted: tuple[str, ...] = DEFAULT_ALGORITHMS) -> None:
        _object(policy, {"version", "threshold", "keys"}, "policy")
        version = _integer(policy["version"], 1, label="policy version")
        if expected_version is not None and version != expected_version:
            raise LedgerError("unexpected policy version")
        keys = _object(policy["keys"], label="policy keys")
        if not 2 <= len(keys) <= len(admitted):
            raise LedgerError("policy requires at least two supported keys")
        families: set[str] = set()
        for algorithm, public in keys.items():
            if algorithm not in admitted:
                raise LedgerError("algorithm is not admitted on this chain")
            family = self._family(algorithm)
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
            maximum_encoded = 4 * ((self._SIGNATURE_SUITES[algorithm].signature_bytes + 2) // 3)
            if type(signature) is not str or len(signature) > maximum_encoded:
                raise LedgerError("invalid signature representation")
            family = self._family(algorithm)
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
                retirement: list[str] | None = None, governance: bool = False) -> None:
        separate = governance and "governors" in state
        role = "governor" if separate else "validator"
        members = state["governors"] if separate else state["validators"]
        threshold = (2 * len(members)) // 3 + 1
        _object(approvals, label=f"{role} approvals")
        if (not separate and (self.expandable_validator_roster or "test_federation" in self._genesis)
                and len(approvals) > threshold):
            raise LedgerError("expandable roster certificates carry exactly one validator quorum")
        if not threshold <= len(approvals) <= len(members):
            raise LedgerError(f"{threshold} distinct {role} approvals are required")
        if separate and "panel_recovery" in self._genesis.get("continuity_test", {}):
            office = state["founder_authority"]["continuity"]
            vacant = (office["dispute"] or {}).get("losses", ()) if "vacancies" not in office else office["vacancies"]
            if any(name in approvals for name in vacant):
                raise LedgerError("vacant governor cannot vote")
        for member, signatures in approvals.items():
            if member not in members:
                raise LedgerError(f"unknown {role}")
            self._authorize(members[member], signatures, message,
                            state["retired_families"] if retirement is None else retirement,
                            exclude_retired=retirement is not None)

    def _policy_ready(self, policy: dict, retired: set[str]) -> bool:
        active = {self._family(name) for name in policy["keys"]} - retired
        return len(active) >= policy["threshold"]

    def _account_ready(self, account: dict, retired: set[str]) -> bool:
        recovery = account.get("recovery")
        return self._policy_ready(account["policy"], retired) or (
            recovery is not None and self._policy_ready(recovery, retired)
        )

    def _retirement(self, family: str, state: dict) -> list[str]:
        families = {self._family(name) for name in self._admitted_algorithms(state)}
        retired = state["retired_families"]
        if type(family) is not str:
            raise LedgerError("unknown cryptographic family")
        if family in retired:
            raise LedgerError("invalid or repeated retirement")
        if family not in families:
            raise LedgerError("unknown cryptographic family")
        next_retired = sorted([*retired, family])
        if "retirement_rule" in self._genesis and len(families.difference(next_retired)) < 2:
            raise LedgerError("retirement must leave at least two signature families")
        if "research_reserve" in self._genesis or "governors" in state or "native_fees" in self._genesis:
            excluded = set(next_retired)
            for policy in state.get("governors", {}).values():
                if not self._policy_ready(policy, excluded):
                    raise LedgerError("every governor policy must retain its threshold after retirement")
            for policy in state["validators"].values():
                if not self._policy_ready(policy, excluded):
                    raise LedgerError("every validator policy must retain its threshold after retirement")
            for account in state["accounts"].values():
                if account["balance"] > 0 and not self._account_ready(account, excluded):
                    raise LedgerError("a funded account would lose both spend and recovery thresholds")
            fees = self._genesis.get("native_fees")
            if (fees is not None and (fees["transfer"] or fees["registration"])
                    and not self._account_ready(state["accounts"][fees["collector"]], excluded)):
                raise LedgerError("fee collector would lose both spend and recovery thresholds")
        return next_retired

    def governance_retired_families(self, family: str) -> list[str]:
        """Return the signature exclusions for an operator's retirement approval."""
        retired = self._state["retired_families"]
        next_retired = self._retirement(family, self._state)
        return next_retired if "retirement_rule" in self._genesis else list(retired)

    def _ensure_distinct_keys(self, state: dict, policy: dict, *, account: str | None = None,
                              validator: str | None = None, governor: str | None = None,
                              recovery: bool = False) -> None:
        proposed = set(policy["keys"].values())
        if "founder_authority" in state:
            from .founder_authority import protect_role_keys
            protect_role_keys(state, proposed)
        if self.governed_roster:
            from . import native_committee_handoff
            from .dynamic_sov_roster import REVIEWERS

            if any(proposed.intersection(current["keys"].values()) for current in state[REVIEWERS].values()):
                raise LedgerError("key is reserved for independent roster review")
            entropy = state.get(native_committee_handoff.FIELD, {}).get(native_committee_handoff.REVIEWERS, {})
            if any(proposed.intersection(current["keys"].values()) for current in entropy.values()):
                raise LedgerError("key is reserved for independent committee entropy review")
            if state_pages.VALIDATOR_RESERVATIONS in state:
                from .validator_registry_governance import protect_keys

                protect_keys(state, proposed, validator)
        if "monetary_constitution" in self._genesis:
            from .monetary_constitution import check_credentials
            check_credentials(state, proposed, account)
        if "evolution_registry" in self._genesis and any(proposed.intersection(p["keys"].values())
                for p in self._genesis["evolution_registry"]["reviewers"].values()):
            raise LedgerError("key reserved for capability review")
        if "valueless_profile_progression" in self._genesis:
            from .profile_progression import review_keys

            if proposed & review_keys(self._genesis):
                raise LedgerError("key is reserved for separate profile review")
        if "revoked_validator_keys" in state:
            if {digest("revoked-validator-key", key) for key in proposed}.intersection(state["revoked_validator_keys"]):
                raise LedgerError("former validator credentials cannot be enrolled again")
        if "revoked_governor_keys" in state:
            if {digest("revoked-governor-key", key) for key in proposed}.intersection(state["revoked_governor_keys"]):
                raise LedgerError("former governor credentials cannot be enrolled again")
        for identity, current in state.get("governors", {}).items():
            if identity != governor and proposed & set(current["keys"].values()):
                raise LedgerError("key belongs to an independent governance policy")
        accounts = state["accounts"]
        if isinstance(accounts, (native_accounts.Accounts, native_accounts.Draft)):
            for key in proposed:
                owner = accounts.credential(key)
                if owner is not None and owner != (account, recovery):
                    role = "recovery" if owner[1] else "spending"
                    raise LedgerError(f"key belongs to an independent {role} policy")
        else:
            for identity, record in accounts.items():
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
        self._policy(policy, retired, expected_version=expected, admitted=self._admitted_algorithms(state))
        if policy["threshold"] < account["policy"]["threshold"]:
            raise LedgerError("authorization threshold downgrade")
        if prepare:
            active = {self._family(name) for name in self._active_algorithms(state)}
            if {self._family(name) for name in policy["keys"]} != active:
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
        if kind == "potential_test_action" and "potential_research" not in self._genesis:
            raise LedgerError("unknown transaction kind")
        if type(kind) is not str or kind not in _KINDS:
            raise LedgerError("unknown transaction kind")
        self._check_federation_kind(kind)
        _identifier(actor, "actor")
        _integer(valid_for, 1, 100_000, "validity window")
        if kind in _GOVERNANCE:
            if actor != "governance":
                raise LedgerError("governance actor required")
            nonce, version = self._state["governance_nonce"], self._state["epoch"]
        elif kind == FOUNDER_DECISION:
            authority = self._state.get("founder_authority")
            if authority is None or actor != authority["identity"]:
                raise LedgerError("this decision requires the enrolled founder identity")
            nonce, version = authority["nonce"], authority["generation"]
        elif kind == "register":
            nonce, version = 0, 1
        else:
            if actor not in self._state["accounts"]:
                raise LedgerError("unknown account")
            record = self._state["accounts"][actor]
            nonce, version = record["nonce"], record["policy"]["version"]
        _integer(self.height + valid_for, 1, label="expiry height")
        fees = self._genesis.get("native_fees")
        if kind in _PAYMENTS and fees is not None:
            operation = "transfer" if kind == "transfer" else "registration"
            payload = dict(_object(payload, label="payment payload"))
            payload.setdefault("fee", fees[operation])
            mandate = self._state.get("founder_authority", {}).get("reserve_mandates", {}).get(actor)
            if kind == "transfer" and mandate is not None:
                payload.setdefault("reserve_mandate", mandate["id"])
        if kind == _CAPACITY_BATCH:
            if fees is None or native_accounts.reservation(self._state) is None:
                raise LedgerError("sponsored account batches require governed native account state and fees")
            payload = dict(_object(payload, label="sponsored account batch"))
            payload.setdefault("fee", fees["registration"])
        governed_spend = "monetary_constitution" in self._genesis and kind in (
            "treasury_disbursement", "commission_contribution", "grow_commission_pages", "fund_contributions",
            "commission_instrument", "cancel_instrument")
        if governed_spend or kind in ("reward_contribution", "attest_monetary_time", "budget_disbursement"):
            payload = dict(_object(payload, label="parent-bound monetary intent"))
            payload.setdefault("parent", self.tip)
        if kind == "compute":
            from sovereign_compute import native

            payload = dict(_object(payload, label="Compute payload"))
            fee = native.required_fee(self.compute_config(), payload, economic="economic_delegation" in self._genesis)
            if _integer(payload.setdefault("fee", fee), label="Compute fee") != fee:
                raise LedgerError("signed Compute fee differs from the genesis schedule")
        return deepcopy({"protocol": PROTOCOL, "chain_id": self.chain_id, "kind": kind, "actor": actor,
                         "nonce": nonce, "policy_version": version, "valid_until": self.height + valid_for,
                         "payload": payload})

    def _governance_policy(self, state: dict, kind: str, payload: dict) -> tuple[list[str] | None, dict | Plan | None]:
        retired = state["retired_families"]
        if self.governed_roster:
            from . import dynamic_sov_roster

            if kind == SOV_DYNAMIC_ROSTER_OPERATION:
                return None, dynamic_sov_roster.plan(self, state, payload)
            if kind in dynamic_sov_roster.LEGACY_OPERATIONS:
                raise LedgerError("this roster requires the independently reviewed transition")
        elif kind == SOV_DYNAMIC_ROSTER_OPERATION:
            raise LedgerError("the dynamic SOV roster profile is not enrolled")
        if kind in ("commission_instrument", "cancel_instrument"):
            from . import frontier_institution
            return None, frontier_institution.requirements(self, state, kind, payload)
        if kind == "grow_commission_pages":
            from .active_commissions import growth
            growth(self, state, payload)
            return None, None
        if kind == "commission_contribution":
            if "frontier_institution" in self._genesis:
                raise LedgerError("the amended institution requires an explicitly typed funded instrument")
            from . import omega_reserve

            if "monetary_constitution" in self._genesis and payload.get("parent") != self.tip:
                raise LedgerError("governed contribution commission requires the certified parent")
            omega_reserve.check_commission(self._genesis, state, payload, self.height + 1)
            if payload.get("funding") == "sponsored":
                return None, state["accounts"][self._genesis["contribution_pool"]["account"]]["policy"]
            return None, None
        if kind == "admit_capability":
            from .evolution_registry import requirements
            return None, requirements(self, state, payload)
        if kind in ("treasury_disbursement", "budget_disbursement"):
            from .monetary_treasury import requirements
            return None, requirements(self, state, payload, kind)
        if kind == "advance_profile":
            from .profile_progression import requirements

            return None, requirements(self, state, payload)
        if kind == "retire_family":
            _object(payload, {"family"}, "retirement payload")
            next_retired = self._retirement(payload["family"], state)
            return (next_retired if "retirement_rule" in self._genesis else None), None
        if kind == "admit_reserve":
            _object(payload, {"algorithm"}, "reserve admission payload")
            if ("research_reserve" not in self._genesis or state["admitted_reserves"]
                    or payload["algorithm"] != RESEARCH_RESERVE_ALGORITHM):
                raise LedgerError("reserve admission is unavailable for this chain state")
            # A scalable Shor capability couples Ed25519 and RSA.
            if retired != ["elliptic-curve"]:
                raise LedgerError("research RSA reserve requires prior elliptic-curve retirement")
            return retired, None
        if kind in _GOVERNOR_CHANGES:
            if "governors" not in state:
                raise LedgerError("this genesis has no separate governance committee")
            rotating = kind == "rotate_governor"
            fields = {"governor", "policy"} if rotating else {"outgoing", "incoming", "policy"}
            if not rotating and "omega_reserve" in self._genesis:
                fields.add("affiliation")
            _object(payload, fields, "governor change payload")
            name = _identifier(payload["governor" if rotating else "outgoing"], "governor")
            if name not in state["governors"]:
                raise LedgerError("unknown governor")
            if rotating and "panel_recovery" in self._genesis.get("continuity_test", {}):
                office = state["founder_authority"]["continuity"]
                if name in office.get("vacancies", ()):
                    raise LedgerError("vacant governor cannot rotate")
            if not rotating:
                incoming = _identifier(payload["incoming"], "incoming governor")
                if (incoming == "governance" or incoming in state["governors"] or incoming in state["validators"]
                        or incoming in state["accounts"] or incoming in state["retired_governors"]
                        or incoming in state.get("retired_validators", ())
                        or incoming in state.get(state_pages.VALIDATOR_RESERVATIONS, {})):
                    raise LedgerError("incoming governor requires a fresh independent identity")
                if "omega_reserve" in self._genesis:
                    from .omega_reserve import check_successor

                    check_successor(self._genesis, state, payload)
            old, new = state["governors"][name], payload["policy"]
            self._policy(new, retired, expected_version=old["version"] + 1 if rotating else 1,
                         admitted=self._admitted_algorithms(state))
            if new["threshold"] < old["threshold"]:
                raise LedgerError("governance threshold downgrade")
            self._ensure_distinct_keys(state, new, governor=name if rotating else None)
            return None, new
        if kind == "set_validator_payee":
            _object(payload, {"validator", "payee"}, "payout update")
            seat = _identifier(payload["validator"], "payout seat")
            if "validator_payees" not in state or seat not in state["validators"]:
                raise LedgerError("this chain or seat does not support validator compensation")
            self._check_payee(state, seat, payload["payee"])
            return None, state["accounts"][payload["payee"]]["policy"]
        if kind == "add_validator":
            limit = self.validator_roster_limit
            if limit is None or len(state["validators"]) >= limit:
                raise LedgerError("validator expansion is unavailable at this head")
            _object(payload, {"incoming", "policy", "parent"}, "validator admission payload")
            if payload["parent"] != self.tip:
                raise LedgerError("validator admission requires its exact certified parent")
            incoming = _identifier(payload["incoming"], "incoming validator")
            if (incoming == "governance" or incoming in state["accounts"] or incoming in state["validators"]
                    or incoming in state["governors"] or incoming in state["retired_validators"]
                    or incoming in state["retired_governors"]):
                raise LedgerError("incoming validator requires a fresh identity")
            new = payload["policy"]
            self._policy(new, retired, expected_version=1, admitted=PQ_ONLY_ALGORITHMS)
            self._ensure_distinct_keys(state, new)
            return None, new
        if kind == "retire_validator":
            if (self._genesis.get("validator_capacity") not in (EXPANDED_TEST_PROFILE, COMPONENT_TEST_PROFILE)
                    or len(state["validators"]) <= VALIDATORS):
                raise LedgerError("validator contraction is unavailable at this head")
            _object(payload, {"outgoing", "parent"}, "validator retirement payload")
            if payload["parent"] != self.tip:
                raise LedgerError("validator retirement requires its exact certified parent")
            if _identifier(payload["outgoing"], "outgoing validator") not in state["validators"]:
                raise LedgerError("outgoing validator is not in the active set")
            return None, None
        if kind == "replace_validator":
            if "validator_membership" not in self._genesis:
                raise LedgerError("validator replacement is unavailable under this genesis")
            fields = {"outgoing", "incoming", "policy"}
            if "validator_payees" in state:
                fields.add("payee")
            _object(payload, fields, "validator replacement payload")
            outgoing = _identifier(payload["outgoing"], "outgoing validator")
            incoming = _identifier(payload["incoming"], "incoming validator")
            if outgoing not in state["validators"]:
                raise LedgerError("outgoing validator is not in the active set")
            if "validator_payees" in state:
                self._check_payee(state, outgoing, payload["payee"])
                if payload["payee"] != state["validator_payees"][outgoing]:
                    raise LedgerError("seat replacement preserves its payee until a separately approved payout change")
            if (incoming in state["validators"] or incoming in state["accounts"]
                    or incoming in state.get("governors", {}) or incoming in state.get("retired_governors", ())
                    or incoming in state["retired_validators"] or incoming == "governance"):
                raise LedgerError("incoming validator requires a fresh identity")
            new = payload["policy"]
            old = state["validators"][outgoing]
            self._policy(new, retired, expected_version=1, admitted=self._admitted_algorithms(state))
            active_old = {name for name in old["keys"] if self._family(name) not in retired}
            if set(new["keys"]) != active_old or new["threshold"] != old["threshold"]:
                raise LedgerError("membership handover must preserve the eligible suites and threshold of its seat")
            self._ensure_distinct_keys(state, new)
            return None, new
        _object(payload, {"validator", "policy"}, "validator rotation payload")
        validator = _identifier(payload["validator"], "validator")
        if validator not in state["validators"]:
            raise LedgerError("unknown validator")
        old, new = state["validators"][validator], payload["policy"]
        self._policy(new, retired, expected_version=old["version"] + 1,
                     admitted=self._admitted_algorithms(state))
        if new["threshold"] < old["threshold"]:
            raise LedgerError("authorization threshold downgrade")
        self._ensure_distinct_keys(state, new, validator=validator)
        return None, new

    def _check_payee(self, state, seat, payee, *, genesis=None):
        genesis = self._genesis if genesis is None else genesis
        name = _identifier(payee, "validator payee")
        if name == genesis.get("omega_reserve", {}).get("account"):
            raise LedgerError("reserve cannot receive validator compensation")
        if "monetary_constitution" in genesis:
            from .monetary_constitution import allocated_roles
            if name in allocated_roles(genesis):
                raise LedgerError("allocated custody cannot receive validator compensation")
        if name == genesis.get("omega_treasury", {}).get("account"):
            raise LedgerError("treasury cannot be designated as a validator payee")
        founder = genesis.get("founder_authority")
        if founder is not None:
            from .founder_continuity import SCHEMA as CHARTERED_FOUNDER, ATOMIC

            if founder["schema"] in (CHARTERED_FOUNDER, ATOMIC) and name in founder["allocation_accounts"].values():
                raise LedgerError("constitutional allocation accounts cannot receive validator compensation")
        if (name not in state["accounts"] or name == genesis["native_fees"]["collector"]
                or any(other != seat and value == name for other, value in state["validator_payees"].items())
                or not self._account_ready(state["accounts"][name], set(state["retired_families"]))):
            raise LedgerError("governed payout needs an existing, distinct and spendable account")

    def split_fee(self, state, fee):
        """Compute exact fee credits and advance the payout cursor in caller-owned state."""
        collector = self._genesis["native_fees"]["collector"]
        if "validator_payees" not in state:
            return {collector: fee}
        if "evolution_registry" in state:
            from . import validator_compensation

            if validator_compensation.implementation(state) == validator_compensation.SUCCESSOR:
                return {collector: fee}
        seats = sorted(state["validator_payees"])
        bps = self._genesis["validator_economics"]["share_bps"]
        reward, state["fee_fraction"] = divmod(fee * bps + state["fee_fraction"], 10_000)
        base, remainder = divmod(reward, len(seats))
        cursor = state["reward_cursor"]
        credits = {collector: fee - reward}
        for index, seat in enumerate(seats):
            payee = state["validator_payees"][seat]
            credits[payee] = base + int((index - cursor) % len(seats) < remainder)
        state["reward_cursor"] = (cursor + remainder) % len(seats)
        return credits

    def governance_requirements(self, body: dict) -> dict:
        """Check unsigned governance intent against the pinned current head."""
        _object(body, _TX_FIELDS, "governance transaction body")
        kind = body["kind"]
        if type(kind) is not str or kind not in _GOVERNANCE or body["actor"] != "governance":
            raise LedgerError("invalid governance operation")
        expiry = _integer(body["valid_until"], label="expiry height")
        expected = self.transaction(kind, "governance", body["payload"], valid_for=expiry - self.height)
        if canonical(body) != canonical(expected):
            raise LedgerError("governance body does not match the certified state")
        retired, replacement = self._governance_policy(self._state, kind, body["payload"])
        approvers = self._state.get("governors", self._state["validators"])
        requirements = {
            "excluded_families": self._state["retired_families"] if retired is None else retired,
            "validators": approvers, "quorum": (2 * len(approvers)) // 3 + 1,
            "possession_policy": replacement,
        }
        if "governors" in self._state:
            requirements["approval_role"] = "governor"
        if kind == "admit_capability":
            from .upgrade_review import BINDING

            if BINDING in body["payload"]:
                selected = body["payload"][BINDING]
                requirements.update(validators={name: approvers[name] for name in selected}, quorum=len(selected))
        if kind == SOV_DYNAMIC_ROSTER_OPERATION:
            from . import native_committee_handoff
            from .dynamic_sov_roster import REVIEWERS

            requirements.update(possession_policy=replacement.possession_policy,
                                payee_consent_policy=replacement.payee_policy,
                                next_validators=replacement.validators,
                                independent_reviewers=self._state[REVIEWERS])
            if replacement.prior_possession_policy is not None:
                requirements["prior_possession_policy"] = replacement.prior_possession_policy
            if body["payload"]["change"]["kind"] == native_committee_handoff.COMMIT:
                requirements["entropy_reviewers"] = self._state[native_committee_handoff.FIELD][
                    native_committee_handoff.REVIEWERS
                ]
        return deepcopy(requirements)

    def _fee_sponsor(self, state, actor, sponsorship, fee):
        _object(sponsorship, {"account", "nonce", "policy_version"}, "fee sponsorship")
        payer = _identifier(sponsorship["account"], "fee sponsor")
        if payer == self._genesis.get("contribution_pool", {}).get("account"):
            raise LedgerError("sponsored contribution pool cannot sponsor native fees")
        if payer == self._genesis.get("omega_reserve", {}).get("account"):
            raise LedgerError("reserve cannot sponsor native fees")
        if "monetary_constitution" in self._genesis:
            from .monetary_treasury import budgets
            if payer in budgets(self._genesis).values():
                raise LedgerError("a governed budget cannot act as a fee sponsor")
        if payer == self._genesis.get("omega_treasury", {}).get("account"):
            raise LedgerError("treasury cannot act as a fee sponsor")
        if "founder_authority" in state:
            if payer in state["founder_authority"]["institutional_accounts"]:
                raise LedgerError("institutional capital cannot be used as a third-party fee sponsor")
        if payer == actor or payer not in state["accounts"]:
            raise LedgerError("fee sponsor must be a distinct registered account")
        record = state["accounts"][payer]
        nonce = _integer(sponsorship["nonce"], 0, MAX_INT - 1, "fee sponsor nonce")
        version = _integer(sponsorship["policy_version"], 1, MAX_INT - 1, "fee sponsor policy version")
        if nonce != record["nonce"] or version != record["policy"]["version"]:
            raise LedgerError("stale fee sponsor nonce or policy version")
        if record["balance"] < fee:
            raise LedgerError("insufficient fee sponsor balance")
        return record

    def _payment(self, state: dict, kind: str, actor: str, payload: dict) -> tuple[str, int, int, dict | None]:
        fees = self._genesis.get("native_fees")
        retired = state["retired_families"]
        if kind == "sponsor_account":
            if fees is None:
                raise LedgerError("sponsored registration requires a genesis fee policy")
            _object(payload, {"account", "amount", "fee", "policy"}, "sponsored registration payload")
            recipient = _identifier(payload["account"], "new account")
            if "founder_authority" in state:
                from .founder_authority import protects_identity
                if protects_identity(state, recipient):
                    raise LedgerError("account identity is reserved for constitutional founder authority")
            if (recipient == "governance" or recipient in state["accounts"] or recipient in state["validators"]
                    or recipient in state.get("retired_validators", ()) or recipient in state.get("governors", {})
                    or recipient in state.get("retired_governors", ())
                    or recipient in state.get(state_pages.VALIDATOR_RESERVATIONS, {}) or len(state["accounts"]) >= self.account_capacity):
                raise LedgerError("sponsored registration requires a fresh account within capacity")
            new_policy = payload["policy"]
            self._policy(new_policy, retired, expected_version=1, admitted=self._admitted_algorithms(state))
            self._ensure_distinct_keys(state, new_policy)
            fee = fees["registration"]
            amount = _integer(payload["amount"], label="initial funding")
        else:
            fields = {"to", "amount"} if fees is None else {"to", "amount", "fee"}
            if fees and fees.get("sponsorship") == FEE_SPONSORSHIP and "fee_sponsor" in payload:
                fields.add("fee_sponsor")
            if actor in state.get("founder_authority", {}).get("reserve_mandates", {}):
                fields.add("reserve_mandate")
            funding = state.get("validator_roster_budget_continuity")
            settles_roster = funding is not None and actor == funding["reserve"] and "roster_liability" in payload
            if settles_roster:
                from . import roster_funding

                fields.add(roster_funding.PAYMENT_FIELD)
            _object(payload, fields, "transfer payload")
            if settles_roster:
                roster_funding.check_target(funding, payload, self.height + 1)
            recipient = _identifier(payload["to"], "recipient")
            if recipient not in state["accounts"]:
                raise LedgerError("invalid recipient or transfer proof")
            if (fees is not None or "research_reserve" in self._genesis) and not self._account_ready(
                    state["accounts"][recipient], set(retired)):
                raise LedgerError("recipient has no available spend or recovery threshold")
            new_policy = None
            fee = 0 if fees is None else fees["transfer"]
            amount = _integer(payload["amount"], 1, label="amount")
        if fees is not None:
            if _integer(payload["fee"], label="signed fee") != fee:
                raise LedgerError("signed fee differs from genesis policy")
            if fee and not self._account_ready(state["accounts"][fees["collector"]], set(retired)):
                raise LedgerError("fee collector has no available spend or recovery threshold")
        debit = amount + fee
        if "fee_sponsor" in payload:
            self._fee_sponsor(state, actor, payload["fee_sponsor"], fee)
            debit = amount
        if state["accounts"][actor]["balance"] < debit:
            raise LedgerError("insufficient balance")
        return recipient, amount, fee, new_policy

    def _check_federation_kind(self, kind):
        if "test_federation" in self._genesis:
            if "evolution_registry" in self._genesis and kind in {"admit_capability", "replace_governor"}:
                return
            if kind not in FEDERATION_KINDS and kind not in {"transfer", "compute"}:
                raise LedgerError("the fixed TEST federation only admits payments, Compute and domain transitions")
        elif kind in FEDERATION_KINDS:
            raise LedgerError("domain transitions require a TEST federation genesis")

    def _apply(self, state: dict, item: dict, height: int) -> None:
        _object(item, {"body", "signatures", "proof", "approvals"}, "transaction envelope")
        body = _object(item["body"], _TX_FIELDS, "transaction body")
        _integer(body["protocol"], PROTOCOL, PROTOCOL, "protocol")
        if body["chain_id"] != self.chain_id:
            raise LedgerError("transaction belongs to another chain")
        kind = body["kind"]
        if type(kind) is not str or kind not in _KINDS:
            raise LedgerError("unknown transaction kind")
        self._check_federation_kind(kind)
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

        if kind == "potential_test_action":
            from . import potential_research
            potential_research.apply(self, state, item, height)
            return
        institutional = False
        if kind == FOUNDER_DECISION:
            if "founder_authority" not in state:
                raise LedgerError("founder authority is not enrolled for this chain")
            from . import founder_authority
            founder_authority.apply(self, state, self._genesis, _GOVERNANCE, item, height)
            return
        if "founder_authority" in state:
            from . import founder_authority
            protected = state["founder_authority"]["institutional_accounts"]
            institutional = founder_authority.consume(self, state, item, height, governed=kind in _GOVERNANCE,
                                                      institutional=protected)
            if kind in ("replace_validator", "replace_governor", "add_validator"):
                incoming = payload.get("incoming")
            else:
                incoming = actor
            if founder_authority.protects_identity(state, incoming):
                raise LedgerError("identity is reserved for constitutional founder authority")

        if (actor == self._genesis.get("contribution_pool", {}).get("account")
                and kind not in ("rotate", "recover", "set_recovery", "clear_recovery")):
            raise LedgerError("pool expenditure requires a sponsored governance commission")
        if actor == self._genesis.get("omega_reserve", {}).get("account"):
            raise LedgerError("reserve account cannot sign native transactions")
        if kind in _GOVERNANCE:
            if actor != "governance" or item["signatures"]:
                raise LedgerError("invalid governance envelope")
            if nonce != state["governance_nonce"] or version != state["epoch"]:
                raise LedgerError("stale governance nonce or epoch")
            exclusions, replacement = self._governance_policy(state, kind, payload)
            self._quorum(state, item["approvals"], message, retirement=exclusions, governance=True)
            if kind == SOV_DYNAMIC_ROSTER_OPERATION:
                from . import dynamic_sov_roster

                dynamic_sov_roster.apply(self, state, item, replacement)
            elif kind in ("commission_instrument", "cancel_instrument"):
                from . import frontier_institution
                if replacement is not None:
                    self._authorize(replacement, item["proof"], proof_message(body), retired)
                elif item["proof"]:
                    raise LedgerError("original endowment instrument takes governance authorizations only")
                if kind == "commission_instrument":
                    frontier_institution.issue(self, state, item, height)
                else:
                    frontier_institution.resolve(self, state, item, height, expired=False)
            elif kind == "grow_commission_pages":
                if item["proof"]:
                    raise LedgerError("storage expansion takes governance approvals only")
                state["omega_reserve"]["active_pages"] = payload["pages"]
            elif kind == "commission_contribution":
                from . import omega_reserve

                if payload.get("funding") == "sponsored":
                    from . import contribution_pool
                    self._authorize(replacement, item["proof"], proof_message(body), retired)
                elif item["proof"]:
                    raise LedgerError("commission takes governance approvals only")
                omega_reserve.issue(self._genesis, state, payload, item["approvals"], height)
                if payload.get("funding") == "sponsored":
                    contribution_pool.escrow(self, state, item, height)
            elif kind == "admit_capability":
                from .evolution_registry import activate
                from .upgrade_review import check_signers
                check_signers(state, payload, item["approvals"])
                self._authorize(replacement, item["proof"], proof_message(body), retired, all_keys=True)
                activate(self, state, payload)
            elif kind in ("treasury_disbursement", "budget_disbursement"):
                from .monetary_treasury import source_account
                self._authorize(replacement, item["proof"], proof_message(body), retired)
                treasury = source_account(self._genesis, kind, payload)
                state["accounts"][treasury]["balance"] -= payload["amount"]
                state["accounts"][payload["recipient"]]["balance"] += payload["amount"]
            elif kind == "advance_profile":
                from .profile_progression import activate

                self._authorize(replacement, item["proof"], proof_message(body), retired, all_keys=True)
                activate(self, state, payload, height)
            elif kind == "retire_family":
                if item["proof"]:
                    raise LedgerError("retirement takes no proof")
                next_retired = sorted([*retired, payload["family"]])
                authority = state.get("founder_authority")
                if authority is not None and not self._policy_ready(authority["policy"], set(next_retired)):
                    raise LedgerError("signature retirement would disable constitutional founder authority")
                state["retired_families"] = next_retired
            elif kind == "admit_reserve":
                if item["proof"]:
                    raise LedgerError("reserve admission takes no proof")
                state["admitted_reserves"] = [payload["algorithm"]]
            elif kind == "set_validator_payee":
                self._authorize(replacement, item["proof"], proof_message(body), retired, all_keys=True)
                state["validator_payees"][payload["validator"]] = payload["payee"]
            elif kind in _GOVERNOR_CHANGES:
                self._authorize(replacement, item["proof"], proof_message(body), retired, all_keys=True)
                if kind == "replace_governor":
                    outgoing = payload["outgoing"]
                    old = state["governors"].pop(outgoing)
                    state["retired_governors"] = sorted([*state["retired_governors"], outgoing])
                    incoming = payload["incoming"]
                    if "omega_reserve" in self._genesis:
                        state["omega_reserve"]["governor_successors"][incoming] = payload["affiliation"]
                else:
                    incoming = payload["governor"]
                    old = state["governors"][incoming]
                removed = set(old["keys"].values()) - set(replacement["keys"].values())
                revoked = {digest("revoked-governor-key", key) for key in removed}
                state["revoked_governor_keys"] = sorted(revoked.union(state["revoked_governor_keys"]))
                state["governors"][incoming] = deepcopy(replacement)
            elif kind == "add_validator":
                self._authorize(replacement, item["proof"], proof_message(body), retired, all_keys=True)
                state["validators"][payload["incoming"]] = deepcopy(replacement)
            elif kind == "retire_validator":
                if item["proof"]:
                    raise LedgerError("validator retirement takes no possession proof")
                outgoing = payload["outgoing"]
                old = state["validators"].pop(outgoing)
                state["retired_validators"] = sorted([*state["retired_validators"], outgoing])
                revoked = {digest("revoked-validator-key", key) for key in old["keys"].values()}
                state["revoked_validator_keys"] = sorted(revoked.union(state["revoked_validator_keys"]))
            else:
                self._authorize(replacement, item["proof"], proof_message(body), retired, all_keys=True)
                if kind == "replace_validator":
                    old = state["validators"].pop(payload["outgoing"])
                    state["retired_validators"] = sorted([*state["retired_validators"], payload["outgoing"]])
                    incoming = payload["incoming"]
                    if "validator_payees" in state:
                        del state["validator_payees"][payload["outgoing"]]
                        state["validator_payees"][incoming] = payload["payee"]
                else:
                    incoming = payload["validator"]
                    old = state["validators"][incoming]
                if "revoked_validator_keys" in state:
                    removed = set(old["keys"].values()) - set(replacement["keys"].values())
                    revoked = {digest("revoked-validator-key", key) for key in removed}
                    state["revoked_validator_keys"] = sorted(revoked.union(state["revoked_validator_keys"]))
                state["validators"][incoming] = deepcopy(replacement)
            state["governance_nonce"] += 1
            state["epoch"] += 1
            return

        if actor == "governance" or (item["approvals"] and not institutional):
            raise LedgerError("invalid account transaction envelope")
        if kind == "register":
            if "native_fees" in self._genesis:
                raise LedgerError("this chain requires funded sponsor authorization for registration")
            if actor in state.get("governors", {}) or actor in state.get("retired_governors", ()):
                raise LedgerError("account cannot reuse a current or former governor identity")
            if "retired_validators" in state and (actor in state["validators"] or actor in state["retired_validators"]):
                raise LedgerError("account cannot reuse a current or former validator identity")
            _object(payload, {"policy"}, "registration payload")
            if actor in state["accounts"] or len(state["accounts"]) >= self.account_capacity:
                raise LedgerError("account already exists or capacity reached")
            if nonce != 0 or version != 1 or item["proof"]:
                raise LedgerError("invalid registration version or proof")
            policy = payload["policy"]
            self._policy(policy, retired, expected_version=1, admitted=self._admitted_algorithms(state))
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
        custodial = "monetary_constitution" in self._genesis and kind in ("rotate", "recover", "set_recovery", "clear_recovery")
        if custodial:
            from . import monetary_constitution
            previous_credentials = monetary_constitution.public_credentials(account)
        if kind in FEDERATION_KINDS:
            from . import native_federation

            native_federation.apply(self, state, item)
        elif kind == "fund_contributions":
            from . import contribution_pool
            contribution_pool.fund(self, state, item, height)
        elif kind == "refund_sponsored_work":
            from . import contribution_pool
            if "frontier_institution" in self._genesis:
                from . import frontier_institution
                frontier_institution.resolve(self, state, item, height, expired=True)
            else:
                contribution_pool.refund(self, state, item, height)
        elif kind == "attest_monetary_time":
            from . import monetary_constitution
            monetary_constitution.advance(self, state, item)
        elif kind == "reward_contribution":
            from . import omega_reserve

            omega_reserve.reward(self, state, item, height)
        elif kind == _CAPACITY_BATCH:
            from . import native_enrollment

            native_enrollment.apply(self, state, item)
        elif kind in _PAYMENTS:
            recipient, amount, fee, new_policy = self._payment(state, kind, actor, payload)
            accounts = state["accounts"]
            sponsor = payload.get("fee_sponsor")
            payer_name = sponsor["account"] if sponsor is not None else actor
            if sponsor is not None:
                self._authorize(accounts[payer_name]["policy"], item["proof"], fee_sponsor_message(body), retired)
            elif new_policy is None:
                if item["proof"]:
                    raise LedgerError("invalid recipient or transfer proof")
            else:
                self._authorize(new_policy, item["proof"], proof_message(body), retired, all_keys=True)
            credits = self.split_fee(state, fee) if fee else {}
            # A draft may share untouched rows with its predecessor. Clone each
            # touched row once, including when payer, payee or recipient overlap.
            for name in {actor, payer_name, recipient, *credits}:
                if name in accounts:
                    accounts[name] = accounts[name].copy()
            account, payer = accounts[actor], accounts[payer_name]
            if sponsor is not None:
                payer["nonce"] += 1
            if new_policy is not None:
                accounts[recipient] = {"balance": 0, "nonce": 0, "policy": deepcopy(new_policy)}
                if "compute" in state:
                    accounts[recipient]["compute_id"] = len(accounts)
            account["balance"] -= amount
            payer["balance"] -= fee
            accounts[recipient]["balance"] += amount
            for payee, credit in credits.items():
                if credit and not self._account_ready(accounts[payee], set(retired)):
                    raise LedgerError("fee payout would strand funds in an inactive policy")
                accounts[payee]["balance"] += credit
        elif kind == "compute":
            from sovereign_compute import native

            native.apply(self, state, item, height)
            account = state["accounts"][actor]
        elif kind == "clear_recovery":
            _object(payload, set(), "recovery revocation payload")
            if item["proof"]:
                raise LedgerError("recovery revocation takes no proof")
            account.pop("recovery", None)
        else:
            self._replace_account_policy(state, account, body, item["proof"])
        if custodial:
            monetary_constitution.preserve_credentials(self._genesis, state, actor, previous_credentials)
        account["nonce"] += 1

    @property
    def requires_certified_time(self) -> bool:
        time = self._state.get("certified_time")
        return time is not None and time["activation_height"] is not None

    def _block_time(self, timestamp, slot, height):
        from . import certified_time

        previous = self._state["certified_time"]
        certified_time.body_time(self._genesis["certified_time"], previous["timestamp"], timestamp, slot)
        return {**previous, "timestamp": timestamp, "slot": slot, "height": height}

    def _execute(self, transactions: list, height: int, *, share_payment_rows=False, block_time=None) -> dict:
        if type(transactions) is not list or len(transactions) > MAX_TRANSACTIONS:
            raise LedgerError("invalid transaction list")
        if len(transactions) > 1 and any(isinstance(item, dict) and isinstance(item.get("body"), dict)
                                         and item["body"].get("kind") in ("advance_profile", "admit_capability", _CAPACITY_BATCH) for item in transactions):
            raise LedgerError("profile or batch admission must be certified in its own block")
        if len(transactions) > 1 and "test_federation" in self._genesis and any(
                type(item) is dict and type(item.get("body")) is dict
                and type(item["body"].get("kind")) is str and item["body"]["kind"] in FEDERATION_KINDS | {"replace_governor"}
                for item in transactions):
            raise LedgerError("each domain transition requires its own certified block")
        if len(transactions) > 1 and any(isinstance(item, dict) and isinstance(item.get("body"), dict)
                                         and item["body"].get("kind") in ("attest_monetary_time", "commission_contribution", "reward_contribution",
                                                                          "commission_instrument", "cancel_instrument")
                                         for item in transactions):
            raise LedgerError("each reserve authorization must be certified in its own block")
        if len(transactions) > 1:
            has_compute = any(type(item) is dict and type(item.get("body")) is dict
                              and item["body"].get("kind") == "compute" for item in transactions)
            if "native_batch" in self._genesis or has_compute:
                self.validate_native_batch(transactions)
        if len(transactions) > 1 and any(type(item) is dict and type(item.get("body")) is dict
                                         and item["body"].get("kind") == "admit_reserve" for item in transactions):
            raise LedgerError("reserve admission must be certified in its own block")
        if (len(transactions) > 1 and "continuity" in self._state.get("founder_authority", {})
                and any(type(item) is dict and type(item.get("body")) is dict
                        and item["body"].get("kind") == FOUNDER_DECISION for item in transactions)):
            raise LedgerError("chartered Founder decisions must be certified in their own block")
        if len(transactions) > 1 and any(type(item) is dict and type(item.get("body")) is dict
                                         and item["body"].get("kind") in ("replace_validator", "add_validator",
                                                                          "retire_validator", "set_validator_payee",
                                                                          SOV_DYNAMIC_ROSTER_OPERATION)
                                         for item in transactions):
            raise LedgerError("validator roster and payee changes require their own block")
        if len(transactions) > 1 and "founder_authority" in self._genesis:
            from .founder_authority import ACTIVATE_SUCCESSOR

            for item in transactions:
                body = item.get("body") if type(item) is dict else None
                if type(body) is dict and body.get("kind") == FOUNDER_DECISION:
                    payload = body.get("payload")
                    if type(payload) is dict and payload.get("decision") == ACTIVATE_SUCCESSOR:
                        raise LedgerError("operational deployment must be certified in its own block")
        if isinstance(self._state["accounts"], native_accounts.Accounts):
            candidate = deepcopy(self._state)
            candidate["accounts"] = self._state["accounts"].draft()
        elif share_payment_rows and self._genesis.get("round_protocol") == SUSTAINED_ROUND_PROFILE and all(
                type(item) is dict and type(item.get("body")) is dict
                and item["body"].get("kind") in ("transfer", "sponsor_account") for item in transactions):
            candidate = deepcopy({key: value for key, value in self._state.items() if key != "accounts"})
            candidate["accounts"] = self._state["accounts"].copy()
        else:
            candidate = deepcopy(self._state)
        if "validator_roster_policy" in candidate:
            from . import dynamic_roster_policy

            candidate[dynamic_roster_policy.FIELD] = dynamic_roster_policy.effective(
                candidate[dynamic_roster_policy.FIELD], height,
            )
        civil = "monetary_constitution" in self._genesis
        if civil:
            from . import monetary_constitution
        from . import monetary_treasury
        treasuries = list(monetary_treasury.budgets(self._genesis).values())
        if "omega_treasury" in self._genesis:
            treasuries.append(self._genesis["omega_treasury"]["account"])
        authority = candidate.get("founder_authority", {})
        if "continuity_test" in self._genesis or "opening_continuity" in self._genesis:
            from . import chartered_test
            if block_time is None:
                raise LedgerError("continuity TEST requires certified time")
            candidate["certified_time"] = block_time
            chartered_test.advance(authority, height, block_time["timestamp"])
        for item in transactions:
            previous = {name: candidate["accounts"][name]["balance"] for name in treasuries}
            protected_balances = {name: candidate["accounts"][name]["balance"]
                                  for name in authority.get("institutional_accounts", ())}

            # Execution reads the entering block's time. Exclusive governance
            # instead checks the exact state of the outgoing checkpoint.
            if (block_time is not None and type(item) is dict and type(item.get("body")) is dict
                    and item["body"].get("kind") == "compute"):
                candidate["certified_time"] = block_time
            self._apply(candidate, item, height)
            if "contribution_pool" in self._genesis:
                from . import contribution_pool
                contribution_pool.after(self._genesis, candidate, item["body"])
            if civil:
                monetary_constitution.apply_bounds(self._genesis, candidate, item["body"], height)
            if "omega_reserve" in self._genesis:
                from . import omega_reserve

                omega_reserve.check_balance(self._genesis, candidate)
            body = item["body"]
            if "validator_roster_budget_continuity" in candidate:
                from . import roster_funding

                roster_funding.account_for_transfer(candidate, body, height)
            if any(candidate["accounts"][name]["balance"] < balance and body["actor"] != name
                   for name, balance in protected_balances.items()):
                raise LedgerError("institutional capital cannot be debited through an indirect execution path")
            source = (monetary_treasury.source_account(self._genesis, body["kind"], body["payload"])
                      if body["kind"] in (monetary_treasury.KIND, monetary_treasury.BUDGET) else None)
            for name, balance in previous.items():
                monetary_treasury.enforce(name, balance, candidate, body, spending=name == source)
        if block_time is not None:
            candidate["certified_time"] = block_time
        if "continuity_test" in self._genesis or "opening_continuity" in self._genesis:
            chartered_test.finish(authority, height)
            if "opening_continuity" in self._genesis:
                from . import panel_recovery_test
                panel_recovery_test.validate_opening(self, candidate, self._genesis["opening_continuity"])
        if self.governed_roster:
            from .dynamic_sov_roster import verify_review_identities

            verify_review_identities(candidate)
        accounts = candidate["accounts"]
        if isinstance(accounts, native_accounts.Draft):
            accounts = candidate["accounts"] = accounts.freeze()
        elif native_accounts.reservation(candidate) is not None:
            accounts = candidate["accounts"] = native_accounts.Accounts.from_records(accounts)
        supply = (accounts.supply if isinstance(accounts, native_accounts.Accounts)
                  else sum(account["balance"] for account in accounts.values()))
        if "compute" in candidate:
            from sovereign_compute import native

            supply += native.locked_supply(candidate)
        expected_supply = self._supply
        if "potential_research" in self._genesis:
            from . import potential_research
            expected_supply = potential_research.expected_supply(candidate)
        if "test_federation" in candidate:
            from . import native_federation

            expected_supply = native_federation.local_supply(self._genesis, candidate)
        if supply != expected_supply:
            raise LedgerError("supply invariant violated")
        if self._genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE:
            _wire(candidate)
        return candidate

    def prepare_block(self, transactions: list, *, timestamp: int | None = None) -> dict:
        """Validate transactions and return an unsigned next-block proposal."""
        _wire(transactions)
        _integer(self.height + 1, 1, label="height")
        block_time = None
        if self.requires_certified_time:
            timestamp = _integer(timestamp, 1, label="certified block timestamp")
            slot = timestamp - self._genesis["certified_time"]["anchor"]
            block_time = self._block_time(timestamp, slot, self.height + 1)
        elif timestamp is not None:
            raise LedgerError("certified block time has not been activated")
        parent = self._state
        candidate = self._execute(transactions, self.height + 1, share_payment_rows=True, block_time=block_time)
        body = {"protocol": PROTOCOL, "chain_id": self.chain_id, "height": self.height + 1,
                "parent_hash": self.tip, "epoch": self._state["epoch"],
                "transactions": deepcopy(transactions), "state_root": self._owned_state_commitment(candidate)}
        if block_time is not None:
            body.update(timestamp=timestamp, slot=slot)
        _wire(body)
        encoded = canonical(body)
        if len(encoded) > self.block_body_budget:
            raise LedgerError("block proposal leaves no room for its certificate")
        self._proposal_execution = _ProposalExecution(parent, self.crypto, encoded, candidate)
        return body

    def _preview(self, body: dict) -> tuple[dict, dict]:
        _wire(body)
        timed = self.requires_certified_time
        _object(body, _BLOCK_FIELDS | {"timestamp", "slot"} if timed else _BLOCK_FIELDS, "block body")
        encoded = canonical(body)
        if len(encoded) > self.block_body_budget:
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
        block_time = self._block_time(body["timestamp"], body["slot"], body["height"]) if timed else None
        parent = self._state
        execution = self._proposal_execution
        if (execution is not None and execution.parent is parent and execution.crypto is self.crypto
                and execution.body == encoded):
            candidate = execution.candidate
            root = body["state_root"]
        else:
            candidate = self._execute(body["transactions"], body["height"], share_payment_rows=True, block_time=block_time)
            root = self._owned_state_commitment(candidate)
            if body["state_root"] != root:
                raise LedgerError("state commitment mismatch")
            self._proposal_execution = _ProposalExecution(parent, self.crypto, encoded, candidate)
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

    def finality_message(self, body):
        if "evolution_registry" in self._state:
            from .evolution_transitions import direct_message

            from .finality_construction import transcript

            return transcript(self._state, direct_message(self._state, body))
        return block_message(body)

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
        self._authorize(self._state["validators"][validator], vote["signatures"], self.finality_message(body),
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
        if "evolution_registry" in self._state:
            from .evolution_transitions import CONSENSUS_V2, proposer, uses

            if uses(self._state, "consensus", CONSENSUS_V2):
                required = proposer(self._state, body["height"])
                if required not in _object(block["certificate"], label="direct certificate"):
                    raise LedgerError("direct quorum finality requires the scheduled proposer's vote")
        self._quorum(self._state, block["certificate"], self.finality_message(body),
                     retirement=self._certificate_retirement(candidate))
        self._state = candidate
        self._proposal_execution = None
        self._height = body["height"]
        self._tip = receipt["block_hash"]
        return receipt
