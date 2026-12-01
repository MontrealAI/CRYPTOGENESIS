"""Controller-side challenges and the independent exact static index specialist."""

from hashlib import sha256
from random import Random

from .index import encode


def root_for_exact(records):
    """Independent depth-first digest construction over a sorted exact table."""
    keys = sorted(records)
    count = len(keys)
    if not count:
        raise ValueError("cannot enroll an empty evidence index")
    pad = sha256(b"\x02").digest()

    def tree(offset, size):
        if size == 1:
            if offset >= count:
                return pad
            key = keys[offset]
            commitment = sha256(b"\x03" + encode(records[key])).digest()
            return sha256(b"\x00" + encode(key) + commitment).digest()
        half = size // 2
        return sha256(b"\x01" + tree(offset, half) + tree(offset + half, half)).digest()

    return tree(0, 1 << (count - 1).bit_length()).hex()


def exact(records, requested):
    return {prefix: [[key, records[key]] for key in sorted(records) if key.startswith(prefix)] for prefix in requested}


def batches(kind, reference, seed):
    rng = Random(seed)
    if kind == "history":
        varieties = sorted({key.rsplit("/", 1)[0] + "/" for key in reference})
        for prefix in varieties:
            yield [prefix]
        for height in ("0000", "0002", "0005", "0010", "0011", "0012", "0099"):
            yield [prefix + height for prefix in varieties]
        yield ["prefix/"]
        yield ["prefix/unavailable/"]
        for _ in range(8):
            sample = rng.sample(sorted(reference), rng.randint(1, 12))
            yield sample + ["prefix/unavailable/"]
    else:
        statements = sorted(key for key in reference if key.startswith("statement/"))
        yield ["statement/"]
        yield ["axiom/Classical.choice/"]
        yield ["axiom/propext/", "axiom/Quot.sound/"]
        yield ["axiom/unsupported/", "statement/NotInTheSelectedCorpus"]
        for base in ("Crypto.Complexity.", "Crypto.Lattices.", "Crypto."):
            yield ["statement/" + base, "axiom/propext/" + base]
        for count in (3, 7, 11, 20, 32, 48, 60):
            sample = rng.sample(statements, count)
            yield sample + ["axiom/unsupported/"]
