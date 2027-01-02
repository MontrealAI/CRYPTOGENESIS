"""Proposal-bound round authorization for the disposable restored-reserve ledger."""

from types import MappingProxyType
from copy import deepcopy

from cryptogenesis.codec import MAX_INT, canonical, digest
from cryptogenesis.ledger import (
    FEDERATION_KINDS, FOUNDER_DECISION, Ledger, LedgerError, NATIVE_ROUND_PROFILES, PQ_ONLY_ALGORITHMS,
    SOV_DYNAMIC_ROSTER_OPERATION, SUSTAINED_ROUND_PROFILE, _object, block_message,
)
from cryptogenesis.node import NodeError, Store

from .prepared_pq import SUITES
from .native_signer import DeviceKey
from .restored_pq import RestoredLedger
from .round_transcript import DOMAIN, _Rules


PROFILE = "unified-pq-research-v1"
LIVE_MIGRATION_KINDS = frozenset({
    "transfer", "set_recovery", "clear_recovery", "rotate", "recover",
    "rotate_validator", "replace_validator", "admit_reserve", "retire_family",
})
STANDARD_LIVE_KINDS = (LIVE_MIGRATION_KINDS - {"admit_reserve"}) | {
    "commission_instrument", "cancel_instrument", "grow_commission_pages", "fund_contributions", "refund_sponsored_work", "attest_monetary_time", "commission_contribution", "reward_contribution", "budget_disbursement", "treasury_disbursement",
    "admit_capability", "advance_profile", "compute", "sponsor_account", "sponsor_accounts", "rotate_governor", "replace_governor", "set_validator_payee",
    "add_validator", "retire_validator", FOUNDER_DECISION,
} | FEDERATION_KINDS


def live_intents(ledger, proposal, *, standard, governed, certified_readback=False):
    transactions = _object(proposal, label="live proposal").get("transactions")
    if type(transactions) is not list or not transactions:
        raise LedgerError("live finality requires one or more authenticated intents")
    ledger.validate_native_batch(transactions)
    kinds = STANDARD_LIVE_KINDS if standard else LIVE_MIGRATION_KINDS if governed else {"transfer"}
    if standard and "potential_research" in ledger.genesis:
        kinds = kinds | {"potential_test_action"}
    # Dynamic financial rosters remain readback-only. The explicitly enrolled
    # TEST committee uses live intake with pinned component transport.
    if standard and (ledger.committee_test or certified_readback and ledger.dynamic_sov_roster):
        kinds = kinds | {SOV_DYNAMIC_ROSTER_OPERATION}
    for item in transactions:
        body = _object(_object(item, label="live envelope").get("body"), label="live intent body")
        if type(body.get("kind")) is not str or body["kind"] not in kinds:
            raise LedgerError("intent is outside governed live admission")
    return transactions


class UnifiedLedger(RestoredLedger):
    _PROFILE = PROFILE
    _LAUNCH_PROFILES = MappingProxyType({PROFILE: SUITES})
    _ALLOW_VALIDATOR_REPLACEMENT = True

    def validate_vote(self, body, vote):
        super().validate_vote(body, vote)
        pair = self.authorization_suites(self.finality_retired_families(body))
        if set(vote["signatures"]) != set(pair):
            raise LedgerError("unified native vote must use the exact two-family route")

    def commit(self, block):
        _object(block, {"body", "certificate"}, "unified certified block")
        pair = self.authorization_suites(self.finality_retired_families(block["body"]))
        approvals = _object(block["certificate"], label="unified native certificate")
        if any(type(bundle) is not dict or set(bundle) != set(pair) for bundle in approvals.values()):
            raise LedgerError("unified native certificate must use the exact two-family route")
        return super().commit(block)


class StandardNativeLedger(Ledger):
    """The native peer's standard-only profile uses the ordinary ledger rules and certificates."""

    def __init__(self, genesis, crypto=None):
        if type(genesis) is not dict or genesis.get("round_protocol") not in NATIVE_ROUND_PROFILES:
            raise LedgerError("standard native peer requires its explicit genesis round profile")
        super().__init__(genesis, crypto)

    def authorization_suites(self, retired):
        return tuple(suite for suite in PQ_ONLY_ALGORITHMS if self._family(suite) not in retired)


