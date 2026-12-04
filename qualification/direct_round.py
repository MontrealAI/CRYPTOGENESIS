"""Rotating-proposer quorum with one durable vote per height and no view change."""

from cryptogenesis.codec import canonical
from cryptogenesis.evolution_transitions import CONSENSUS_V2, proposer, uses
from cryptogenesis.ledger import LedgerError, _object, block_id
from .unified_rules import live_intents

FORMAT = "cryptogenesis.valueless-direct-quorum-seal.v1"
CHANNEL = "/direct-round"


def verify(parent, seal):
    _object(seal, {"format", "native_block"}, "direct quorum seal")
    if seal["format"] != FORMAT or not uses(parent._state, "consensus", CONSENSUS_V2):
        raise LedgerError("direct quorum certificate requires its governed parent era")
    block = _object(seal["native_block"], {"body", "certificate"}, "direct native block")
    live_intents(parent, block["body"], standard=True, governed=True)
    advanced = parent.fork()
    advanced.commit(block)
    return advanced


def poll(node, neighbors):
    ledger = node.ledger
    height = ledger.height + 1
    seat = proposer(ledger._state, height)
    context = {"chain_id": ledger.chain_id, "height": height, "parent_hash": ledger.tip}
    local = node.store.pending_vote(context)["record"]
    observed = {}
    for name, frame in zip(neighbors, node._fetch_peers(neighbors, CHANNEL), strict=True):
        if not isinstance(frame, dict):
            continue
        try:
            _object(frame, {"proposal", "vote"}, "direct progress")
            if frame["vote"]["validator"] != name:
                continue
            live_intents(ledger, frame["proposal"], standard=True, governed=True)
            ledger.validate_vote(frame["proposal"], frame["vote"])
        except (ValueError, KeyError, TypeError):
            continue
        observed[name] = frame
    if local is None:
        body = None
        if node.identity == seat:
            pending = node.queue.pending()
            if pending:
                body = node.store.prepare_live_block([pending[0]])
        elif seat in observed:
            body = observed[seat]["proposal"]
        if body is None:
            return
        live_intents(ledger, body, standard=True, governed=True)
        local = {"proposal": body, "vote": node.store.vote(body)}
    frame = {"proposal": local["proposal"], "vote": local["vote"]}
    observed[node.identity] = frame
    node.server.sealed[CHANNEL] = canonical(frame)
    if seat not in observed:
        return
    body = frame["proposal"]
    identity = block_id(body)
    votes = {name: entry["vote"]["signatures"] for name, entry in observed.items()
             if entry["vote"]["block_id"] == identity}
    if seat in votes and len(votes) >= ledger.quorum:
        node._install({"format": FORMAT, "native_block": {"body": body, "certificate": votes}}, "local-quorum")
        node._after_install()
