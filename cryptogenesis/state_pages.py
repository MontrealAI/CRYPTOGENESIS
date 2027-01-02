"""Canonical state pages committed by the sustained native genesis profile."""

from copy import deepcopy

from . import native_accounts
from .codec import canonical, digest


SCHEMA = "cryptogenesis.paged-state.v1"
COMPUTE_SCHEMA = "cryptogenesis.paged-state.v2"
POOLED_COMPUTE_SCHEMA = "cryptogenesis.paged-state.v3"
EVM_COMPUTE_SCHEMA = "cryptogenesis.paged-state.prague.v1"
SPARSE_EVM_COMPUTE_SCHEMA = "cryptogenesis.paged-state.prague.v2"
SLOT_EVM_COMPUTE_SCHEMA = "cryptogenesis.paged-state.prague-slots.v1"
# Contract words can use a full page. The smaller records are packed by section.
JOB_PAGE_SIZE = 16
COMPUTE_SECTIONS = (("contracts", 1, 48), ("jobs", JOB_PAGE_SIZE, 256), ("grants", 16, 256),
                    ("receipts", 4, 32))
EVM_SECTIONS = (*COMPUTE_SECTIONS, ("evm", 1, 16))
WIDE_SECTION = ("wide_economy", 4, 1024)
WIDE_RECORD_RESERVE = 2048
PAGE_SIZE = 16
VALIDATOR_RESERVATIONS = "validator_registry_reservations"
VALIDATOR_RESERVATION_COUNT = "validator_reservation_count"
# The three existing schemas and their encodings remain byte-identical.
TERMINAL_SCHEMAS = {POOLED_COMPUTE_SCHEMA: "cryptogenesis.paged-state.terminal.v1",
                    EVM_COMPUTE_SCHEMA: "cryptogenesis.paged-state.prague-terminal.v1",
                    SPARSE_EVM_COMPUTE_SCHEMA: "cryptogenesis.paged-state.prague-terminal.v2",
                    SLOT_EVM_COMPUTE_SCHEMA: "cryptogenesis.paged-state.prague-slots-terminal.v1"}
