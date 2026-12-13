"""The authenticated continuity instrument for a prospective SOV founding."""

from dataclasses import dataclass
import re

from .codec import canonical, digest
from .ledger import LedgerError, _object


SCHEMA = "sovereign.pre-genesis-continuity.v1"
DOMAIN = b"SOVEREIGN/pre-genesis-continuity-adoption/v1\x00"
CHARTER = "continuity_charter"
RECORD = "pre_genesis_continuity"
FILES = {CHARTER: "dynasty-charter.md", RECORD: "pre-genesis-continuity.json"}
STATES = frozenset({"holder-cleared", "preparation-only", "reauthorization-required", "held"})
_COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")


@dataclass(frozen=True)
class ReviewedContinuity:
    record: str
    charter: str
    disposition: str
    valid_until: int

    @property
    def clears_founding(self):
        return self.disposition == "holder-cleared"


def adoption_message(founding_statement):
    return DOMAIN + canonical(founding_statement)


def inspect(record, *, founding_statement, enrolled):
    """Read the instrument covered by the exact founding review signatures.

    The independent reviewers attest the external records and disposition.
    The protocol verifies their commitments, scope, and signatures.
    """
    _object(record, {"schema", "holder", "disposition", "legal_authority", "designation",
                     "independent_retention", "disposition_evidence"}, "pre-Genesis continuity instrument")
    if record["schema"] != SCHEMA or record["holder"] != enrolled["identity"]:
        raise LedgerError("continuity instrument must name the enrolled constitutional holder")
    disposition = record["disposition"]
    if type(disposition) is not str or disposition not in STATES:
        raise LedgerError("unsupported pre-Genesis continuity disposition")
    for field in ("legal_authority", "designation", "independent_retention", "disposition_evidence"):
        value = record[field]
        if type(value) is not str or not _COMMITMENT.fullmatch(value):
            raise LedgerError(f"pre-Genesis continuity requires a commitment for {field}")
    charter = founding_statement["founding_package"][CHARTER]
    if charter != enrolled.get(CHARTER):
        raise LedgerError("continuity charter differs from the native constitutional commitment")
    if "continuity_book" in enrolled and record["designation"] != digest(
            "sovereign.initial-continuity-book.v1", enrolled["continuity_book"]):
        raise LedgerError("continuity instrument does not bind the exact initial designations")
    return ReviewedContinuity(
        digest(SCHEMA, record), charter, disposition, founding_statement["valid_until"],
    )
