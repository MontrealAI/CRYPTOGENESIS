"""Portable typed observations from independently calibrated immutable JSON sources."""

from bisect import bisect_left
from dataclasses import dataclass
from hashlib import sha256
import json
import re


FORMAT = "sovereign.calibrated-json-observation.v1"
MAX_SOURCE_BYTES = 2 * 1024 * 1024
MAX_ROWS = 65_536
SOURCE_ID = re.compile(r"[A-Za-z0-9_.-]{1,80}")
HEX = re.compile(r"[a-f0-9]{64}")
PAD = sha256(b"sovereign.observation.empty.v1").digest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return sha256(data).hexdigest()


def unique_object(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON object member")
    return result


def parse(raw):
    if not 0 < len(raw) <= MAX_SOURCE_BYTES:
        raise ValueError("source outside the observation envelope")
    value = json.loads(raw, object_pairs_hook=unique_object)
    canonical(value)
    return value


def path_token(key):
    return str(key).replace("~", "~0").replace("/", "~1")


def split_pointer(pointer):
    if pointer == "":
        return ()
    if (type(pointer) is not str or not pointer.startswith("/") or len(pointer) > 2048
            or re.search(r"~(?![01])", pointer)):
        raise ValueError("malformed observation pointer")
    return tuple(token.replace("~1", "/").replace("~0", "~") for token in pointer[1:].split("/"))


def shape(value):
    if type(value) is dict:
        return "object", len(value)
    if type(value) is list:
        return "array", len(value)
    return "scalar", value


def lookup(root, pointer):
    value = root
    for token in split_pointer(pointer):
        if type(value) is dict and token in value:
            value = value[token]
        elif (type(value) is list and re.fullmatch(r"0|[1-9][0-9]{0,8}", token)
              and int(token) < len(value)):
            value = value[int(token)]
        else:
            return None
    return list(shape(value))


def flatten(source, value, pointer=""):
    kind, payload = shape(value)
    yield [source, pointer, kind, payload]
    children = value.items() if kind == "object" else enumerate(value) if kind == "array" else ()
    for key, child in children:
        yield from flatten(source, child, f"{pointer}/{path_token(key)}")


def leaves_hash(row):
    return sha256(b"\x00" + canonical(row)).digest()


def branch_hash(left, right):
    return sha256(b"\x01" + left + right).digest()


def height(count):
    if type(count) is not int or not 0 < count <= MAX_ROWS:
        raise ValueError("invalid observation index size")
    return (count - 1).bit_length()


def levels(rows):
    bottom = [leaves_hash(row) for row in rows]
    bottom.extend([PAD] * ((1 << height(len(bottom))) - len(bottom)))
    tree = [bottom]
    while len(tree[-1]) > 1:
        layer = iter(tree[-1])
        tree.append([branch_hash(a, b) for a, b in zip(layer, layer, strict=True)])
    return tree


def documents(raw, pins):
    if (not raw or raw.keys() != pins.keys() or
            any(not SOURCE_ID.fullmatch(name) or not HEX.fullmatch(pins[name]) or digest(data) != pins[name]
                for name, data in raw.items())):
        raise ValueError("source content does not match the independently selected pins")
    return {name: parse(data) for name, data in raw.items()}


def selectors(request, pins):
    keys = tuple(sorted(set(request)))
    for name, pointer in keys:
        if name not in pins:
            raise ValueError("observation is outside the source scope")
        split_pointer(pointer)
    return keys


@dataclass
class Index:
    rows: list
    keys: list
    root: list
    header: dict

    @classmethod
    def compile(cls, raw, pins):
        originals = documents(raw, pins)
        rows = sorted((row for name, value in originals.items() for row in flatten(name, value)),
                      key=lambda row: row[:2])
        tree = levels(rows)
        return cls(rows, [tuple(row[:2]) for row in rows], tree,
                   {"format": FORMAT, "sources": pins.copy(), "count": len(rows), "root": tree[-1][0].hex()})

    def prove(self, request):
        keys = selectors(request, self.header["sources"])
        if not keys:
            raise ValueError("no observations requested")
        positions = set()
        for key in keys:
            i = bisect_left(self.keys, key)
            if i < len(self.keys):
                positions.add(i)
                if self.keys[i] == key:
                    continue
            if i > 0:
                positions.add(i - 1)
        entries = [[i, self.rows[i]] for i in sorted(positions)]
        siblings = []
        for layer in self.root[:-1]:
            siblings.extend(layer[i ^ 1].hex() for i in sorted(positions) if i ^ 1 not in positions)
            positions = {i >> 1 for i in positions}
        return {"entries": entries, "siblings": siblings}


def calibrate(index, raw, pins):
    """Compare every indexed observation with original bytes before pinning a root."""
    originals = documents(raw, pins)
    seen = set()
    for name, pointer, kind, value in index.rows:
        if name not in originals or (name, pointer) in seen:
            raise ValueError("unexpected observation in calibration")
        seen.add((name, pointer))
        expected = lookup(originals[name], pointer)
        if expected is None or canonical(expected) != canonical([kind, value]):
            raise ValueError("projection did not preserve the original observation")
    expected_count = 0
    pending = list(originals.values())
    while pending:
        value = pending.pop()
        expected_count += 1
        if type(value) is dict:
            pending.extend(value.values())
        elif type(value) is list:
            pending.extend(value)
    keys = [tuple(row[:2]) for row in index.rows]
    header = {"format": FORMAT, "sources": pins, "count": expected_count, "root": levels(index.rows)[-1][0].hex()}
    if keys != sorted(keys) or index.keys != keys or len(seen) != expected_count or index.header != header:
        raise ValueError("calibration scope or inventory differs")
    return canonical({"method": "whole-source-observation-calibration-v1", "header": header})


def authenticated_receipt(raw, pinned):
    if not HEX.fullmatch(pinned) or digest(raw) != pinned:
        raise ValueError("calibration receipt differs from the independently retained pin")
    receipt = parse(raw)
    if set(receipt) != {"method", "header"} or receipt["method"] != "whole-source-observation-calibration-v1":
        raise ValueError("wrong calibration method")
    header = receipt["header"]
    if set(header) != {"format", "sources", "count", "root"} or header["format"] != FORMAT:
        raise ValueError("wrong proof format")
    height(header["count"])
    if not HEX.fullmatch(header["root"]):
        raise ValueError("invalid observation root")
    return header


def open_entries(proof, header):
    if set(proof) != {"entries", "siblings"} or not proof["entries"]:
        raise ValueError("invalid observation proof fields")
    entries = proof["entries"]
    positions = [i for i, _ in entries]
    keys = [tuple(row[:2]) for _, row in entries]
    count = header["count"]
    if (positions != sorted(set(positions)) or keys != sorted(set(keys))
            or any(type(i) is not int or not 0 <= i < count for i in positions)
            or any(len(row) != 4 or row[2] not in {"array", "object", "scalar"} for _, row in entries)):
        raise ValueError("malformed observation proof positions")
    selectors(keys, header["sources"])
    frontier = {i: leaves_hash(row) for i, row in entries}
    trailing = iter(proof["siblings"])
    for _ in range(height(count)):
        next_layer = {}
        for i in sorted(frontier):
            sibling = i ^ 1
            if sibling in frontier:
                recover = frontier[sibling]
            else:
                node = next(trailing, None)
                if not isinstance(node, str) or not HEX.fullmatch(node):
                    raise ValueError("missing or malformed proof boundary")
                recover = bytes.fromhex(node)
            if i & 1:
                next_layer[i >> 1] = branch_hash(recover, frontier[i])
            else:
                next_layer[i >> 1] = branch_hash(frontier[i], recover)
        frontier = next_layer
    exhausted = object()
    if frontier[0].hex() != header["root"] or next(trailing, exhausted) is not exhausted:
        raise ValueError("proof root or exact boundary did not authenticate")
    return entries, positions, keys


def verify(proof, request, receipt, pin):
    header = authenticated_receipt(receipt, pin)
    keys = selectors(request, header["sources"])
    entries, positions, authenticated = open_entries(proof, header)
    result, used = {}, set()
    for key in keys:
        i = bisect_left(authenticated, key)
        if i < len(entries) and authenticated[i] == key:
            result[key] = entries[i][1][2:]
            used.add(positions[i])
            continue
        before = positions[i - 1] if i else -1
        after = positions[i] if i < len(entries) else header["count"]
        if after != before + 1:
            raise ValueError("absence needs adjacent authenticated neighbors")
        used.update(pos for pos in (before, after) if 0 <= pos < header["count"])
        result[key] = None
    if used != set(positions):
        raise ValueError("proof contains observations beyond the requested boundary")
    return result
