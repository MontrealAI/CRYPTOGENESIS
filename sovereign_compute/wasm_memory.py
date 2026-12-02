"""Admission policy for fixed-size ephemeral Wasm32 memory and function tables.

Wasmtime validates the module and instruction types. This small reader checks
resource declarations, including internal memories and tables absent from exports.
"""

PROFILE = "fixed-wasm32-v1"
COMPONENT = "bounded-memory-wasmtime-v1"
ENGINE_VERSION = "51.0.0"
PAGE_LIMIT = 4
TABLE_LIMIT = 256


def dependencies():
    from cryptogenesis.codec import digest

    return digest("bounded-wasm-dependencies-v1", {
        "baseline": "strict-wasmtime-v4", "engine": "wasmtime", "engine_version": ENGINE_VERSION,
        "module": "wasm-core-v1", "host": "linux-native-isolated-worker", "compiler_required_to_replay": False})


def specification():
    from cryptogenesis.codec import digest

    return digest("bounded-wasm-specification-v1", {
        "implementation": COMPONENT, "memory": "one-fixed-unshared-wasm32", "pages": PAGE_LIMIT,
        "table": "one-fixed-funcref", "slots": TABLE_LIMIT, "persistent": "native-contract-words",
        "abi": "caller-operation-three-i64-to-i64", "fuel": "pinned-wasmtime-instructions",
        "disabled": ["bulk-memory", "custom-page-sizes", "function-references", "memory64", "multi-memory",
                     "simd", "threads"], "nan": "canonical", "nested": "exact-callee-runtime-and-code",
        "public_vectors": {"fixed_memory_pages": [1, PAGE_LIMIT], "maximum_table_slots": TABLE_LIMIT,
                           "reject": ["growable-memory", "multiple-memories", "oversized-table"]}})


def validate_descriptor(value):
    from cryptogenesis.ledger import LedgerError

    if (value.get("implementation") != COMPONENT or value.get("dependencies") != dependencies()
            or value.get("specification") != specification()):
        raise LedgerError("reviewed Wasm descriptor differs from the installed dependency or specification")


def _u32(raw, offset):
    value = 0
    for shift in range(0, 35, 7):
        if offset >= len(raw):
            break
        byte = raw[offset]
        offset += 1
        if shift == 28 and byte > 15:
            break
        value |= (byte & 127) << shift
        if byte < 128:
            return value, offset
    raise ValueError("invalid Wasm u32 resource declaration")


def check_declarations(raw):
    if not raw.startswith(b"\0asm\1\0\0\0"):
        raise ValueError("expected a core Wasm module")
    offset = 8
    while offset < len(raw):
        kind = raw[offset]
        length, start = _u32(raw, offset + 1)
        offset = start + length
        if offset > len(raw):
            raise ValueError("truncated Wasm section")
        if kind not in (4, 5):
            continue
        section = memoryview(raw)[start:offset]
        count, i = _u32(section, 0)
        if count == 0 and i == len(section):
            continue
        if count != 1:
            raise ValueError("a guest may declare one memory and one table")
        limit = PAGE_LIMIT
        if kind == 4:
            if i >= len(section) or section[i] != 0x70:
                raise ValueError("the bounded table requires function references")
            i += 1
            limit = TABLE_LIMIT
        flags, i = _u32(section, i)
        if flags != 1:
            raise ValueError("the guest must declare an explicit unshared fixed maximum")
        initial, i = _u32(section, i)
        maximum, i = _u32(section, i)
        if i != len(section) or initial != maximum or maximum > limit:
            raise ValueError("Wasm resource exceeds its fixed declaration")
