"""Detached browser admission for a commissioned native SOV network."""

from base64 import b64encode
from hmac import compare_digest
import re
from time import time

from . import codec, financial_gate, founder_continuity, history
from .ledger import LedgerError, PQ_ONLY_ALGORITHMS, PQ_ONLY_LAUNCH_PROFILE, SUSTAINED_ROUND_PROFILE
from .ledger import _identifier, _integer, _object


PROFILE = "sovereign.browser-network.v1"
REQUEST = "sovereign.browser-opening-request.v1"
OPENING = "sovereign.browser-public-opening.v1"
DOMAIN = b"SOVEREIGN/browser-public-opening/v1\x00"
PUBLIC_FIELDS = {"network", "activation_policy", "commissioning"}
RELEASE_FIELDS = {"source", "tree", "manifest_sha256"}
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")


def profile_pin(profile):
    return codec.digest(PROFILE, profile)


def opening_message(statement):
    return DOMAIN + codec.canonical(statement)


def test_network(ledger):
    genesis = ledger.genesis
    return (genesis.get("round_protocol") == SUSTAINED_ROUND_PROFILE
            and genesis.get("launch_profile") == PQ_ONLY_LAUNCH_PROFILE
            and genesis.get("native_asset", {}).get("symbol", "TEST") == "TEST"
            and "financial_authority" not in genesis)


def _verify_public(initial, inputs, now):
    from .wallet_network import PROFILE as NATIVE_PROFILE
    from qualification.financial_continuity import observation_time, verify_authority_signatures

    network, policy, commissioned = (inputs[name] for name in ("network", "activation_policy", "commissioning"))
    _object(network, {"schema", "chain_id", "genesis", "witness_policy",
                      "witness_pin", "minimum_height"}, "browser network")
    genesis = initial.genesis
    enrollment = genesis.get("founder_authority", {})
    if (initial.height != 0 or network["schema"] != NATIVE_PROFILE
            or network["chain_id"] != initial.chain_id or network["genesis"] != genesis
            or genesis.get("native_asset") != {"symbol": "SOV", "decimals": 9}
            or genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
            or genesis.get("launch_profile") != PQ_ONLY_LAUNCH_PROFILE or "native_fees" not in genesis
            or enrollment.get("schema") not in (founder_continuity.SCHEMA, founder_continuity.ATOMIC)):
        raise LedgerError("browser admission requires the exact sustained native SOV genesis")
    _object(policy, {"schema", "authorities", "founder", "monetary_terms"}, "browser activation policy")
    if (policy["schema"] != financial_gate.DYNASTY_POLICY
            or financial_gate.policy_pin(policy) != genesis.get("financial_authority")
            or policy["founder"] != {key: enrollment[key] for key in ("identity", "policy")}
            or policy["monetary_terms"]["allocation_accounts"] != enrollment["allocation_accounts"]):
        raise LedgerError("browser public-opening authority differs from native Genesis")
    authorities = _object(policy["authorities"], label="commissioning authorities")
    if (len(authorities) not in (4, 7) or enrollment["identity"] in authorities
            or set(authorities) & (set(initial.state["accounts"]) | set(genesis["validators"])
                                   | set(genesis.get("governors", {})))):
        raise LedgerError("browser admission requires the distinct founding authority roster")
    used = set()
    for name, entry in {**authorities, enrollment["identity"]: enrollment["policy"]}.items():
        _identifier(name, "browser opening authority")
        initial._policy(entry, initial.state["retired_families"], admitted=PQ_ONLY_ALGORITHMS)
        keys = set(entry["keys"].values())
        if used & keys:
            raise LedgerError("browser opening authorities reuse credentials")
        used.update(keys)
        if name != enrollment["identity"]:
            initial._ensure_distinct_keys(initial.state, entry)
    witness = network["witness_policy"]
    witness_keys = history.validate_policy(witness, network["witness_pin"], initial.crypto)
    if witness["chain_id"] != initial.chain_id or used & witness_keys:
        raise LedgerError("browser witnesses must be independent and bound to the same chain")
    if any(entry["threshold"] != 2 or set(entry["keys"]) != set(PQ_ONLY_ALGORITHMS)
           for entry in witness["witnesses"].values()):
        raise LedgerError("browser witnesses must use both supported post-quantum signature families")
    _integer(network["minimum_height"], max(1, witness["minimum_height"]), label="browser checkpoint floor")
    history._check_capability_review_roles(genesis, witness_keys)
    history._check_no_role_overlap(initial.state, witness_keys)
    observation_time(commissioned, now)
    statement = commissioned["statement"]
    if statement["chain_id"] != initial.chain_id:
        raise LedgerError("browser commissioning belongs to another chain")
    for field in ("approval_id", "first_block"):
        history._commitment(statement[field], field)
    verify_authority_signatures(initial, policy, statement, commissioned["signatures"])