class Routes(_Rules):
    """Keep one round journal per parent while deriving each exact pair from its candidate."""

    profile = PROFILE

    def __init__(self, ledger, proposals, *, outages=(), prepared_timeouts=False):
        if isinstance(ledger, StandardNativeLedger):
            self.profile = ledger.genesis["launch_profile"]
        elif not isinstance(ledger, UnifiedLedger):
            raise LedgerError("unified rules require a native round ledger")
        self.sustained = ledger.genesis.get("round_protocol") == SUSTAINED_ROUND_PROFILE
        if self.sustained:
            # A timeout at the greatest representable round cannot be advanced.
            self.round_limit = MAX_INT - 1
        self._configure(ledger, proposals, ledger.validator_count, (1, 2))
        self.anchor["roster"] = digest("unified-round-roster-v1", {
            "validators": self.state["validators"], "retired_families": self.state["retired_families"],
            "admitted_reserves": self.state.get("admitted_reserves", []),
        })
        self.routes = {commitment: self.route(ledger.finality_retired_families(proposal))
                       for commitment, proposal in zip(self.proposals, proposals, strict=True)}
        self.prepared_timeouts = self._prepared_timeout_routes() if prepared_timeouts else ()
        self.outages = frozenset(outages)
        if self.outages - ledger._SIGNATURE_SUITES.keys():
            raise LedgerError("an outage must identify an exact supported suite")

    def route(self, excluded):
        pair = self.ledger.authorization_suites(excluded)
        if len(pair) != 2 or len({self.ledger._family(suite) for suite in pair}) != 2:
            raise LedgerError("a unified signing route needs two distinct surviving families")
        return pair, excluded

    def _prepared_timeout_routes(self):
        # Timeouts can advance rounds. A proposal, vote, and native certificate
        # still need the exact route for their own fully authorized body.
        routes = [self.route(self.state["retired_families"])]
        families = {self.ledger._family(suite) for suite in self.ledger.active_algorithms}
        for family in sorted(families):
            try:
                route = self.route(self.ledger.governance_retired_families(family))
            except LedgerError:
                continue
            if all(route[0] != existing[0] for existing in routes):
                routes.append(route)
        return tuple(routes)

    def _packet_routes(self, packet):
        if packet["kind"] == "timeout":
            return self.prepared_timeouts or self.routes.values()
        proposal = packet["proposal"]
        if type(proposal) is not str or proposal not in self.routes:
            raise LedgerError("the packet must name a locally validated candidate")
        return (self.routes[proposal],)

    def authorize_packet(self, packet, message):
        signatures = _object(packet["signatures"], label="unified round signatures")
        policy = self.state["validators"][packet["validator"]]
        for pair, excluded in self._packet_routes(packet):
            if signatures.keys() == set(pair):
                self.ledger._authorize(policy, signatures, message, excluded, exclude_retired=True)
                return
        raise LedgerError("unified round requires the exact pair for the certified parent and candidate")

    def _available(self, keys, pair):
        return all(suite in keys and suite not in self.outages for suite in pair)

    def can_sign_proposal(self, keys, proposal):
        return self._available(keys, self.routes[proposal][0])

    def sign_packet(self, keys, packet, message):
        for pair, _ in self._packet_routes(packet):
            if self._available(keys, pair):
                return {suite: self._sign_round_key(keys[suite], message) for suite in pair}
        return None

    def _sign_round_key(self, key, message):
        if self.sustained and isinstance(key, DeviceKey):
            evidence = getattr(self, "device_evidence", None)
            if evidence is None:
                raise LedgerError("a sustained-round device requires the authenticated signing context")
            return key.sign(self.ledger.crypto, message, evidence=evidence)
        return self.ledger.crypto.sign(key, message)

    def verify(self, proof):
        _object(proof, {"round", "phase", "proposal", "signatures"}, "unified round proof")
        body = self.body(proof["round"], proof["phase"], proof["proposal"])
        approvals = _object(proof["signatures"], label="unified round approvals")
        pair, excluded = self.routes[proof["proposal"]]
        if any(type(bundle) is not dict or bundle.keys() != set(pair) for bundle in approvals.values()):
            raise LedgerError("round approvals must use the candidate's two-family route")
        self.ledger._quorum(self.state, approvals, DOMAIN + canonical(body), retirement=excluded)


class UnifiedStore(Store):
    """Reuse the normal durable vote and archive transactions with experimental keys."""

    _ledger_type = UnifiedLedger
    outages = frozenset()

    def _check_signing_keys(self):
        state = self.ledger._state
        policy = state["validators"].get(self.validator)
        if policy is None:
            raise NodeError("unified validator does not have a current signing policy")
        if self.signing_policy_version != policy["version"]:
            self.keys = self.wallet_resolver(deepcopy(policy), list(state["retired_families"]))
            self.signing_policy_version = policy["version"]

    def _finality_route(self, policy, retired):
        pair = self.ledger.authorization_suites(retired)
        if (len(pair) != 2 or any(suite not in self.keys or suite in self.outages
                                  or self.keys[suite].public_key != policy["keys"].get(suite) for suite in pair)):
            raise NodeError("unified native finality route is unavailable")
        return pair

    def _sign_vote(self, body, policy, retired):
        pair = self._finality_route(policy, retired)
        message = self.ledger.finality_message(body)
        return {suite: self.crypto.sign(self.keys[suite], message) for suite in pair}


class StandardNativeStore(UnifiedStore):
    _ledger_type = StandardNativeLedger

    def _sign_vote(self, body, policy, retired):
        if (self.ledger.genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
                or not any(isinstance(key, DeviceKey) for key in self.keys.values())):
            return super()._sign_vote(body, policy, retired)
        decision = getattr(self, "device_decision", None)
        if decision is None:
            raise NodeError("a sustained-round device requires the certified native decision")
        from cryptogenesis.finality_construction import COMPONENT, PREHASHED
        crypto = self.ledger._state.get("evolution_registry", {}).get("active", {}).get(COMPONENT, {})
        if crypto.get("implementation") == PREHASHED:
            raise NodeError("the reviewed financial device has no prehashed finality qualification")
        pair = self._finality_route(policy, retired)
        message = block_message(body)
        return {suite: self.keys[suite].sign(self.crypto, message, evidence=decision) for suite in pair}
