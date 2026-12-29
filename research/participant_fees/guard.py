"""Optional cumulative TEST Compute fee check for a dedicated participant actor.

Call only inside the trusted signer. Both the fee cap and independently
authenticated head are local inputs. A fee check cannot exclude another signer.
"""
from dataclasses import dataclass, replace

from cryptogenesis import ledger
from cryptogenesis.codec import canonical
from cryptogenesis.wallet_app import WalletApplication
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory
from qualification.prague.participants.sdk import Request, Signer, message
from sovereign_compute import ethereum_intent, prague_state_intent


def _spent(blocks, actor, chain_id, height, tip):
    """Validate the entire retained sequence against the certified terminal tip."""
    if len(blocks) != height:
        raise ValueError("ARCHIVE_REQUIRED")
    parent, total = chain_id, 0
    for number, block in enumerate(blocks, 1):
        body = block["body"]
        if (body["chain_id"] != chain_id or body["height"] != number
                or body["parent_hash"] != parent):
            raise ValueError("DISCONTINUOUS_ARCHIVE")
        parent = ledger.block_id(body)
        for packet in body["transactions"]:
            tx = packet["body"]
            if tx["kind"] != "compute":
                continue
            payload = tx["payload"]
            if tx["actor"] != actor and payload.get("fee_sponsor", {}).get("account") != actor:
                continue
            fee = payload["fee"]
            if (type(fee) is not int or fee < 0 or "fee_sponsor" in payload
                    or payload.get("input", {}).get("runtime") == prague_state_intent.PROFILE):
                raise ValueError("UNSUPPORTED_FEE")
            total += fee
    if parent != tip:
        raise ValueError("ARCHIVE_TIP_MISMATCH")
    return total


def certified_fees(history, actor, *, head):
    """Count signed gross Compute fees, including reverts. Reject gas refunds.

    Use only one reader with a compact disk-backed index. Parallel reservations
    below explicitly require the list-backed retained archive.
    """
    if not isinstance(history, NativeHistory):
        raise ValueError("ARCHIVE_REQUIRED")
    chain = history.ledger
    if ("financial_authority" in chain.genesis or actor not in chain.state["accounts"]
            or canonical(state_head(chain)) != canonical(head)):
        raise ValueError("WRONG_TEST_HEAD_OR_ACTOR")
    return _spent(history.blocks, actor, chain.chain_id, chain.height, chain.tip)


@dataclass(frozen=True)
class _PinnedView:
    history: NativeHistory
    selected: object

    def ledger(self):
        if self.history.ledger is not self.selected:
            raise ValueError("HEAD_CHANGED")
        return self.selected


def reserve(signer, request, password, *, head):
    """Intersect the archive-based ceiling with the existing signer and journal.

    Use a dedicated, single-writer retained history and preserve the private
    journal. The two tests compare independent totals to the same cap. Never
    add those totals, as they can contain the same certified operations.
    """
    if type(signer) is not Signer or type(request) is not Request:
        raise ValueError("BAD_REQUEST")
    if type(signer.fees) is not int or signer.fees < 0:
        raise ValueError("BAD_FEE_CAP")
    source = getattr(signer.app.history, "history", None)
    chain = signer.app.history.ledger()
    if (not isinstance(source, NativeHistory) or source.ledger is not chain
            or signer.chain_id != chain.chain_id):
        raise ValueError("WRONG_ARCHIVE")
    if type(source.blocks) is not list:
        raise ValueError("RETAINED_BLOCKS_REQUIRED")
    spent = certified_fees(source, signer.actor, head=head)
    tx = message(chain, signer.actor, request.encode("execute"), signer.escrow)
    _, expected = ethereum_intent.prepare(chain, signer.actor, tx, chain_id=signer.chain_id,
                                          max_fee=signer.fees-spent)
    view = _PinnedView(source, chain)
    app = WalletApplication(view, signer.app.vault)
    packet = replace(signer, app=app).reserve(request, password)
    view.ledger()
    if packet["body"] != expected or set(packet["signatures"]) != set(ledger.PQ_ONLY_ALGORITHMS):
        raise ValueError("AUTHORITY_MISMATCH")
    return packet