TERMINAL_BASE = {value: key for key, value in TERMINAL_SCHEMAS.items()}
TERMINAL_SECTION = ("retired_jobs", PAGE_SIZE, 0)
MAX_ACCOUNTS = 32_768
MAX_PAGES = MAX_ACCOUNTS // PAGE_SIZE
# A new profile may allocate the predecessor's envelope across record types.
# Reserve each record's maximum size at creation so later escrow transitions
# cannot fail merely because their initially empty evidence fields fill in.
APP_SECTIONS = COMPUTE_SECTIONS[:-1]
APP_PAGE_ENVELOPE = sum((capacity + size - 1) // size for _, size, capacity in APP_SECTIONS)
RECORD_RESERVES = {"contracts": 32_768 + 2048 * 48 + 2048, "jobs": 2048, "grants": 4096}
APP_BYTE_ENVELOPE = sum(capacity * RECORD_RESERVES[name] for name, _, capacity in APP_SECTIONS)
EVM_RECORD_RESERVE = 65_536


def validate_storage(storage):
    from . import application_storage

    pages, reserved = application_storage.limits(storage, APP_PAGE_ENVELOPE, APP_BYTE_ENVELOPE, RECORD_RESERVES["contracts"])
    if (type(storage["pages"]) is not int or not 1 <= storage["pages"] <= pages
            or type(storage["reserved_bytes"]) is not int or not 1 <= storage["reserved_bytes"] <= reserved):
        raise ValueError("application storage exceeds the qualification envelope")


def _usage(counts, storage, terminal_bytes=0, *, evm_words=None):
    validate_storage(storage)
    occupied = sum((counts[name] + size - 1) // size for name, size, _ in APP_SECTIONS)
    reserved = sum(counts[name] * RECORD_RESERVES[name] for name, _, _ in APP_SECTIONS)
    wide = counts.get(WIDE_SECTION[0], 0)
    occupied += (wide + WIDE_SECTION[1] - 1) // WIDE_SECTION[1]
    reserved += wide * WIDE_RECORD_RESERVE
    occupied += counts.get("evm", 0)
    reserved += counts.get("evm", 0) * EVM_RECORD_RESERVE
    if evm_words is not None:
        from .evm_storage import WORD_RESERVE

        if type(evm_words) is not int or not 0 <= evm_words <= storage["reserved_bytes"] // WORD_RESERVE:
            raise ValueError("authenticated EVM word count exceeds the signed byte reservation")
        reserved += evm_words * WORD_RESERVE
    terminal_pages = (counts.get("retired_jobs", 0) + PAGE_SIZE - 1) // PAGE_SIZE
    if type(terminal_bytes) is not int or terminal_bytes < 0:
        raise ValueError("invalid terminal Job byte reservation")
    occupied += terminal_pages
    reserved += terminal_bytes + terminal_pages
    if occupied > storage["pages"] or reserved > storage["reserved_bytes"]:
        raise ValueError("application storage reservation exceeds signed genesis limits")


def check_application_reservation(compute, *, retiring_bytes=None, migrating_slots=False):
    """Check occupied application pages and reserved bytes without building their commitments."""
    counts = {name: len(compute[name]) for name, _, _ in APP_SECTIONS}
    counts["evm"] = len(compute.get("evm", {}))
    counts["retired_jobs"] = len(compute.get("retired_jobs", {}))
    counts[WIDE_SECTION[0]] = len(compute.get(WIDE_SECTION[0], {}))
    terminal_bytes = compute.get("retired_job_bytes", 0)
    if retiring_bytes is not None:
        counts["jobs"] -= 1
        counts["retired_jobs"] += 1
        terminal_bytes += retiring_bytes
    words = _evm_words(compute) if migrating_slots or "evm_storage_activation" in compute else None
    _usage(counts, compute["storage"], terminal_bytes, evm_words=words)


def _evm_words(compute):
    return sum(len(record["storage"]) for record in compute.get("evm", {}).values())


def batches(records, size=PAGE_SIZE):
    names = sorted(records)
    for offset in range(0, len(names), size):
        yield [[name, records[name]] for name in names[offset:offset + size]]


def contents(state):
    if native_accounts.reservation(state) is None:
        yield from batches(state["accounts"])
    yield from _other_contents(state)


def _other_contents(state):
    if "active_pages" in state.get("omega_reserve", {}):
        from .active_commissions import SIZE, check_row
        for page in batches(state["omega_reserve"]["commissions"], SIZE):
            for job, order in page:
                check_row(job, order)
            yield page
    if "compute" in state:
        sections = _compute_sections(state["compute"])
        for name, size, _ in sections:
            if name == "evm" and "evm_storage_activation" in state["compute"]:
                from .evm_storage import header

                records = state["compute"][name]
                for address in sorted(records):
                    yield [[address, header(records[address])]]
            else:
                yield from batches(state["compute"][name], size)
    if VALIDATOR_RESERVATIONS in state:
        yield from batches(state[VALIDATOR_RESERVATIONS])


def _compute_sections(compute):
    sections = EVM_SECTIONS if "evm" in compute else COMPUTE_SECTIONS
    if "retired_jobs" in compute:
        sections = (*sections, TERMINAL_SECTION)
    if WIDE_SECTION[0] in compute:
        sections = (*sections, WIDE_SECTION)
    return sections


def page_digest(page):
    return digest("ledger-account-page", page)


def index(state):
    if native_accounts.reservation(state) is not None:
        accounts = native_accounts.indexed(state["accounts"])
        manifest = _index(state, ())
        manifest["account_tree"] = accounts.commitment
        return manifest
    return _index(state, (page_digest(page) for page in batches(state["accounts"])))


def index_with_account_cache(state, previous):
    """Reuse commitments to account rows owned by the ledger and replaced on write.

    Compare the whole page in canonical order. A registration may move record
    identities between pages even if none of the displaced records changed.
    """
    cached = []
    for position, page in enumerate(batches(state["accounts"])):
        prior, commitment = previous[position] if position < len(previous) else ((), "")
        if len(page) != len(prior) or any(
                name != old_name or row is not old_row
                for (name, row), (old_name, old_row) in zip(page, prior)):
            commitment = page_digest(page)
        cached.append((page, commitment))
    return _index(state, (commitment for _, commitment in cached)), cached


def _index(state, account_digests):
    pages = list(account_digests)
    pages.extend(page_digest(page) for page in _other_contents(state))
    manifest = {"schema": SCHEMA, "count": len(state["accounts"]),
                "metadata": {key: value for key, value in state.items()
                             if key not in {"accounts", "compute", VALIDATOR_RESERVATIONS}},
                "pages": pages}
    if VALIDATOR_RESERVATIONS in state:
        manifest[VALIDATOR_RESERVATION_COUNT] = len(state[VALIDATOR_RESERVATIONS])
    reserve = state.get("omega_reserve", {})
    if "active_pages" in reserve:
        from .active_commissions import SIZE
        count = len(reserve["commissions"])
        if count > reserve["active_pages"] * SIZE:
            raise ValueError("active commissions exceed the governed page reservation")
        manifest["commission_count"] = count
        manifest["metadata"]["omega_reserve"] = {k: v for k, v in reserve.items() if k != "commissions"}
    if "compute" in state:
        manifest["schema"] = COMPUTE_SCHEMA
        sections = _compute_sections(state["compute"])
        manifest["compute_counts"] = {name: len(state["compute"][name]) for name, _, _ in sections}
        if "storage" in state["compute"]:
            storage = state["compute"]["storage"]
            terminal_bytes = state["compute"].get("retired_job_bytes", 0)
            schema = _pooled_schema(state)
            words = None
            if schema == SLOT_EVM_COMPUTE_SCHEMA:
                manifest["evm_storage_activation"] = state["compute"]["evm_storage_activation"]
                words = manifest["evm_storage_words"] = _evm_words(state["compute"])
            _usage(manifest["compute_counts"], storage, terminal_bytes, evm_words=words)
            manifest["schema"] = schema
            if "retired_jobs" in state["compute"]:
                manifest["schema"] = TERMINAL_SCHEMAS[manifest["schema"]]
                manifest["retired_job_bytes"] = terminal_bytes
            manifest["compute_storage"] = storage
    return manifest


def _pooled_schema(state):
    if "evm" not in state["compute"]:
        return POOLED_COMPUTE_SCHEMA
    from sovereign_compute import forks, prague, prague_resources, prague_state_intent, prague_temporal_intent

    descriptor = state.get("evolution_registry", {}).get("active", {}).get("evm", {})
    from sovereign_compute import capacity_v7_renewal
    if descriptor.get("implementation") in (prague_state_intent.PROFILE, *capacity_v7_renewal.PROFILES):
        return SLOT_EVM_COMPUTE_SCHEMA
    sparse = (*forks.PROFILES, prague.PROFILE, prague_resources.PROFILE, prague_temporal_intent.PROFILE)
    return (SPARSE_EVM_COMPUTE_SCHEMA if descriptor.get("implementation") in sparse
            else EVM_COMPUTE_SCHEMA)


def root(manifest):
    return digest("ledger-paged-state", manifest)


def object_digest(content):
    if type(content) is list:
        return page_digest(content)
    from . import evm_storage_tree

    if evm_storage_tree.is_node(content):
        return evm_storage_tree.node_digest(content)
    return native_accounts.node_digest(content)


def snapshot_objects(state, manifest):
    yield from zip(manifest["pages"], contents(state), strict=True)
    if "account_tree" in manifest:
        yield from native_accounts.indexed(state["accounts"]).objects()
    if "evm_storage_words" in manifest:
        seen = set()
        for address in sorted(state["compute"]["evm"]):
            for commitment, content in state["compute"]["evm"][address]["storage"].objects():
                if commitment not in seen:
                    seen.add(commitment)
                    yield commitment, content


def layout(manifest):
    """Return flat section sizes in page order. The account tree is separate."""
    evm_schemas = (EVM_COMPUTE_SCHEMA, SPARSE_EVM_COMPUTE_SCHEMA, SLOT_EVM_COMPUTE_SCHEMA)
    pooled_schemas = (POOLED_COMPUTE_SCHEMA, *evm_schemas)
    if type(manifest) is not dict:
        raise ValueError("invalid authenticated state page schema")
    recorded_schema = manifest.get("schema")
    if type(recorded_schema) is not str:
        raise ValueError("invalid authenticated state page schema")
    schema = TERMINAL_BASE.get(recorded_schema, recorded_schema)
    terminal = recorded_schema in TERMINAL_BASE
    if schema not in (SCHEMA, COMPUTE_SCHEMA, *pooled_schemas):
        raise ValueError("invalid authenticated state page schema")
    fields = {"schema", "count", "metadata", "pages"}
    compute = schema != SCHEMA
    pooled = schema in pooled_schemas
    if terminal:
        fields.add("retired_job_bytes")
    if compute:
        fields.add("compute_counts")
    if pooled:
        fields.add("compute_storage")
    if schema == SLOT_EVM_COMPUTE_SCHEMA:
        fields.update({"evm_storage_activation", "evm_storage_words"})
        activation = manifest.get("evm_storage_activation")
        from .codec import MAX_INT

        if type(activation) is not int or not 1 <= activation <= MAX_INT:
            raise ValueError("invalid authenticated EVM storage activation height")
    metadata = manifest.get("metadata")
    try:
        reservation = native_accounts.reservation(metadata) if type(metadata) is dict else None
    except (AttributeError, TypeError) as error:
        raise ValueError("invalid native account state descriptor") from error
    if reservation is not None:
        from .custody import _commitment
        fields.add("account_tree")
        _commitment(manifest.get("account_tree"), "native account tree commitment")
    reserve = metadata.get("omega_reserve") if type(metadata) is dict else None
    committee = metadata.get("validator_committee_handoff", {}) if type(metadata) is dict else {}
    if type(committee) is dict and committee.get("schema") == "sovereign.native-committee-handoff.v3":
        fields.add(VALIDATOR_RESERVATION_COUNT)
    active_pages = type(reserve) is dict and "active_pages" in reserve
    if active_pages:
        fields.add("commission_count")
    if (set(manifest) != fields or type(manifest["count"]) is not int
            or not 1 <= manifest["count"] <= (MAX_ACCOUNTS if reservation is None else reservation)
            or type(manifest["metadata"]) is not dict
            or {"accounts", "compute", VALIDATOR_RESERVATIONS} & manifest["metadata"].keys()
            or type(manifest["pages"]) is not list):
        raise ValueError("invalid authenticated state page index")
    counts = [("accounts", PAGE_SIZE, manifest["count"] if reservation is None else 0)]
    if active_pages:
        from .active_commissions import SIZE, MAX_PAGES
        pages, count = reserve["active_pages"], manifest["commission_count"]
        if (type(pages) is not int or not 1 <= pages <= MAX_PAGES or type(count) is not int
                or not 0 <= count <= pages * SIZE or "commissions" in reserve):
            raise ValueError("invalid authenticated active commission storage")
        counts.append(("commissions", SIZE, count))
    if compute:
        sections = manifest["compute_counts"]
        layout_sections = EVM_SECTIONS if schema in evm_schemas else COMPUTE_SECTIONS
        if terminal:
            layout_sections = (*layout_sections, TERMINAL_SECTION)
        if pooled and type(sections) is dict and WIDE_SECTION[0] in sections:
            layout_sections = (*layout_sections, WIDE_SECTION)
        if type(sections) is not dict or set(sections) != {name for name, _, _ in layout_sections}:
            raise ValueError("invalid authenticated Compute section index")
        if pooled:
            validate_storage(manifest["compute_storage"])
        for name, size, capacity in layout_sections:
            if pooled and (name in RECORD_RESERVES or name == "retired_jobs"):
                capacity = manifest["compute_storage"]["pages"] * size
            if name == "evm" and schema in (SPARSE_EVM_COMPUTE_SCHEMA, SLOT_EVM_COMPUTE_SCHEMA):
                capacity = manifest["compute_storage"]["pages"]
            count = sections[name]
            if type(count) is not int or not 0 <= count <= capacity:
                raise ValueError("invalid authenticated Compute section size")
            counts.append((name, size, count))
        if pooled:
            words = manifest["evm_storage_words"] if schema == SLOT_EVM_COMPUTE_SCHEMA else None
            if schema == SLOT_EVM_COMPUTE_SCHEMA and words is None:
                raise ValueError("missing authenticated EVM storage count")
            _usage(sections, manifest["compute_storage"], manifest.get("retired_job_bytes", 0), evm_words=words)
    if VALIDATOR_RESERVATION_COUNT in manifest:
        count = manifest[VALIDATOR_RESERVATION_COUNT]
        if type(count) is not int or count < 1:
            raise ValueError("invalid managed validator reservation count")
        counts.append((VALIDATOR_RESERVATIONS, PAGE_SIZE, count))
    if len(manifest["pages"]) != sum((count + size - 1) // size for _, size, count in counts):
        raise ValueError("page count differs from the authenticated section sizes")
    return counts


def restore(manifest, fetch):
    counts = layout(manifest)
    canonical(manifest["metadata"])
    commitments = iter(manifest["pages"])
    if "account_tree" in manifest:
        accounts = native_accounts.restore(manifest["account_tree"], manifest["count"], fetch)
    else:
        accounts = _restore_section(commitments, counts[0][1], counts[0][2], fetch)
    state = {"accounts": accounts, **deepcopy(manifest["metadata"])}
    has_validator_reservations = VALIDATOR_RESERVATION_COUNT in manifest
    remaining = iter(counts[1:-1] if has_validator_reservations else counts[1:])
    if "commission_count" in manifest:
        _, size, count = next(remaining)
        rows = _restore_section(commitments, size, count, fetch)
        from .active_commissions import check_row
        for job, order in rows.items():
            check_row(job, order)
        state["omega_reserve"] = {**state["omega_reserve"], "commissions": rows}
    if "compute_counts" in manifest:
        state["compute"] = {name: _restore_section(commitments, size, count, fetch)
                            for name, size, count in remaining}
        if "compute_storage" in manifest:
            state["compute"]["storage"] = dict(manifest["compute_storage"])
        if "evm_storage_words" in manifest:
            from . import evm_storage

            state["compute"]["evm"] = evm_storage.restore(state["compute"]["evm"],
                                                          manifest["evm_storage_words"], fetch)
            state["compute"][evm_storage.ACTIVATION] = manifest["evm_storage_activation"]
    if "retired_job_bytes" in manifest:
        from sovereign_compute import ordinary_job_archive
        state["compute"]["retired_job_bytes"] = manifest["retired_job_bytes"]
        ordinary_job_archive.validate(state["compute"])
    if has_validator_reservations:
        from .validator_registry_governance import verify_reservations

        field, size, count = counts[-1]
        state[field] = _restore_section(commitments, size, count, fetch)
        verify_reservations(state, state["validator_committee_handoff"])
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
            records[previous] = deepcopy(record)
    return records