def _statement(inputs, release):
    from .wallet_network import profile_pin as native_profile_pin

    _object(release, RELEASE_FIELDS, "browser founding release")
    for field, pattern in (("source", HEX40), ("tree", HEX40), ("manifest_sha256", HEX64)):
        if type(release[field]) is not str or not pattern.fullmatch(release[field]):
            raise LedgerError("browser admission requires an exact immutable founding release")
    network, commissioned = inputs["network"], inputs["commissioning"]
    return {
        "schema": OPENING, **release, "chain_id": network["chain_id"],
        "network_profile": native_profile_pin(network),
        "commissioning": codec.digest("browser-commissioning-v1", commissioned),
        "founding_approval": commissioned["statement"]["approval_id"],
        "first_block": commissioned["statement"]["first_block"],
    }


def prepare(initial, policy, receipt, witness, witness_pin, review, *, at_unix):
    """Prepare an unsigned request from GENESIS CONTROL's authenticated opening readback."""
    from .wallet_network import PROFILE as NATIVE_PROFILE

    published = review["release"]
    if (review["chain_id"], review["founding_approval"], review["first_block"], review["source"], review["tree"]) != (
            initial.chain_id, receipt["statement"]["approval_id"], receipt["statement"]["first_block"],
            published["source"], published["tree"]):
        raise LedgerError("browser opening must cover the witnessed public-opening review")
    network = {
        "schema": NATIVE_PROFILE, "chain_id": initial.chain_id, "genesis": initial.genesis,
        "witness_policy": witness, "witness_pin": witness_pin, "minimum_height": max(1, witness["minimum_height"]),
    }
    inputs = {"network": network, "activation_policy": policy, "commissioning": receipt}
    _verify_public(initial, inputs, at_unix)
    statement = _statement(inputs, {field: published[field] for field in RELEASE_FIELDS})
    request = {"schema": REQUEST, **inputs, "statement": statement,
               "transcript_base64": b64encode(opening_message(statement)).decode("ascii")}
    return request


def assemble(initial, request, receipt, *, at_unix):
    """Accept a detached Founder receipt for the exact retained request."""
    _object(request, PUBLIC_FIELDS | {"schema", "statement", "transcript_base64"}, "browser opening request")
    _object(receipt, {"statement", "signatures"}, "Founder public-opening receipt")
    if (request["schema"] != REQUEST or receipt["statement"] != request["statement"]
            or request["transcript_base64"] != b64encode(opening_message(receipt["statement"])).decode("ascii")):
        raise LedgerError("the opening receipt must match the retained browser request")
    profile = {"schema": PROFILE, **{field: request[field] for field in PUBLIC_FIELDS}, "opening": receipt}
    pin = profile_pin(profile)
    Access(profile, pin, at_unix=at_unix, initial=initial)
    return profile, pin


class Access:
    """A browser profile admitted through an independently retained pin."""

    def __init__(self, profile, expected_pin, *, at_unix=None, initial=None):
        from qualification.unified_network import StandardCrypto
        from qualification.unified_rules import StandardNativeLedger

        _object(profile, PUBLIC_FIELDS | {"schema", "opening"}, "browser access profile")
        history._commitment(expected_pin, "independently retained browser access profile")
        if profile["schema"] != PROFILE or not compare_digest(profile_pin(profile), expected_pin):
            raise LedgerError("browser access profile differs from its enrolled pin")
        if initial is None:
            initial = StandardNativeLedger(profile["network"]["genesis"], StandardCrypto())
        _verify_public(initial, profile, int(time()) if at_unix is None else at_unix)
        opening = _object(profile["opening"], {"statement", "signatures"}, "Founder public-opening approval")
        statement = _object(
            opening["statement"], RELEASE_FIELDS | {"schema", "chain_id", "network_profile",
                                                     "commissioning", "founding_approval", "first_block"},
            "browser public-opening statement",
        )
        if statement != _statement(profile, {field: statement[field] for field in RELEASE_FIELDS}):
            raise LedgerError("the public-opening approval must bind the exact network, release and commissioning")
        initial._authorize(profile["activation_policy"]["founder"]["policy"], opening["signatures"],
                           opening_message(statement), initial.state["retired_families"], all_keys=True)
        self.pin = expected_pin
        self.chain_id = initial.chain_id
        self.first_block = statement["first_block"]
        self.admitted_at = profile["commissioning"]["statement"]["observed_at"]
        self._network = codec.canonical(profile["network"])

    def require_chain(self, ledger):
        if ledger.chain_id != self.chain_id or set(ledger.active_algorithms) != set(PQ_ONLY_ALGORITHMS):
            raise LedgerError("browser access requires its admitted chain and supported native signature policies")

    def checkpoint(self, ledger, bundle, now):
        self.require_chain(ledger)
        network = codec.loads(self._network)
        statement, keys = history.authenticate(
            network["witness_policy"], network["witness_pin"], bundle, at_unix=now,
            minimum_height=network["minimum_height"], backend=ledger.crypto,
        )
        if (statement["issued_at"] < self.admitted_at
                or (statement["height"] == 1 and statement["block_id"] != self.first_block)):
            raise LedgerError("browser checkpoint conflicts with witnessed commissioning")
        history._check_no_role_overlap(ledger.state, keys)
        return statement
