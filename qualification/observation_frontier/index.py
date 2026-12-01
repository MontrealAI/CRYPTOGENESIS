"""Authenticated, complete prefix observations from a separately reviewed index."""

from bisect import bisect_left
from hashlib import sha256

from cryptogenesis.codec import canonical

MAX_ROWS = 8192
MAX_REQUESTS = 64
NULL = sha256(b"\x02").digest()


def leaf(key, value):
    return sha256(b"\x00" + canonical([key, value])).digest()


def branch(left, right):
    return sha256(b"\x01" + left + right).digest()


def encode(value):
    return canonical(value)


def requests(prefixes):
    if (type(prefixes) is not list or not 1 <= len(prefixes) <= MAX_REQUESTS
            or any(type(key) is not str or not key or len(key) > 300 or not key.isascii()
                   or any(not 32 <= ord(c) <= 126 for c in key) for key in prefixes)
            or len(set(prefixes)) != len(prefixes)):
        raise ValueError("expected distinct bounded printable ASCII prefixes")
    return prefixes


class Index:
    """Construct an index. Its producer has no authority to enroll the resulting root."""

    def __init__(self, records, scope):
        self.rows = sorted(records.items())
        if not 1 <= len(self.rows) <= MAX_ROWS:
            raise ValueError("index is empty or exceeds its reviewed extent")
        if any(type(key) is not str or not key.isascii() or any(not 32 <= ord(c) <= 126 for c in key)
               for key, _ in self.rows):
            raise ValueError("index keys must use printable ASCII")
        self.keys = [key for key, _ in self.rows]
        count = len(self.rows)
        nodes = [leaf(*row) for row in self.rows]
        nodes.extend([NULL] * ((1 << (count - 1).bit_length()) - count))
        self.levels = [nodes]
        while len(nodes) > 1:
            nodes = [branch(left, right) for left, right in zip(nodes[::2], nodes[1::2], strict=True)]
            self.levels.append(nodes)
        self.pin = {"schema": "cryptogenesis.observation-root.v1", "scope": scope,
                    "count": count, "root": self.levels[-1][0].hex()}

    def _ranges(self, prefixes):
        found, positions = [], set()
        for prefix in requests(prefixes):
            first = bisect_left(self.keys, prefix)
            end = bisect_left(self.keys, prefix + "\x7f")
            found.append([first, end])
            positions.update(range(max(0, first - 1), min(len(self.rows), end + 1)))
        return found, positions

    def disclose(self, prefixes, mode="shared"):
        intervals, positions = self._ranges(prefixes)
        if mode == "paths":
            proof = [[i, [nodes[(i >> level) ^ 1].hex() for level, nodes in enumerate(self.levels[:-1])]]
                     for i in sorted(positions)]
        elif mode == "shared":
            proof = []
            active = positions
            for level, nodes in enumerate(self.levels[:-1]):
                proof.extend([level, i, nodes[i].hex()] for i in sorted({i ^ 1 for i in active} - active))
                active = {i >> 1 for i in active}
        else:
            raise ValueError("unknown opening format")
        return {"pin": self.pin, "prefixes": prefixes, "intervals": intervals, "mode": mode,
                "leaves": [[i, *self.rows[i]] for i in sorted(positions)], "proof": proof}
