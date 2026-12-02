"""Pinned valueless transition implementations understood by this release."""

from .codec import canonical, digest
from .ledger import LedgerError, block_message

CONSENSUS_V1 = "sustained-dual-pq-v2"
CONSENSUS_V2 = "rotating-direct-quorum-v1"
STORAGE_V1 = "json-round-seals-v1"
STORAGE_V2 = "sqlite-deflate-round-seals-v1"
EDGES = {"consensus": (CONSENSUS_V1, CONSENSUS_V2), "storage": (STORAGE_V1, STORAGE_V2)}
ADAPTER_SHA256 = {
    "consensus": "85e3e3a1c2a254eb57397fe0e5c4ead3550742893f83cab85f765ca3f362a555",
    "storage": "084cef0f1ec20e4e250f3a4f55c073db312e556305d237d362149d183088ad75",
}
DIRECT_DOMAIN = b"CRYPTOGENESIS/valueless-direct-finality/v1\x00"


def specification(component):
    if component not in EDGES:
        raise LedgerError("unsupported native evolution component")
    return digest("valueless-evolution-specification-v1", {
        "edge": list(EDGES[component]), "source_sha256": ADAPTER_SHA256[component]})


def validate_admission(component, predecessor, successor):
    if component not in EDGES:
        raise LedgerError("unsupported native evolution component")
    if (predecessor["implementation"], successor["implementation"]) != EDGES[component]:
        raise LedgerError("this binary cannot enact the proposed consensus or storage edge")
    if successor.get("specification") != specification(component):
        raise LedgerError("capability specification differs from the reviewed native implementation")


def descriptor(state, component):
    if "evolution_registry" not in state:
        return None
    from .evolution_registry import active
    installed = active(state, component)
    if installed is not None and installed["implementation"] not in EDGES[component]:
        raise LedgerError("unrecognized active consensus or storage implementation")
    return installed


def uses(state, component, identifier):
    installed = descriptor(state, component)
    return installed is not None and installed["implementation"] == identifier


def direct_message(state, body):
    installed = descriptor(state, "consensus")
    if installed is None or installed["implementation"] == CONSENSUS_V1:
        return block_message(body)
    return DIRECT_DOMAIN + canonical({"component": digest("direct-consensus-component-v1", installed), "block": body})


def proposer(state, height):
    roster = sorted(state["validators"])
    return roster[(height - 1) % len(roster)]
