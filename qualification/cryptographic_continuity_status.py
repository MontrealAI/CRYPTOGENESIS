"""Reproduce independently retained SOV ownership evidence and model signer availability."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
from hmac import compare_digest
from pathlib import Path
import re

from cryptogenesis import history
from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError, PQ_ONLY_ALGORITHMS, PQ_ONLY_LAUNCH_PROFILE, _identifier
from cryptogenesis.wallet import read_json

from .native_history import NativeHistory, seal_reader
from .unified_network import StandardCrypto


def _baseline(genesis):
    if (type(genesis) is not dict or genesis.get("launch_profile") != PQ_ONLY_LAUNCH_PROFILE
            or genesis.get("native_asset") != {"symbol": "SOV", "decimals": 9}
            or "financial_authority" not in genesis):
        raise LedgerError("continuity readback requires the enrolled dual-family SOV profile")


def assess(ledger, unavailable, *, account=None):
    """Measure authorized policy availability under an explicitly stated assumption."""
    _baseline(ledger.genesis)
    missing = set(unavailable)
    if not missing <= set(PQ_ONLY_ALGORITHMS):
        raise LedgerError("select an enrolled SOV signature algorithm")
    state = ledger.state
    excluded = set(state["retired_families"]) | {ledger._family(name) for name in missing}
    validators = state["validators"]
    governors = state.get("governors", validators)
    eligible_validators = sum(ledger._policy_ready(policy, excluded) for policy in validators.values())
    eligible_governors = sum(ledger._policy_ready(policy, excluded) for policy in governors.values())
    governor_quorum = (2 * len(governors)) // 3 + 1
    result = {
        "missing_families": sorted(missing),
        "eligible_validators": eligible_validators,
        "validator_quorum": ledger.quorum,
        "eligible_governors": eligible_governors,
        "governor_quorum": governor_quorum,
        "safe_halt_required": bool(missing) or eligible_validators < ledger.quorum or eligible_governors < governor_quorum,
        "availability_is_modeled": True,
        "signing_authorized": False,
    }
    if account is not None:
        name = _identifier(account, "account to inspect")
        if name not in state["accounts"]:
            raise LedgerError("account is absent at the retained checkpoint")
        record = state["accounts"][name]
        recovery = record.get("recovery")
        result["account"] = {
            "id": name, "balance_atoms": str(record["balance"]), "nonce": record["nonce"],
            "spend_policy_available": ledger._policy_ready(record["policy"], excluded),
            "recovery_policy_enrolled": recovery is not None,
            "recovery_policy_available": recovery is not None and ledger._policy_ready(recovery, excluded),
        }
    return result


def verify_retained(genesis, read_seal, policy, witness_pin, bundle, retained_bundle_sha256,
                    unavailable, *, account=None, backend=None):
    """Check historical ownership against an exact checkpoint fixed before the hold."""
    _baseline(genesis)
    if (type(retained_bundle_sha256) is not str or not re.fullmatch(r"[0-9a-f]{64}", retained_bundle_sha256)
            or not compare_digest(sha256(canonical(bundle)).hexdigest(), retained_bundle_sha256)):
        raise LedgerError("the checkpoint bundle differs from the independently retained fingerprint")
    backend = StandardCrypto() if backend is None else backend
    # The exact pre-hold bundle is independently pinned. This archival check
    # authenticates it at issuance and grants no current witness or voting authority.
    anchor, keys = history.authenticate(policy, witness_pin, bundle,
                                        at_unix=bundle["statement"]["issued_at"], backend=backend,
                                        minimum_height=1)
    history.require_dual_family_witnesses(policy)
    with closing(NativeHistory(genesis, anchor["chain_id"], read_seal, retain_blocks=False,
                               backend=backend, witness_keys=keys)) as replay:
        replay.advance(anchor["height"], anchor["block_id"])
        if replay.ledger.state_commitment() != anchor["state_root"]:
            raise LedgerError("replay does not reproduce the independently retained state")
        report = assess(replay.ledger, unavailable, account=account)
    return {"schema": "sovereign.cryptographic-continuity-readback.v1", "scope": "retained-history-only",
            "checkpoint": anchor, "retained_bundle_sha256": retained_bundle_sha256, **report}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("genesis", type=Path)
    parser.add_argument("seals", type=Path)
    parser.add_argument("--witness-policy", required=True, type=Path)
    parser.add_argument("--witness-pin", required=True)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--retained-bundle-sha256", required=True)
    parser.add_argument("--unavailable", action="append", choices=PQ_ONLY_ALGORITHMS, default=[])
    parser.add_argument("--account")
    args = parser.parse_args(argv)
    try:
        report = verify_retained(read_json(args.genesis), seal_reader(args.seals), read_json(args.witness_policy),
                                 args.witness_pin, read_json(args.checkpoint), args.retained_bundle_sha256,
                                 args.unavailable, account=args.account)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"{error}\n")
    print(canonical(report).decode("ascii"))


if __name__ == "__main__":
    main()
