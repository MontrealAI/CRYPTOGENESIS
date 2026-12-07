"""Authorize a continuing peer from its certified founding and authenticated current state."""

from contextlib import closing
from dataclasses import dataclass

from cryptogenesis import financial_gate
from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object

from .native_history import NativeHistory


SCHEMA = "sovereign.financial-commissioning.v1"
DOMAIN = b"SOVEREIGN/commissioned-financial-chain/v1\x00"


@dataclass(frozen=True)
class CommissionedActivation:
    """In-process result of checking the receipt and an authenticated restart floor."""

    authorization: financial_gate.AuthorizedActivation
    identity: str
    height: int
    tip: str
    state_commitment: str

    def check_restart(self, identity, ledger):
        if ledger is None or (identity, ledger.chain_id, ledger.height, ledger.tip, ledger.state_commitment()) != (
                self.identity, self.authorization.chain_id, self.height, self.tip, self.state_commitment):
            raise LedgerError("commissioning result differs from the authenticated restart checkpoint or enrolled identity")


def observation_time(receipt, now):
    """Read the claimed observation time. Only verify authenticates the receipt."""
    _object(receipt, {"statement", "signatures"}, "commissioning receipt")
    statement = _object(receipt["statement"], {"schema", "chain_id", "approval_id", "first_block", "observed_at"},
                        "commissioning statement")
    if statement["schema"] != SCHEMA:
        raise LedgerError("unrecognized commissioning receipt")
    return _integer(statement["observed_at"], 1, now, "commissioning observation time")


def message(statement):
    return DOMAIN + canonical(statement)


def verify(initial, checkpoint, identity, read_seal, receipt, policy, approval, *, release_sha, topology_sha256,
           at_unix, protected_keys=(), compute_review=None, commerce_review=None, founding_package=None):
    """Verify original approvals at commissioning time and replay to the current checkpoint.

    The caller authenticates the current checkpoint independently at current wall time.
    """
    observed_at = observation_time(receipt, at_unix)
    if checkpoint is None or checkpoint.chain_id != initial.chain_id or checkpoint.height < 1:
        raise LedgerError("continuing startup requires a current authenticated checkpoint after genesis")
    membership = checkpoint.state["validators"]
    if _identifier(identity, "continuing validator") not in membership:
        raise LedgerError("the identity is outside the authenticated current validator roster")

    authorized = financial_gate.verify(
        initial, policy, approval, release_sha=release_sha, topology_sha256=topology_sha256,
        at_unix=observed_at, other_keys=protected_keys, compute_review=compute_review,
        commerce_review=commerce_review, founding_package=founding_package,
    )
    statement = receipt["statement"]
    if (authorized.founding_decisions is None or statement["chain_id"] != initial.chain_id
            or statement["approval_id"] != authorized.approval_id):
        raise LedgerError("commissioning must bind the exact authenticated SOV founding approval")

    authorities = policy["authorities"]
    signatures = _object(receipt["signatures"], label="commissioning authority signatures")
    if not signatures.keys() <= authorities.keys() or len(signatures) < 2 * len(authorities) // 3 + 1:
        raise LedgerError("commissioning requires the enrolled authority quorum")
    retired = initial.state["retired_families"]
    for name, bundle in signatures.items():
        initial._authorize(authorities[name], bundle, message(statement), retired, exclude_retired=True)

    retained = {"chain_id": initial.chain_id, "height": 1, "block_id": statement["first_block"]}
    first = read_seal(1)

    def sealed(height):
        return first if height == 1 else read_seal(height)

    with closing(NativeHistory(initial.genesis, initial.chain_id, sealed, retain_blocks=False,
                               backend=initial.crypto)) as history:
        history.advance(checkpoint.height, checkpoint.tip, checkpoint=retained)
        if history.ledger.state_commitment() != checkpoint.state_commitment():
            raise LedgerError("commissioned history differs from the independently authenticated current state")
    timestamp = first["native_block"]["body"].get("timestamp")
    if timestamp is not None and not approval["statement"]["issued_at"] <= timestamp <= observed_at:
        raise LedgerError("the certified first block is outside the observed founding window")
    return CommissionedActivation(authorized, identity, checkpoint.height, checkpoint.tip,
                                  checkpoint.state_commitment())
