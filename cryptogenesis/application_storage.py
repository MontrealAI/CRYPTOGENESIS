"""Fixed physical resource envelope for an explicitly enrolled valueless application store."""

PROFILE = "sov.application-storage-160-valueless-v1"
MAX_PAGES = 160


def limits(storage, original_pages, original_bytes, contract_reservation):
    if type(storage) is not dict:
        raise ValueError("invalid pooled application storage policy")
    if set(storage) == {"pages", "reserved_bytes"}:
        return original_pages, original_bytes
    if set(storage) != {"profile", "pages", "reserved_bytes"} or storage["profile"] != PROFILE:
        raise ValueError("unrecognized pooled application reservation")
    # One maximum-size contract per page is the heaviest supported record layout.
    return MAX_PAGES, MAX_PAGES * contract_reservation


COMPONENT = "application-storage"
GENESIS = "genesis-reservation-v1"
GOVERNED = "governed-reservation-v1"


def specification(storage):
    from .codec import digest
    from .state_pages import RECORD_RESERVES, validate_storage

    from .ledger import LedgerError
    try:
        validate_storage(storage)
    except (ValueError, KeyError) as error:
        raise LedgerError("invalid qualified application storage reservation") from error
    if storage.get("profile") != PROFILE:
        raise LedgerError("choose an explicitly qualified physical application storage profile")
    return digest("valueless-application-reservation-v1", {
        "resource_profile": PROFILE, "reserved": storage, "record_bytes": RECORD_RESERVES,
        "write_rule": "monotonic-after-governor-quorum-and-storage-review",
    })


def validate_edge(previous, successor):
    from .ledger import LedgerError

    if (previous.get("implementation") not in (GENESIS, GOVERNED)
            or successor.get("implementation") != GOVERNED or "reservation" not in successor
            or successor["specification"] != specification(successor["reservation"])):
        raise LedgerError("unsupported application storage reservation edge")
    if "reservation" in previous:
        validate_growth(previous["reservation"], successor["reservation"])


def validate_growth(before, after):
    from .ledger import LedgerError

    if (type(before) is not dict or before["pages"] > after["pages"]
            or before["reserved_bytes"] > after["reserved_bytes"]
            or (before["pages"], before["reserved_bytes"]) == (after["pages"], after["reserved_bytes"])):
        raise LedgerError("application storage reservations must grow monotonically")


def prepare(ledger, *, pages, reserved_bytes, source, dependencies, evidence):
    """Construct an unsigned, predecessor-bound storage motion for separate authorities."""
    from . import evolution_registry
    from .codec import digest

    current = evolution_registry.active(ledger.state, COMPONENT)
    if current is None:
        from .ledger import LedgerError
        raise LedgerError("application storage governance was not enrolled in this genesis")
    reservation = {"profile": PROFILE, "pages": pages, "reserved_bytes": reserved_bytes}
    successor = evolution_registry.descriptor(GOVERNED, source, dependencies, specification(reservation),
                                              evidence, reservation=reservation)
    payload = {"component": COMPONENT, "previous": digest("evolution-capability-v1", current),
               "successor": successor, "constitution": ledger.genesis[evolution_registry.FIELD]["constitution"],
               "parent": ledger.tip, "state_root": ledger.state_commitment(), "height": ledger.height + 1}
    evolution_registry.requirements(ledger, ledger.state, payload)
    return ledger.transaction(evolution_registry.KIND, "governance", payload, valid_for=1)
