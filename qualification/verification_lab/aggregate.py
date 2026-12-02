"""Detached verification of exact interval sums over independently enrolled inputs."""

from hashlib import sha256
from itertools import accumulate
import zlib

from cryptogenesis.codec import canonical, loads
from qualification.observation_frontier.index import Index
from qualification.observation_frontier.review import verify as verify_paths

from . import group

ANCHOR = "cryptogenesis.aggregate-anchor.v1"
PACKET = "cryptogenesis.aggregate-packet.v1"
MAX_ROWS = 4096
MAX_VALUE = 2**45
MAX_QUERIES = 16
MAX_WIRE = 65536


def digest(value):
    return sha256(canonical(value)).hexdigest()


def positions(count, queries):
    if (type(count) is not int or not 1 <= count <= MAX_ROWS
            or type(queries) is not list or not 1 <= len(queries) <= MAX_QUERIES
            or any(type(pair) is not list or len(pair) != 2
                   or any(type(i) is not int for i in pair)
                   or not 0 <= pair[0] <= pair[1] <= count for pair in queries)):
        raise ValueError("invalid authorized interval slate")
    if len({tuple(pair) for pair in queries}) != len(queries):
        raise ValueError("duplicate authorized intervals")
    return sorted({position for pair in queries for position in pair})


def _key(index):
    return f"point/{index:05d}"


def _index(points, scope, sequence):
    return Index({_key(i): item.hex() for i, item in enumerate(points)}, {**scope, "sequence": sequence})


def _anchor(scope, rows, prefixes):
    return {"schema": ANCHOR, "count": rows.pin["count"], "scope": scope,
            "rows": rows.pin, "prefixes": prefixes.pin}


def _check_anchor(anchor):
    if type(anchor) is not dict or set(anchor) != {"schema", "count", "scope", "rows", "prefixes"}:
        raise ValueError("invalid aggregate trust anchor")
    if anchor["schema"] != ANCHOR:
        raise ValueError("unsupported aggregate trust anchor")
    count, scope = anchor["count"], anchor["scope"]
    positions(count, [[0, 0]])
    if type(scope) is not dict or set(scope) != {"source_sha256", "program_sha256", "domain"}:
        raise ValueError("unknown approved computation scope")
    if type(scope["domain"]) is not str or not scope["domain"].isascii() or not 1 <= len(scope["domain"]) <= 80:
        raise ValueError("invalid computation scope")
    group.hex_bytes(scope["source_sha256"])
    group.hex_bytes(scope["program_sha256"])
    for sequence, extent in (("rows", count), ("prefixes", count + 1)):
        pin = anchor[sequence]
        if (type(pin) is not dict or set(pin) != {"schema", "scope", "count", "root"}
                or pin["schema"] != "cryptogenesis.observation-root.v2"
                or type(pin["count"]) is not int or pin["count"] != extent
                or pin["scope"] != {**scope, "sequence": sequence}):
            raise ValueError("inconsistent approved sequence")
        group.hex_bytes(pin["root"])


def _check_values(values, blindings):
    if not 1 <= len(values) <= MAX_ROWS or len(values) != len(blindings):
        raise ValueError("invalid enrollment extent")
    if any(type(v) is not int or not -MAX_VALUE <= v <= MAX_VALUE for v in values):
        raise ValueError("source value exceeds signed bound")
    if any(type(v) is not int or not 0 <= v < group.ORDER for v in blindings):
        raise ValueError("source blinding is invalid")


