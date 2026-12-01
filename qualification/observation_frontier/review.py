"""Detached checking of the exact trusted scope, range completeness and Merkle paths."""

from .index import MAX_ROWS, branch, leaf, requests, value_commitment


def _digest(value):
    if (type(value) is not str or len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)):
        raise ValueError("malformed SHA-256 commitment")
    return bytes.fromhex(value)


def _bounds(pin, prefixes, packet):
    requests(prefixes)
    count = pin["count"]
    if type(count) is not int or not 1 <= count <= MAX_ROWS:
        raise ValueError("unsupported independently committed row count")
    raw_intervals = packet["intervals"]
    if type(raw_intervals) is not list or len(raw_intervals) != len(prefixes):
        raise ValueError("wrong number of intervals")
    intervals, expected = [], set()
    for pair in raw_intervals:
        if (type(pair) is not list or len(pair) != 2 or any(type(i) is not int for i in pair)
                or not 0 <= pair[0] <= pair[1] <= count):
            raise ValueError("invalid ordered interval")
        first, end = pair
        expected.update(range(max(0, first - 1), min(count, end + 1)))
        intervals.append((first, end))
    return count, intervals, expected


def _leaves(packet, expected, intervals):
    entries = packet["leaves"]
    if type(entries) is not list or len(entries) != len(expected):
        raise ValueError("missing or extra authenticated rows")
    included = {i for start, end in intervals for i in range(start, end)}
    leaves, nodes = {}, {}
    previous = ""
    for expected_index, row in zip(sorted(expected), entries, strict=True):
        if (type(row) is not list or len(row) != 4 or type(row[0]) is not int or row[0] != expected_index
                or type(row[1]) is not str or not row[1].isascii() or row[1] <= previous):
            raise ValueError("unordered, repeated or misplaced leaf")
        index, key, visible, value = row
        if visible is not (index in included):
            raise ValueError("unexpected value disclosure or suppression")
        nodes[index] = leaf(key, value_commitment(value) if visible else _digest(value))
        leaves[index] = (key, value)
        previous = key
    return leaves, nodes


def _paths(proof, nodes, depth, root):
    if type(proof) is not list or len(proof) != len(nodes):
        raise ValueError("missing or extra conventional paths")
    for (index, node), row in zip(nodes.items(), proof, strict=True):
        if (type(row) is not list or len(row) != 2 or type(row[0]) is not int or row[0] != index
                or type(row[1]) is not list or len(row[1]) != depth):
            raise ValueError("malformed conventional path")
        for sibling_hex in row[1]:
            sibling = _digest(sibling_hex)
            node = branch(sibling, node) if index & 1 else branch(node, sibling)
            index >>= 1
        if node != root:
            raise ValueError("conventional path has a different root")


def _shared(proof, nodes, depth, root):
    if type(proof) is not list:
        raise ValueError("malformed compact proof")
    supplied = iter(proof)
    frontier = nodes.copy()
    for level in range(depth):
        missing = sorted({index ^ 1 for index in frontier} - frontier.keys())
        for index in missing:
            row = next(supplied, None)
            if (type(row) is not list or len(row) != 3 or any(type(x) is not int for x in row[:2])
                    or row[:2] != [level, index]):
                raise ValueError("missing or misplaced proof node")
            frontier[index] = _digest(row[2])
        frontier = {index // 2: branch(node, frontier[index + 1])
                    for index, node in frontier.items() if not index & 1}
    end = object()
    if next(supplied, end) is not end or frontier != {0: root}:
        raise ValueError("extra proof data or different trusted root")


def verify(pin, prefixes, packet):
    if (type(packet) is not dict or set(packet) != {"pin", "prefixes", "intervals", "mode", "leaves", "proof"}
            or packet["pin"] != pin or packet["prefixes"] != prefixes
            or pin["schema"] != "cryptogenesis.observation-root.v2"):
        raise ValueError("packet does not match the detached request and trust anchor")
    count, intervals, expected = _bounds(pin, prefixes, packet)
    leaves, nodes = _leaves(packet, expected, intervals)
    root = _digest(pin["root"])
    depth = (count - 1).bit_length()
    if packet["mode"] == "paths":
        _paths(packet["proof"], nodes, depth, root)
    elif packet["mode"] == "shared":
        _shared(packet["proof"], nodes, depth, root)
    else:
        raise ValueError("unrecognized authenticated proof encoding")
    result = {}
    for prefix, (first, end) in zip(prefixes, intervals, strict=True):
        if first and leaves[first - 1][0] >= prefix:
            raise ValueError("left boundary omits matching records")
        if end < count and leaves[end][0] < prefix + "\x7f":
            raise ValueError("right boundary omits matching records")
        rows = [[key, value] for key, value in (leaves[index] for index in range(first, end))]
        if any(not key.startswith(prefix) for key, _ in rows):
            raise ValueError("unexpected record inside authenticated interval")
        result[prefix] = rows
    return result
