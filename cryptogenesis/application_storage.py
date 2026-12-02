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