class Instrument:
    def __init__(self, scope, values, blindings):
        _check_values(values, blindings)
        self.values = tuple(accumulate(values, initial=0))
        self.blindings = tuple(accumulate(blindings, initial=0))
        self.row_points = [group.commit(v, r) for v, r in zip(values, blindings, strict=True)]
        prefix_points = [group.commit(v, r % group.ORDER) for v, r in
                         zip(self.values, self.blindings, strict=True)]
        self.rows = _index(self.row_points, scope, "rows")
        self.prefixes = _index(prefix_points, scope, "prefixes")
        self.anchor = _anchor(scope, self.rows, self.prefixes)
        _check_anchor(self.anchor)

    def issue(self, queries, mode="shared"):
        ends = positions(self.anchor["count"], queries)
        claims = [[self.values[end] - self.values[start],
                   group.encode_scalar((self.blindings[end] - self.blindings[start]) % group.ORDER).hex()]
                  for start, end in queries]
        if mode == "table":
            proof = [item.hex() for item in self.row_points]
        elif mode in {"shared", "paths"}:
            proof = self.prefixes.disclose([_key(i) for i in ends], mode=mode)
        else:
            raise ValueError("unknown transport")
        return {"schema": PACKET, "anchor_sha256": digest(self.anchor), "queries": queries, "mode": mode,
                "claims": claims, "proof": proof}


def independently_enroll(scope, values, blindings):
    """Construct the prefix recurrence by summing existing row points."""
    _check_values(values, blindings)
    rows = [group.commit(v, r) for v, r in zip(values, blindings, strict=True)]
    prefixes = list(accumulate(rows, group.add, initial=group.IDENTITY))
    anchor = _anchor(scope, _index(rows, scope, "rows"), _index(prefixes, scope, "prefixes"))
    _check_anchor(anchor)
    return anchor


def verify(anchor, queries, packet):
    _check_anchor(anchor)
    count = anchor["count"]
    ends = positions(count, queries)
    if (type(packet) is not dict or set(packet) != {"schema", "anchor_sha256", "queries", "mode", "claims", "proof"}
            or packet["schema"] != PACKET or packet["anchor_sha256"] != digest(anchor)
            or canonical(packet["queries"]) != canonical(queries)
            or type(packet["mode"]) is not str):
        raise ValueError("packet differs from the authorized anchor or intervals")
    mode, proof, claims = packet["mode"], packet["proof"], packet["claims"]
    if mode == "table":
        if type(proof) is not list or len(proof) != count:
            raise ValueError("commitment table is incomplete")
        rows = [group.point(item) for item in proof]
        if _index(rows, anchor["scope"], "rows").pin != anchor["rows"]:
            raise ValueError("commitment table has a different root")
        prefixes = list(accumulate(rows, group.add, initial=group.IDENTITY))
        if _index(prefixes, anchor["scope"], "prefixes").pin != anchor["prefixes"]:
            raise ValueError("commitment table violates the approved prefix recurrence")
    elif mode in {"shared", "paths"}:
        if type(proof) is not dict or proof.get("mode") != mode:
            raise ValueError("inconsistent opening mode")
        matches = verify_paths(anchor["prefixes"], [_key(i) for i in ends], proof)
        prefixes = {}
        for index in ends:
            key = _key(index)
            rows = matches[key]
            if len(rows) != 1 or rows[0][0] != key:
                raise ValueError("missing exact prefix endpoint")
            prefixes[index] = group.point(rows[0][1])
    else:
        raise ValueError("unknown packet mode")
    if type(claims) is not list or len(claims) != len(queries):
        raise ValueError("missing or extra aggregate openings")
    results = []
    for (start, end), claim in zip(queries, claims, strict=True):
        if (type(claim) is not list or len(claim) != 2 or type(claim[0]) is not int
                or abs(claim[0]) > (end - start) * MAX_VALUE):
            raise ValueError("invalid exact sum claim")
        total, opening = claim
        if group.commit(total, group.scalar(opening)) != group.sub(prefixes[end], prefixes[start]):
            raise ValueError("aggregate opening does not match the authenticated computation")
        results.append(total)
    return results


def read_wire(raw, *, compressed=False):
    if not 0 < len(raw) <= MAX_WIRE:
        raise ValueError("aggregate wire budget exceeded")
    if compressed:
        decoder = zlib.decompressobj(wbits=31)
        try:
            raw = decoder.decompress(raw, 2 * 1024**2 + 1)
        except zlib.error as error:
            raise ValueError("invalid compressed aggregate") from error
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or len(raw) > 2 * 1024**2:
            raise ValueError("compressed aggregate exceeds its exact envelope")
    return loads(raw)
