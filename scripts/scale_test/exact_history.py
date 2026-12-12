"""Stream only the exact TEST reconciliation. Each transition stays whole.

The result remains a single standard JSON document. The packed history, seals,
indexes and signer evidence are unchanged. A missing terminal check leaves no
valid footer and a partial stream is never admissible.
"""
import json
from pathlib import Path

from exact_ladder import require


def encode(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode("ascii")


PREFIX = b',"transitions":[\n'
END = b']}\n'


class HistoryWriter:
    def __init__(self, out, meta):
        self.out = out
        self.expected = meta["terminal"]["height"]
        self.height = 0
        require("transitions" not in meta and self.expected > 0, "invalid TEST replay header")
        out.write(encode(meta)[:-1]+PREFIX)

    def append(self, row):
        require(row["height"] == self.height+1 <= self.expected, "out of sequence")
        self.height += 1
        self.out.write(encode(row)+(b",\n" if self.height < self.expected else b"\n"))

    def finish(self):
        require(self.height == self.expected, "incomplete history")
        self.out.write(END)


def decode(line):
    item = json.loads(line)
    require(encode(item) == line, "noncanonical reconciliation")
    return item


class Transitions:
    """Index offsets only. Random access to settlement and exit needs no full copy."""
    def __init__(self, path, height):
        self.path = Path(path)
        self.offsets = []
        with self.path.open("rb") as f:
            header = f.readline()
            require(header.endswith(PREFIX), "missing transition stream")
            self.meta = decode(header[:-len(PREFIX)] + b"}")
            require("transitions" not in self.meta and self.meta["terminal"]["height"] == height > 0,
                    "wrong terminal height")
            for i in range(height):
                self.offsets.append(f.tell())
                self._read(f,i)
            require(f.read(len(END)+1) == END, "missing or trailing reconciliation data")

    def _read(self, stream, i):
        raw = stream.readline()
        suffix = b",\n" if i+1 < self.meta["terminal"]["height"] else b"\n"
        require(raw.endswith(suffix), "broken transition stream")
        row = decode(raw[:-len(suffix)])
        require(type(row["height"]) is int and row["height"] == i+1, "nonconsecutive transition")
        return row

    def __len__(self):
        return len(self.offsets)

    def __iter__(self):
        with self.path.open("rb") as f:
            f.seek(self.offsets[0])
            for i in range(len(self)):
                yield self._read(f,i)
            require(f.read(len(END)+1) == END, "incomplete replay")

    def __getitem__(self, index):
        if isinstance(index, slice):
            return [self[i] for i in range(*index.indices(len(self)))]
        with self.path.open("rb") as f:
            f.seek(self.offsets[index])
            return self._read(f, index % len(self))


def read(path, height):
    data = Transitions(path, height)
    return dict(data.meta, transitions=data)
