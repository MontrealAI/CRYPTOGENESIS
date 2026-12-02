"""Canonical state pages committed by the sustained native genesis profile."""

from .codec import canonical, digest


SCHEMA = "cryptogenesis.paged-state.v1"
COMPUTE_SCHEMA = "cryptogenesis.paged-state.v2"
POOLED_COMPUTE_SCHEMA = "cryptogenesis.paged-state.v3"
# Contract words can use a full page. The smaller records are packed by section.
JOB_PAGE_SIZE = 16
COMPUTE_SECTIONS = (("contracts", 1, 48), ("jobs", JOB_PAGE_SIZE, 256), ("grants", 16, 256),
                    ("receipts", 4, 32))
PAGE_SIZE = 16
MAX_ACCOUNTS = 32_768
MAX_PAGES = MAX_ACCOUNTS // PAGE_SIZE
# A new profile may allocate the predecessor's envelope across record types.
# Reserve each record's maximum size at creation so later escrow transitions
# cannot fail merely because their initially empty evidence fields fill in.
APP_SECTIONS = COMPUTE_SECTIONS[:-1]
APP_PAGE_ENVELOPE = sum((capacity + size - 1) // size for _, size, capacity in APP_SECTIONS)
RECORD_RESERVES = {"contracts": 32_768 + 2048 * 48 + 2048, "jobs": 2048, "grants": 4096}
APP_BYTE_ENVELOPE = sum(capacity * RECORD_RESERVES[name] for name, _, capacity in APP_SECTIONS)


def validate_storage(storage):
    if type(storage) is not dict or set(storage) != {"pages", "reserved_bytes"}:
        raise ValueError("invalid pooled application storage policy")
    if (type(storage["pages"]) is not int or not 1 <= storage["pages"] <= APP_PAGE_ENVELOPE
            or type(storage["reserved_bytes"]) is not int
            or not 1 <= storage["reserved_bytes"] <= APP_BYTE_ENVELOPE):
        raise ValueError("application storage exceeds the qualification envelope")


def _usage(counts, storage):
    validate_storage(storage)
    occupied = sum((counts[name] + size - 1) // size for name, size, _ in APP_SECTIONS)
    reserved = sum(counts[name] * RECORD_RESERVES[name] for name, _, _ in APP_SECTIONS)
    if occupied > storage["pages"] or reserved > storage["reserved_bytes"]:
        raise ValueError("application storage reservation exceeds signed genesis limits")



def batches(records, size=PAGE_SIZE):
    names = sorted(records)
    for offset in range(0, len(names), size):
        yield [[name, records[name]] for name in names[offset:offset + size]]


def contents(state):
    yield from batches(state["accounts"])
    if "compute" in state:
        for name, size, _ in COMPUTE_SECTIONS:
            yield from batches(state["compute"][name], size)


def page_digest(page):
    return digest("ledger-account-page", page)


def index(state):
    manifest = {"schema": SCHEMA, "count": len(state["accounts"]),
                "metadata": {key: value for key, value in state.items() if key not in {"accounts", "compute"}},
                "pages": [page_digest(page) for page in contents(state)]}
    if "compute" in state:
        manifest["schema"] = COMPUTE_SCHEMA
        manifest["compute_counts"] = {name: len(state["compute"][name]) for name, _, _ in COMPUTE_SECTIONS}
        if "storage" in state["compute"]:
            storage = state["compute"]["storage"]
            _usage(manifest["compute_counts"], storage)
            manifest["schema"] = POOLED_COMPUTE_SCHEMA
            manifest["compute_storage"] = storage
    return manifest


def root(manifest):
    return digest("ledger-paged-state", manifest)


def layout(manifest):
    """Return authenticated section sizes in their committed page order."""
    if type(manifest) is not dict or manifest.get("schema") not in (SCHEMA, COMPUTE_SCHEMA, POOLED_COMPUTE_SCHEMA):
        raise ValueError("invalid authenticated state page schema")
    fields = {"schema", "count", "metadata", "pages"}
    compute = manifest["schema"] != SCHEMA
    pooled = manifest["schema"] == POOLED_COMPUTE_SCHEMA
    if compute:
        fields.add("compute_counts")
    if pooled:
        fields.add("compute_storage")
    if (set(manifest) != fields or type(manifest["count"]) is not int
            or not 1 <= manifest["count"] <= MAX_ACCOUNTS or type(manifest["metadata"]) is not dict
            or {"accounts", "compute"} & manifest["metadata"].keys() or type(manifest["pages"]) is not list):
        raise ValueError("invalid authenticated state page index")
    counts = [("accounts", PAGE_SIZE, manifest["count"])]
    if compute:
        sections = manifest["compute_counts"]
        if type(sections) is not dict or set(sections) != {name for name, _, _ in COMPUTE_SECTIONS}:
            raise ValueError("invalid authenticated Compute section index")
        for name, size, capacity in COMPUTE_SECTIONS:
            if pooled and name in RECORD_RESERVES:
                capacity = APP_PAGE_ENVELOPE * size
            count = sections[name]
            if type(count) is not int or not 0 <= count <= capacity:
                raise ValueError("invalid authenticated Compute section size")
            counts.append((name, size, count))
        if pooled:
            _usage(sections, manifest["compute_storage"])
    if len(manifest["pages"]) != sum((count + size - 1) // size for _, size, count in counts):
        raise ValueError("page count differs from the authenticated section sizes")
    return counts


def restore(manifest, fetch):
    counts = layout(manifest)
    canonical(manifest["metadata"])
    commitments = iter(manifest["pages"])
    accounts = _restore_section(commitments, counts[0][1], counts[0][2], fetch)
    state = {"accounts": accounts, **manifest["metadata"]}
    if len(counts) > 1:
        state["compute"] = {name: _restore_section(commitments, size, count, fetch)
                            for name, size, count in counts[1:]}
        if manifest["schema"] == POOLED_COMPUTE_SCHEMA:
            state["compute"]["storage"] = dict(manifest["compute_storage"])
    return state


def _restore_section(commitments, size, count, fetch):
    records = {}
    previous = ""
    for offset in range(0, count, size):
        commitment = next(commitments)
        page = fetch(commitment)
        if type(page) is not list or len(page) != min(size, count - offset) or page_digest(page) != commitment:
            raise ValueError("state page does not match the authenticated index")
        for entry in page:
            if type(entry) is not list or len(entry) != 2 or type(entry[0]) is not str or entry[0] <= previous:
                raise ValueError("state records must be unique and in canonical order")
            previous, record = entry
            records[previous] = record
    return records
