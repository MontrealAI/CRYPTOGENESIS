"""Opt-in native finality signing constructions for reviewed valueless histories."""

from hashlib import sha384, sha3_384

from .codec import digest
from .ledger import LedgerError

COMPONENT = "cryptography"
ORIGINAL = "native-dual-pq-transcript-v1"
PREHASHED = "native-dual-pq-prehash-v2"
DOMAIN = b"CRYPTOGENESIS/native-finality/dual-prehash/v2\x00"
SPECIFICATION = digest("native-finality-construction-v2", {
    "input": "exact predecessor-consensus transcript with chain, parent, height and body",
    "commitment": "capability-descriptor-dual-digest-ascii",
    "encoding": "domain-with-NUL || commitment || NUL || SHA-384(input) || SHA3-384(input)",
    "domain_hex": DOMAIN.hex(), "components": ["ml-dsa-65", "slh-dsa-sha2-128f"],
    "scope": "native-finality-votes-only", "floor": "both existing families required",
})


def validate(previous, successor):
    if (previous["implementation"] != ORIGINAL or successor["implementation"] != PREHASHED
            or successor["specification"] != SPECIFICATION):
        raise LedgerError("unsupported or unreviewed dual-PQ finality construction")


def transcript(state, message):
    selected = state["evolution_registry"]["active"].get(COMPONENT)
    if selected is None or selected["implementation"] == ORIGINAL:
        return message
    if selected["implementation"] != PREHASHED or selected["specification"] != SPECIFICATION:
        raise LedgerError("unrecognized finality cryptography in parent state")
    identity = digest("native-finality-construction-descriptor-v2", selected).encode("ascii")
    return DOMAIN + identity + b"\x00" + sha384(message).digest() + sha3_384(message).digest()
