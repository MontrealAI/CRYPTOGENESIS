"""Prepare a certified-time direct proposal before using the pinned round transport."""

from cryptogenesis.certified_time import AwaitingElapsedSlot
from cryptogenesis.evolution_transitions import proposer
from cryptogenesis.ledger import LedgerError

from . import direct_round
from .unified_rules import live_intents


def poll(node, neighbors):
    ledger = node.ledger
    if not ledger.requires_certified_time:
        raise LedgerError("timed direct proposals require certified-time activation")
    height = ledger.height + 1
    if proposer(ledger._state, height) == node.identity:
        context = {"chain_id": ledger.chain_id, "height": height, "parent_hash": ledger.tip}
        if node.store.pending_vote(context)["record"] is None:
            pending = node.queue.pending()
            if not pending:
                return
            try:
                body = node.store.prepare_live_block([pending[0]])
            except AwaitingElapsedSlot:
                return
            live_intents(ledger, body, standard=True, governed=True)
            node.store.vote(body)
    direct_round.poll(node, neighbors)
